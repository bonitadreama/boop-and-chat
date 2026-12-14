# SPDX-License-Identifier: GPL-3.0-only
"""Session-scoped, loopback-only MCP endpoint. Never talks to the developer bridge."""
import ipaddress, json, re, secrets, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from . import tools
from .bridge_db import open_db
from .device_link import DeviceLink

class Help(Exception):
    """Only messages safe to show to the user."""

def pairing(path, address):
    try:
        ip=ipaddress.IPv4Address(address.strip())
        if not any(ip in ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
            raise ValueError
    except ValueError:
        raise Help('Enter the private Wi-Fi address shown on the board, like 192.168.1.25.') from None
    try:
        path=Path(path)
        if path.name!='pairing.json' or path.stat().st_size>1024:raise ValueError
        data=json.loads(path.read_text())
        if set(data)!={'mac','token'} or not re.fullmatch(r'(?:[0-9a-f]{2}:){5}[0-9a-f]{2}',data['mac']) or not re.fullmatch('[0-9a-f]{64}',data['token']):
            raise ValueError
    except (OSError,TypeError,ValueError,KeyError):
        raise Help('Choose pairing.json from the Wi-Fi install for this board. Do not select a flash backup.') from None
    return dict(url='http://'+str(ip),**data)

PRACTICE={'name':'practice_wink','title':'Practice a wink',
 'description':'Simulate one wink in Boop & Chat. No board. Return the complete receipt_id.',
 'inputSchema':{'type':'object','properties':{},'additionalProperties':False},
 'annotations':{'readOnlyHint':False,'destructiveHint':False,'openWorldHint':False,'idempotentHint':False}}

class Endpoint:
    def __init__(self,folder,cfg,notify):
        self.notify=notify
        self.instance=secrets.token_hex(16)
        self.closed=threading.Event()
        self.allowed=threading.Event()
        self.lock=threading.Lock()
        self.device=None
        self.host=None
        self.notes_status='waiting'
        self.db=Path(folder)/'bridge.sqlite'
        if cfg:
            with open_db(self.db) as db:
                db.execute('CREATE TABLE events(id INTEGER PRIMARY KEY AUTOINCREMENT,time REAL,kind TEXT,data TEXT)')
            self.device=DeviceLink(Path(folder),self.record)
            self.device.config=lambda:cfg
            try:
                self.device.poll()
                status=self.device.status()
                if not status['hardware_connected'] or 'wink' not in status.get('expressions',[]):raise ValueError
            except Exception:
                raise Help('Board check failed. Check its screen address, pairing file and Wi-Fi. Use the same trusted network.') from None

    def record(self,kind,data):
        with open_db(self.db) as db:
            cur=db.execute('INSERT INTO events(time,kind,data) VALUES(?,?,?)',(time.time(),kind,json.dumps(data)))
            return cur.lastrowid

    def bridge(self,action,**kwargs):
        if self.closed.is_set() or not self.device:raise ValueError
        if action=='status':return dict(instance=self.instance,**self.device.status())
        if action=='face' and self.allowed.is_set():return self.device.face(**kwargs)
        if action=='events':
            with open_db(self.db) as db:
                rows=db.execute('SELECT id,kind,data FROM events WHERE id>? ORDER BY id LIMIT 100',(kwargs['after'],)).fetchall()
            return {'events':[dict(json.loads(data),id=i,kind=k) for i,k,data in rows]}
        raise ValueError

    def reply(self,msg):
        if not isinstance(msg,dict) or msg.get('jsonrpc')!='2.0':raise ValueError
        if 'id' not in msg:return None
        base=dict(jsonrpc='2.0',id=msg['id'])
        method=msg.get('method')
        if self.closed.is_set():raise ValueError
        if method=='initialize':
            result=tools.dispatch(msg)
            if not self.device:result['result']['serverInfo']['name']='boop-and-chat-practice'
            return result
        if method=='ping':return dict(base,result={})
        if method=='tools/list':
            self.notify('discovery','Tool list requested')
            return tools.dispatch(msg) if self.device else dict(base,result={'tools':[PRACTICE]})
        if method!='tools/call':return dict(base,error=dict(code=-32601,message='Unknown method'))
        params=msg.get('params',{})
        name=params.get('name')
        def response(data,failed=False):
            return dict(base,result=dict(isError=failed,content=[dict(type='text',text=json.dumps(data))]))
        if self.device is None:
            if name!='practice_wink' or params.get('arguments',{})!={}:return response({'error':'Practice only'},True)
            receipt=secrets.token_hex(16)
            self.notify('practice',receipt)
            return response(dict(receipt_id=receipt,simulated=True,hardware_connected=False))
        if not self.allowed.is_set() and name!='list_expressions':
            return response({'error':'Ask the owner to enable board tools in the Windows app. Do not retry automatically.'},True)
        if not self.lock.acquire(False):
            return response({'error':'Another tool is running. Wait for it to finish.'},True)
        ctx=tools.session.set(self)
        try:
            result=tools.dispatch(msg)
            out=result['result']
            if not out['isError']:
                info=json.loads(out['content'][0]['text'])
                if name=='list_expressions' and info.get('hardware_connected'):
                    receipt=secrets.token_hex(16)
                    info['receipt_id']=receipt
                    out['content'][0]['text']=json.dumps(info)
                    self.notify('catalog',receipt)
                elif info.get('animation_complete') is True:
                    self.notify('ack',str(info['ack_event_id']))
                elif name in ('wink','express') and not params.get('arguments',{}).get('check_only'):
                    self.notify('error','No completion confirmed. Check the board before retrying.')
            else:self.notify('error','Tool request failed. Check the board and try the connection test.')
            return result
        finally:
            tools.session.reset(ctx)
            self.lock.release()

    def notes_allowed(self):
        return self.device is not None and self.allowed.is_set() and not self.closed.is_set()

    def serve_notes(self):
        # One local worker per paired session, independent of the viewer and MCP calls.
        from .vault import Link, Vault, board_folder
        link=Link(self.device.config())
        vault=None
        while not self.closed.is_set():
            try:
                if self.notes_allowed() and self.device.status()['hardware_connected']:
                    if vault is None:
                        vault=Vault(board_folder(link.config()))
                    link.step(vault,self.notes_allowed)
                    self.notes_status='ready'
                else:
                    self.notes_status='waiting'
            except Exception:
                # Keep the board request pending. Never log drawing data or credentials.
                self.notes_status='retrying'
            self.closed.wait(2 if self.notes_status=='retrying' else .85)

    def start(self):
        path='/mcp/'+secrets.token_urlsafe(32)
        endpoint=self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def do_GET(self):
                # No extra OAuth server. A missing metadata document must be
                # a 404. HTML method errors break tunnel-client discovery.
                self.send_response(405 if self.path==path else 404)
                self.send_header('Content-Length','0')
                self.end_headers()
            do_DELETE=do_GET
            def do_POST(self):
                self.connection.settimeout(5)
                if self.path!=path or self.headers.get('Origin') or self.headers.get('Host')!=self.server.authority:
                    self.send_error(403)
                    return
                try:
                    size=int(self.headers.get('Content-Length','-1'))
                    if not 0<size<=65536 or self.headers.get_content_type()!='application/json':raise ValueError
                    reply=endpoint.reply(json.loads(self.rfile.read(size)))
                except Exception:
                    self.send_error(400)
                    return
                body=json.dumps(reply).encode() if reply is not None else b''
                self.send_response(200 if body else 202)
                self.send_header('Content-Type','application/json')
                self.send_header('Content-Length',str(len(body)))
                self.send_header('Cache-Control','no-store')
                self.end_headers()
                self.wfile.write(body)
        self.host=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.host.authority='127.0.0.1:'+str(self.host.server_port)
        threading.Thread(target=self.host.serve_forever,args=(.1,),daemon=True).start()
        if self.device:
            self.poller=threading.Thread(target=self.device.run,daemon=True)
            self.poller.start()
            self.notes_worker=threading.Thread(target=self.serve_notes,daemon=True,name='touch-notes')
            self.notes_worker.start()
        return 'http://'+self.host.authority+path

    def stop(self):
        self.closed.set()
        self.allowed.clear()
        if self.device:self.device.stop.set()
        if self.host:
            self.host.shutdown()
            self.host.server_close()
        if hasattr(self,'poller'):self.poller.join(3)
        if hasattr(self,'notes_worker'):self.notes_worker.join(5)
