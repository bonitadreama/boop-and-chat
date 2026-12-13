# SPDX-License-Identifier: GPL-3.0-only
import json, unittest, tempfile, http.client
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
from kitlink.endpoint import Endpoint, pairing, Help, DeviceLink
from kitlink.runtime import profile, validate, Connection

ID='tunnel_'+'b'*32
KEY='sk-proj-'+'x'*40
MAC='11:22:33:44:55:66'
def call(name):
    return dict(jsonrpc='2.0',id=1,method='tools/call',params=dict(name=name,arguments={}))
def data(reply):
    return json.loads(reply['result']['content'][0]['text'])

class Checks(unittest.TestCase):
    def test_remote_poll_overrides_local_ready(self):
        from kitlink.runtime import connection_status, WAITING
        plane={'status':'degraded','state':'backoff','details':{'http_status':401,'consecutive_failures':35}}
        h={'ready':True,'live':True,'components':{'control-plane':plane}}
        for code in (401,403):
            plane['details']['http_status']=code
            with self.assertRaisesRegex(Help,str(code)):connection_status(h)
        plane['details']['http_status']=429
        self.assertIn('429',connection_status(h))
        self.assertEqual(connection_status({'ready':True}),WAITING)
        plane.update(status='ok',state='polling',details={'consecutive_failures':0})
        self.assertIn('Tunnel polling',connection_status(h))
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.events=[]
        self.notify=lambda k,v:self.events.append((k,v))

    def test_local_server(self):
        ep=Endpoint(self.folder,None,self.notify)
        url=urlsplit(ep.start())
        self.addCleanup(ep.stop)
        for route,expected in [('/.well-known/oauth-protected-resource'+url.path,404),
                               ('/.well-known/oauth-protected-resource',404),(url.path,405)]:
            client=http.client.HTTPConnection(url.hostname,url.port,timeout=2)
            try:
                client.request('GET',route)
                response=client.getresponse()
                self.assertEqual(response.status,expected)
                self.assertEqual(response.read(),b'')
            finally:client.close()
        def post(msg,path=url.path,**extra):
            client=http.client.HTTPConnection(url.hostname,url.port,timeout=2)
            try:
                client.request('POST',path,json.dumps(msg),{'Content-Type':'application/json',**extra})
                r=client.getresponse()
                return r.status,json.loads(r.read()) if r.status==200 else None
            finally:client.close()
        msg=call('practice_wink')
        self.assertEqual(post(msg,'/mcp')[0],403)
        self.assertEqual(post(msg,Origin='https://example.org')[0],403)
        self.assertEqual(post(msg,Host='example.org')[0],403)
        self.assertEqual(post(dict(msg,method='initialize'))[1]['result']['serverInfo']['name'],'boop-and-chat-practice')
        self.assertEqual(post(dict(jsonrpc='2.0',method='notifications/initialized'))[0],202)
        self.assertEqual([t['name'] for t in post(dict(msg,method='tools/list'))[1]['result']['tools']],['practice_wink'])
        self.assertTrue(post(call('wink'))[1]['result']['isError'])
        first=data(post(msg)[1])
        self.assertTrue(first['simulated'])
        self.assertEqual(('practice',first['receipt_id']),self.events[-1])
        self.assertNotEqual(first,data(post(msg)[1]))

    def test_credentials(self):
        validate(ID,KEY)
        for tid,key in [(KEY,ID),(ID,'sk-admin-'+'z'*32),(ID,' '),(ID,KEY+'\n')]:
            with self.assertRaises(Help):validate(tid,key)

    def test_real_client_init_only(self):
        args,options=profile(self.folder,ID,'http://127.0.0.1:12345/mcp/unique')
        content=''.join(p.read_text() for p in self.folder.rglob('*.yaml'))
        self.assertIn('env:BOOP_KEY',content)
        self.assertIn('/mcp/unique',content)
        self.assertNotIn('BOOP_KEY',options['env'])
        self.assertNotIn(KEY,str(args)+content)

    def test_client_lifecycle(self):
        session=Connection(self.notify)
        def fake(args,**kwargs):
            self.assertNotIn(KEY,str(args))
            self.assertEqual(KEY,kwargs['env']['BOOP_KEY'])
            session.stop()
            from unittest.mock import Mock
            return Mock(**{'poll.return_value':None})
        with patch('kitlink.runtime.profile',return_value=(['run'],{'env':{}})),patch('kitlink.runtime.subprocess.Popen',side_effect=fake),patch('kitlink.runtime.job.own',return_value=None):
            session.run(ID,KEY,None)
        self.assertEqual(self.events[-1],('end',''))
        self.assertTrue(session.endpoint.closed.is_set())
        self.assertNotIn(KEY,str(self.events))

    def test_job_cleanup(self):
        import subprocess,sys
        from kitlink import job
        with subprocess.Popen([sys.executable,'-c','import time; time.sleep(10)']) as proc:
            handle=job.own(proc)
            job.close(handle)
            self.assertIsNotNone(proc.wait(timeout=3))

    def test_pairing(self):
        f=self.folder/'pairing.json'
        f.write_text(json.dumps(dict(mac=MAC,token='a'*64)))
        for address in ('127.0.0.1','example.org','8.8.8.8','192.168.1.2/a','169.254.169.254'):
            with self.assertRaises(Help):pairing(f,address)
        self.assertEqual(pairing(f,'192.168.1.2')['mac'],MAC)

    def board(self,wrong=False):
        self.state=dict(device='elias-eyes',mac=MAC,boot_id='b'*16,oldest_seq=1,events=[],protocol_version=3,expressions=['wink'])
        def request(cfg,path,data=None):
            if path=='/state':return self.state
            self.assertEqual(path,'/expression')
            cid=data['command_id']
            self.state['events']=[dict(kind='ACK',seq=1,command_id=cid,expression='happy' if wrong else 'wink')]
            return dict(queued=True,command_id=cid)
        mock=patch.object(DeviceLink,'request',side_effect=request)
        mock.start()
        self.addCleanup(mock.stop)
        ep=Endpoint(self.folder,dict(mac=MAC,url='http://192.168.1.2'),self.notify)
        ep.start()
        self.addCleanup(ep.stop)
        return ep

    def test_gates_and_ack(self):
        ep=self.board()
        for name in ['wink','express','sensor_inbox','wait_for_touch']:
            self.assertTrue(ep.reply(call(name))['result']['isError'])
        receipt=data(ep.reply(call('list_expressions')))['receipt_id']
        self.assertEqual(('catalog',receipt),self.events[-1])
        ep.allowed.set()
        result=data(ep.reply(call('wink')))
        self.assertTrue(result['animation_complete'])
        self.assertEqual(('ack',str(result['ack_event_id'])),self.events[-1])
        self.state['events'].append(dict(kind='TAP',seq=2,x=32))
        ep.device.poll()
        self.assertEqual(data(ep.reply(call('sensor_inbox')))['events'][0]['side'],'left')

    def test_mismatch(self):
        ep=self.board(True)
        ep.allowed.set()
        self.assertFalse(data(ep.reply(call('wink')))['animation_complete'])
        self.assertEqual(self.events[-1][0],'error')
