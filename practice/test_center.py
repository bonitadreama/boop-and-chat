"""Run on Windows with python -m unittest. No hardware or account needed."""
import json, tempfile, tkinter as tk, unittest, urllib.request, urllib.error
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree
import dashboard,lesson,studio,practice_link
from practice_endpoint import Endpoint,Help

class CenterTests(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base=Path(folder.name)
        mod=patch.object(lesson,'HERE',self.base)
        mod.start()
        self.addCleanup(mod.stop)

    def test_drawing(self):
        doc=ElementTree.fromstring(studio.svg([[(1,1),(3,4)],[(20,20)]]))
        self.assertEqual(len(doc),3)
        self.assertNotIn('20,20',doc[1].attrib['points'])

    def test_window(self):
        w=tk.Tk()
        w.withdraw()
        self.addCleanup(w.destroy)
        ui=dashboard.Center(w)
        ui.wink()
        self.assertEqual(ui.last,dashboard.latest())
        self.assertEqual(ui.last[0],'LOCAL')
        for page in ui.nav:
            ui.open(page)
            w.update_idletasks()
            if page=='Expression studio':
                c=ui.page.winfo_children()[2]
                for name in studio.FACES:
                    studio.face(c,name)
                    self.assertTrue(c.find_all())
        self.assertEqual(len(studio.FACES),17)
        ui.setup.start()
        self.assertIsNone(ui.setup.live)
        ui.open('First wink')

    def test_http(self):
        endpoint=Endpoint(self.base,None,None)
        url=endpoint.start()
        self.addCleanup(endpoint.stop)
        http=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        def call(method,params=None,origin=False):
            headers={'Content-Type':'application/json'}
            if origin:headers['Origin']='https://example.org'
            req=urllib.request.Request(url,json.dumps(dict(jsonrpc='2.0',id=1,method=method,params=params or {})).encode(),headers)
            with http.open(req,timeout=2) as f:return json.load(f)
        self.assertEqual([t['name'] for t in call('tools/list')['result']['tools']],['practice_wink'])
        self.assertIn('error',call('tools/call',dict(name='wink')))
        with self.assertRaises(urllib.error.HTTPError):call('tools/call',dict(name='practice_wink'),True)
        self.assertIsNone(dashboard.latest())
        reply=call('tools/call',dict(name='practice_wink'))
        receipt=json.loads(reply['result']['content'][0]['text'])
        self.assertEqual(dashboard.latest(),('TOOL',receipt['receipt_id']))
        self.assertFalse(receipt['hardware_connected'])

    def test_guard(self):
        with self.assertRaises(Help):practice_link.validate('tunnel_'+'a'*32,'sk-admin-'+'x'*30)
        with patch.object(practice_link,'BIN',self.base):
            (self.base/'tunnel-client.exe').write_bytes(b'invalid')
            with self.assertRaises(Help):practice_link.profile(self.base,'','')
        health={'ready':True,'components':{'control-plane':{'status':'degraded','details':{'http_status':429}}}}
        self.assertIn('429',practice_link.connection_status(health))
