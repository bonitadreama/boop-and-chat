"""One temporary client per setup. No access to saved profiles or other bridges."""
import hashlib, http.client, json, os, re, subprocess, sys, tempfile, threading
from pathlib import Path
from practice_endpoint import Help, Endpoint
import practice_job as job

BASE=Path(__file__).resolve()
BIN=BASE.parent
PINS={'tunnel-client.exe':'db5a5320d34e958df3622c10f3c5419cc87fdfcef4d902eb242fb2649c14107d',
      'cloudflared.exe':'48932dd962764eab414dd38b8975ae5c04a214aec27312bc6837ea130fc8d9d3'}

def validate_id(tid):
    if not re.fullmatch('tunnel_[a-zA-Z0-9_-]{12,100}',tid):
        raise Help('Copy the whole ID beginning with tunnel_ from the Tunnels page.')

def validate(tid,key):
    validate_id(tid)
    if not re.fullmatch('sk-(?!admin-)[A-Za-z0-9_-]{20,512}',key):
        raise Help('Paste a dedicated project secret key beginning with sk-. Never use an admin key.')

def profile(folder,tid,url):
    for name,pin in PINS.items():
        if not (BIN/name).is_file():
            raise Help('Extract the Windows x64 v0.0.22 client beside BoopAndChat.pyw first.')
        with (BIN/name).open('rb') as stream:
            if hashlib.file_digest(stream,'sha256').hexdigest()!=pin:
                raise Help('Client verification failed. Use the official x64 v0.0.22 client.')
    env={k:v for k,v in os.environ.items() if k.upper() in
         ('SYSTEMROOT','WINDIR','TEMP','TMP','LOCALAPPDATA','APPDATA','USERPROFILE','PROGRAMDATA','SYSTEMDRIVE')}
    env['PATH']=str(BIN)+';'+os.environ['SystemRoot']+r'\System32'
    args=['--profile','boop-chat','--profile-dir',str(folder)]
    exe=str(BIN/'tunnel-client.exe')
    opts=dict(cwd=str(folder),env=env,creationflags=subprocess.CREATE_NO_WINDOW,
              stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    subprocess.run([exe,'init',*args,'--mcp-server-url',url,'--tunnel-id',tid,
                    '--health-listen-addr','127.0.0.1:0','--control-plane-api-key-ref','env:BOOP_KEY'],
                   check=True,timeout=12,**opts)
    return [exe,'run',*args,'--health.url-file',str(folder/'health.url')],opts

WAITING='Waiting for the tunnel to connect…'

def connection_status(health):
    # A running local server can report ready even as every remote poll fails.
    plane=health.get('components',{}).get('control-plane',{})
    details=plane.get('details',{})
    if plane.get('status')=='degraded' or details.get('consecutive_failures'):
        code=str(details.get('http_status',''))
        if code=='401':
            raise Help('Sign-in failed (401). Re-enter the full active key from the project that owns this tunnel. Check the account and tunnel ID.')
        if code=='403':
            raise Help('Access denied (403). Check the organization, tunnel ID and Tunnels Read + Use permissions.')
        if code=='429':return 'Tunnel limited (429). Let the client retry before sending another request.'
        return 'Tunnel offline. Retrying… Check your internet connection and account.'
    if health.get('ready') is True and plane.get('status')=='ok' and plane.get('state')=='polling':
        return 'Tunnel polling  •  Watch First wink'
    return WAITING

def poll_status(folder):
    try:
        addr=(folder/'health.url').read_text().strip()
        port=re.fullmatch(r'http://127\.0\.0\.1:([0-9]{1,5})/?',addr)
        if not port:return WAITING
        conn=http.client.HTTPConnection('127.0.0.1',int(port[1]),timeout=.6)
        try:
            conn.request('GET','/health?details=true')
            response=conn.getresponse()
            return connection_status(json.loads(response.read(262144)))
        finally:conn.close()
    except (OSError,http.client.HTTPException,ValueError,OverflowError,TypeError,AttributeError):return WAITING

class Connection:
    def __init__(self,notify):
        self.notify=notify
        self.cancel=threading.Event()
        self.endpoint=None

    def stop(self):
        self.cancel.set()
        if self.endpoint:
            self.endpoint.closed.set()


    def run(self,tid,key,cfg):
        failure=''
        proc=None
        handle=None
        try:
            validate(tid,key)
            with tempfile.TemporaryDirectory(prefix='BoopChat-',ignore_cleanup_errors=True) as tmp:
                try:
                    folder=Path(tmp)
                    self.endpoint=Endpoint(folder,cfg,self.notify)
                    if self.cancel.is_set():return
                    command,opts=profile(folder,tid,self.endpoint.start())
                    if self.cancel.is_set():return
                    opts['env']['BOOP_KEY']=key
                    key=None
                    try:proc=subprocess.Popen(command,**opts)
                    finally:opts['env'].pop('BOOP_KEY',None)
                    handle=job.own(proc)
                    self.notify('started','Client running  •  Waiting for ChatGPT')
                    previous=None
                    while not self.cancel.wait(1):
                        if proc.poll() is not None:
                            raise Help('Client stopped. Check the key’s Tunnels permissions, account, tunnel ID and internet connection.')
                        status=poll_status(folder)
                        if status!=previous:
                            previous=status
                            self.notify('health',status)
                finally:
                    if handle:job.close(handle)
                    if self.endpoint:self.endpoint.stop()
                    if proc and proc.poll() is None:
                        proc.terminate()
                        proc.wait(timeout=5)
        except Help as exc:failure=str(exc)
        except Exception:failure='Could not start or maintain the local client. Check the downloaded files and retry.'
        finally:self.notify('end',failure)
