"""Practice-only local HTTP adapter. Exposes one simulated wink."""
import json,secrets,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import lesson

class Help(Exception):
    """Safe to display."""

class Endpoint:
    def __init__(self,folder,cfg,notify):
        if cfg is not None:raise ValueError('Simulation only')
        self.notify=notify
        self.closed=threading.Event()

        self.host=None

    def reply(self,msg):
        if self.closed.is_set() or not isinstance(msg,dict) or msg.get('jsonrpc')!='2.0':
            raise ValueError
        if not isinstance(msg.get('params',{}),dict):raise ValueError
        return lesson.answer(msg)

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
        return 'http://'+self.host.authority+path

    def stop(self):
        self.closed.set()
        if self.host:
            self.host.shutdown()
            self.host.server_close()
