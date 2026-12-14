# SPDX-License-Identifier: GPL-3.0-only
import json, unittest,tempfile
from pathlib import Path
from unittest.mock import patch
import engine as e
from test_installer import FakeBoard
from kitlink.vault import Vault,Link
from kitlink.endpoint import Endpoint,DeviceLink

class Upgrade(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.app,self.table=e.assets()
        self.b=FakeBoard(self.table)
    def install(self,**opts):
        return e.transfer(self.b,self.app,self.table,lambda *x:None,base=self.root,**opts)

    def test_preserve_and_undo(self):
        old=self.app
        # Simulate an earlier version by changing the app metadata and resealing.
        older=bytearray(old)
        older[48]^=1
        e.image_digest(older,True)
        self.app=bytes(older)
        first=self.install(ssid='home',password='test pass')
        before=bytes(self.b.flash)
        self.app=old
        second=self.install(update=first)
        self.assertNotEqual(first,second)
        self.assertEqual((first/'pairing.json').read_bytes(),(second/'pairing.json').read_bytes())
        self.assertIn(b'test pass',self.b.flash)
        self.assertEqual(self.b.reads,4)
        self.install(restore=second)
        self.assertEqual(before,self.b.flash)

    def test_offline(self):
        first=self.install()
        updated=self.install(update=first)
        self.assertFalse((updated/'pairing.json').exists())

    def test_mismatched_install(self):
        first=self.install()
        self.b.flash[e.APP+400]^=1
        with self.assertRaises(e.Stop):self.install(update=first)
        self.assertEqual(self.b.writes,1)

    def test_wrong_pairing(self):
        first=self.install(ssid='home',password='test pass')
        (first/'pairing.json').write_text('{}')
        with self.assertRaises(e.Stop):self.install(update=first)
        self.assertEqual(self.b.writes,1)

    def test_sketch(self):
        cfg=dict(url='http://192.168.1.2',mac='11:22:33:44:55:66')
        identity=dict(mac=cfg['mac'],boot_id='c'*16)
        page=dict(identity,state='sent',drawing_id='b'*32,ink='0000ffff/ff00')
        def request(config,path,data=None):
            if path=='/state':return dict(identity,device='elias-eyes',oldest_seq=1,events=[],protocol_version=3,expressions=['wink'])
            self.assertEqual(path,'/sketch')
            if data:
                page.update(state='displayed',reply_id=data['reply_id'])
                return dict(queued=True)
            return page
        with patch.object(DeviceLink,'request',side_effect=request):
            ep=Endpoint(self.root,cfg,lambda *x:None)
            self.addCleanup(ep.stop)
            def call(name,**args):
                return ep.reply(dict(id=1,jsonrpc='2.0',method='tools/call',params=dict(name=name,arguments=args)))['result']
            def content(result):
                self.assertFalse(result['isError'])
                return json.loads(result['content'][0]['text'])
            self.assertTrue(call('read_drawing')['isError'])
            self.assertTrue(call('draw_reply')['isError'])
            ep.allowed.set()
            self.assertEqual(len(content(call('read_drawing'))['strokes']),2)
            self.assertTrue(content(call('draw_reply',drawing_id='b'*32,strokes=[[[0,0],[100,100]]]))['display_confirmed'])
            self.assertEqual(content(call('read_drawing'))['strokes'],[])

    def test_background_notes(self):
        import threading
        cfg=dict(url='http://10.0.0.2',mac='11:22:33:44:55:66')
        identity=dict(mac=cfg['mac'],boot_id='c'*16)
        saved=threading.Event()
        replayed=threading.Event()
        answers=[]
        def request(config,path,data=None):
            if path=='/state':
                return dict(identity,device='elias-eyes',oldest_seq=1,events=[],protocol_version=3,expressions=['wink'])
            if data:
                answers.append(data)
                if data['action']=='saved':saved.set()
                if data['action']=='page':replayed.set()
                return dict(ok=True)
            if not saved.is_set():
                return dict(identity,action='save',request_id='a'*32,drawing_id='b'*32,
                            reply_id='c'*32,answer='0000ffff',mine='1234',color='gold')
            return dict(identity,action='view',index=0,request_id='d'*32)
        with patch('kitlink.vault.HOME',self.root),patch.object(DeviceLink,'request',side_effect=request):
            ep=Endpoint(self.root,cfg,lambda *x:None)
            try:
                ep.start()
                self.assertFalse(saved.wait(1))
                ep.allowed.set()
                self.assertTrue(replayed.wait(5))
                self.assertEqual(answers[1]['answer'],'0000ffff')
                self.assertEqual(answers[1]['mine'],'1234')
                self.assertEqual(Vault(self.root/'112233445566').numbers(),[1])
            finally:
                ep.stop()
            self.assertFalse(ep.notes_worker.is_alive())

    def test_notes_revoked_during_read(self):
        link=Link(dict(mac='test'))
        with patch.object(link,'request',return_value=dict(mac='test',boot_id='a',action='view')) as request:
            link.step(None,iter([True,False]).__next__)
            self.assertEqual(request.call_count,1)

    def test_gallery(self):
        vault=Vault(self.root)
        cfg=dict(mac='00:11:22:33:44:55')
        link=Link(cfg)
        q=dict(mac=cfg['mac'],boot_id='c'*16,action='idle')
        def tell(config,path,data=None):
            if data:
                self.assertEqual(data['request_id'],q['request_id'])
                return {'ok':True}
            return q
        link.request=tell
        self.assertIsNone(link.step(vault))
        self.assertFalse(vault.numbers())
        q.update(action='save',request_id='0'*32,drawing_id='b'*32,reply_id='c'*32,answer='0000/ffff',mine='aaaa',color='mint')
        for i in range(2):self.assertEqual(link.step(vault),'saved')
        self.assertEqual(vault.numbers(),[1])
        q.update(action='view',index=0)
        self.assertEqual(link.step(vault),'page')
        self.assertEqual(vault.read(1)['answer'],'0000/ffff')
