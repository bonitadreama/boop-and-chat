# SPDX-License-Identifier: GPL-3.0-only
"""Beginner connection flow, independent of USB operations."""
import queue, threading, tkinter as tk, webbrowser, sys
import signin
from tkinter import filedialog
from pathlib import Path
import engine
from kitlink.endpoint import Help, pairing
from kitlink.runtime import Connection, validate, validate_id
from kitlink.saved import Saved
from tkinter import messagebox

BG,PANEL,INK,MINT,GOLD,MUTED='#0b1721','#193444','#f8f4ea','#64e9d4','#ffce76','#b5cdd6'
PLATFORM='https://platform.openai.com/settings/organization/'
PLUGINS='https://chatgpt.com/plugins'

class Wizard:
    def __init__(self,root,hidden=False):
        self.root=root
        self.win=w=tk.Toplevel(root)
        if hidden:w.withdraw()
        w.title('Boop & Chat   /   Connect ChatGPT')
        w.configure(bg=BG)
        w.protocol('WM_DELETE_WINDOW',self.close)
        self.name,self.addr,self.tid,self.key=[tk.StringVar(w) for _ in range(4)]
        self.gallery=None
        self.monitor=None
        self.path=None
        self.live=None
        self.closing=False
        self.events=queue.Queue()
        self.hardware=False
        self.pending=None
        self.remember=tk.BooleanVar(w,False)
        self.label=tk.StringVar(w)
        self.status=tk.StringVar(w)
        from viewport import panel
        self.body=panel(w,BG,24,15)
        self.width=int(w.winfo_fpixels('4.8i'))
        self.home()
        self.tick()

    def text(self,s,color=MUTED,size=10,bold=False):
        t=tk.Label(self.body,bg=BG,fg=color,justify='left',anchor='w',wraplength=self.width,
                   font=('Segoe UI',size,'bold' if bold else 'normal'))
        if isinstance(s,tk.StringVar):t.config(textvariable=s)
        else:t.config(text=s)
        t.pack(fill='x',pady=3)
        return t

    def button(self,s,fn,primary=False):
        b=tk.Button(self.body,text=s,command=fn,font=('Segoe UI',10,'bold'),relief='flat',
                    cursor='hand2',pady=4,bg=MINT if primary else PANEL,fg=BG if primary else INK,
                    activebackground=GOLD,activeforeground=BG)
        b.pack(fill='x',pady=3)
        return b

    def field(self,v,secret=False):
        e=tk.Entry(self.body,textvariable=v,font=('Segoe UI',11),width=36,relief='flat',
                   show='•' if secret else '',exportselection=False)
        e.pack(fill='x',ipady=4,pady=3)
        return e

    def page(self,n,title):
        self.step=n
        self.body.master.yview_moveto(0)
        for c in self.body.winfo_children():c.destroy()
        tk.Frame(self.body,bg=BG,width=self.width,height=1).pack()
        self.text(f'BOOP & CHAT     /     {n} OF 4',MINT,10,True)
        self.text(title,INK,19,True)

    def home(self):
        self.page(1,'Bring your chat along')
        self.text('What’s your companion’s name?   (optional)',INK,11,True)
        self.field(self.name)
        self.text('A nickname for this window only. It stays here for this session. Your existing chat, memory and instructions stay as they are.')
        self.text('Start with practice',GOLD,11,True)
        self.text('Test a wink from your own chat. You’ll need a tunnel and a restricted key. For offline practice, go back home. Use separate tunnels for practice and hardware.')
        self.button('Connect practice without a board',lambda:self.mode(False),True)
        self.text('Already installed with Wi-Fi?',GOLD,11,True)
        self.text('Use your own board’s address and pairing file. This wizard never flashes a board.')
        self.button('Connect my board',lambda:self.mode(True))
        if getattr(sys,'frozen',False):
            self.signin_option()

    def signin_option(self):
        self.text('Windows sign-in',GOLD,11,True)
        try:
            saved=signin.current()
            line=signin.command()
        except (OSError,ValueError):
            self.text('Sign-in launch is unavailable for this copy of the app.')
            return
        if saved is not None and saved!=line:
            self.text('Another copy has a sign-in entry. Turn it off there first.')
            return
        self.text('Open this wizard when you sign in. You still choose when to connect and which tools to allow.')
        enabled=tk.BooleanVar(self.win,saved==line)
        def toggle():
            try:
                signin.configure(enabled.get())
            except (OSError,ValueError):
                enabled.set(not enabled.get())
                messagebox.showerror('Sign-in setting','Could not change Windows startup. Check permissions and other copies of the app.',parent=self.win)
        tk.Checkbutton(self.body,text='Open wizard at sign-in',variable=enabled,command=toggle,
                       bg=BG,fg=INK,selectcolor=PANEL,activebackground=PANEL,
                       activeforeground=INK,font=('Segoe UI',11)).pack(anchor='w',pady=5)
        self.button('Back to home',self.close)

    def mode(self,hardware):
        if self.hardware!=hardware:self.tid.set('')
        self.hardware=hardware
        self.saved=Saved(engine.HOME,hardware)
        self.title='Boop & Chat'+('' if hardware else ' Practice')
        name=' '.join(self.name.get().split())[:32]
        if name.lower().startswith(('sk-','tunnel_')):
            self.name.set('')
            name=''
        self.win.title(self.title+('   /   '+name if name else ''))
        if not hardware:return self.tunnel()
        self.page(1,'Find your board')
        self.text('Use the same trusted Wi-Fi as this PC. The board link uses unencrypted HTTP. Tap Settings below the resting eyes. Use only your own board’s Wi-Fi address.')
        self.text('Board address   ·   for example 192.168.1.25',INK,10,True)
        self.field(self.addr)
        self.text('Choose pairing.json from the verified backup folder made when you installed with Wi-Fi. Keep it private.')
        self.button('Choose pairing file…',self.choose)
        self.text(self.label,GOLD)
        self.text('Only installed offline? Try practice instead. Wi-Fi requires a separate installation.')
        self.button('Continue',self.check_board,True)
        self.button('Back',self.home)

    def choose(self):
        path=filedialog.askopenfilename(parent=self.win,initialdir=engine.BACKUPS,
             title='Choose pairing.json for your board',filetypes=[('Pairing file','pairing.json')])
        if path:
            self.path=Path(path)
            self.label.set(self.path.parent.name+' / '+self.path.name)

    def config(self):
        if not self.hardware:return None
        if not self.path or not (self.path.parent/'verified.txt').is_file():
            raise Help('Choose pairing.json from a completed, verified Wi-Fi install.')
        return pairing(self.path,self.addr.get())

    def check_board(self):
        try:self.config()
        except Help as exc:return self.label.set(str(exc))
        self.tunnel()

    def tunnel(self,message=''):
        if not self.saved.path.is_file():return self.manual(message)
        self.page(2,'Welcome back')
        self.text(self.title,MINT,12,True)
        self.text('Use the tunnel and key saved for this mode in your Windows account. Check that ChatGPT is signed in to the same account as last time.')
        self.text('You will still check the receipt each time. Board controls start locked.')
        self.label.set(message)
        self.text(self.label,GOLD)
        self.button('Reconnect with saved details',self.reconnect,True)
        self.button('Use different details',self.manual)
        self.button('Forget saved connection',self.forget)
        self.button('Back',lambda:self.mode(True) if self.hardware else self.home())

    def reconnect(self):
        try:tid,key=self.saved.read()
        except Exception:return self.label.set('Could not unlock this connection. Use different details or sign in to the original Windows account.')
        self.tid.set(tid)
        self.start(key)

    def forget(self):
        if not messagebox.askyesno('Forget '+self.title+'?', 'Remove this saved key and tunnel ID from this PC? Your OpenAI key and plugin will stay active.',parent=self.win):return
        try:self.saved.forget()
        except OSError:return self.label.set('Windows could not remove the saved details.')
        self.tid.set('')
        self.manual('Saved connection removed.')

    def manual(self,message=''):
        self.page(2,'Make a private tunnel')
        self.text('A tunnel lets ChatGPT reach just these tools while this app runs. Sign in with your own account. Already set up this mode? Reuse its tunnel ID and plugin.')
        self.button('Open OpenAI Tunnels  ↗',lambda:webbrowser.open(PLATFORM+'tunnels'))
        self.text('1    Choose Create tunnel. Name it “'+self.title+'”. For the description, enter “Private device test”.')
        self.text('2    Select your own Platform organization AND your personal ChatGPT workspace. Avoid shared workspaces. Create the tunnel and copy its ID.')
        self.text('If either option is missing, pause. Creation needs Tunnels Read + Manage. Access varies. This wizard never asks you to buy credits.',GOLD)
        self.text('Tunnel ID   ·   starts with tunnel_',INK,10,True)
        self.field(self.tid)
        self.label.set(message)
        self.text(self.label,GOLD)
        self.button('Continue to private key',self.next,True)
        self.button('Back',lambda:self.mode(True) if self.hardware else self.home())

    def next(self):
        try:validate_id(self.tid.get().strip())
        except Help as exc:return self.label.set(str(exc))
        self.tid.set(self.tid.get().strip())
        self.credentials()

    def credentials(self,message=''):
        self.page(3,'Connect this PC')
        self.text('Use the same organization. Choose Create new secret key, select your own project and choose Restricted. Give only Tunnels Read + Use. If unavailable, pause and check permissions.')
        self.button('Open OpenAI API keys  ↗',lambda:webbrowser.open(PLATFORM+'api-keys'))
        self.text('Keep a copy in your password manager for next time. Never paste a key into a chat, screenshot or support ticket.',GOLD)
        self.text('Secret key',INK,10,True)
        self.field(self.key,True)
        self.text('The tunnel client authenticates with OpenAI. Clear your clipboard after pasting.')
        self.remember.set(False)
        tk.Checkbutton(self.body,text='Remember my connection on this PC',variable=self.remember,
            bg=BG,fg=INK,selectcolor=PANEL,activebackground=PANEL,activeforeground=INK,
            font=('Segoe UI',10,'bold')).pack(anchor='w')
        self.text('Optional. After a receipt, save or replace this mode’s key and ID under your Windows login. Leave off on shared logins.')
        if self.hardware:self.text('First we check the board and read its status locally. ChatGPT can check its expression list. Other tools stay locked.')
        self.label.set(message)
        self.text(self.label,GOLD)
        self.button('Connect',self.start,True)
        self.button('Back',self.back)

    def back(self):
        self.key.set('')
        self.tunnel()

    def start(self,saved_key=None):
        self.returning=saved_key is not None
        key=saved_key or self.key.get().strip()
        self.key.set('')
        self.pending=None
        try:
            validate(self.tid.get(),key)
            cfg=self.config()
            if not self.returning and self.remember.get():self.pending=self.saved.seal(self.tid.get(),key)
        except Help as exc:return self.label.set(str(exc))
        except OSError:return self.label.set('Windows protection unavailable. Uncheck Remember to connect once.')
        self.page(3,'Checking the connection…')
        self.text('Checking local files and starting a private session. Keep this window open.')
        self.button('Cancel',self.stop)
        self.live=Connection(lambda k,v:self.events.put((k,v)))
        threading.Thread(target=self.live.run,args=(self.tid.get(),key,cfg),daemon=False).start()

    def plugin(self):
        self.page(4,'Add your private plugin')
        self.text(self.status,MINT)
        self.text('On ChatGPT web, use the same account and workspace. Choose Add → Add custom MCP server. Already added it? Skip to the test.')
        self.button('Open ChatGPT Plugins  ↗',lambda:webbrowser.open(PLUGINS))
        self.text('Name it “'+self.title+'”. Under Connection choose Tunnel. Paste the same tunnel ID. Keep your key out of this form.')
        self.button('Copy tunnel ID',lambda:self.copy(self.tid.get()))
        self.text('For this private tunnel only, select No authentication for the extra sign-in. Review the tools and trust warning. Create and enable the plugin only if you agree.',GOLD)
        self.text('Missing Tunnel? Check the workspace and Tunnels Read + Use. Wait and retry if the client is still starting.')
        self.button('Test in my existing chat',self.test,True)
        self.button('Stop connection',self.stop)

    def copy(self,value):
        self.win.clipboard_clear()
        self.win.clipboard_append(value)
        self.status.set('Copied  •  Paste in ChatGPT')

    def test(self):
        self.page(4,'Check for a real receipt')
        self.text(self.status,MINT)
        self.text('Open your existing chat and select “'+self.title+'” from the tools menu. Send the request below. Review any approval prompt.')
        tool='list_expressions' if self.hardware else 'practice_wink'
        prompt=f'Use {self.title} to call {tool} once. Return the full receipt_id from the tool. If unavailable, say so.'
        self.text(prompt,INK)
        self.button('Copy test request',lambda:self.copy(prompt),True)
        self.text('Compare every character with this window. A spoken “wink” alone does not count.')
        self.text(self.label,GOLD,10,True)
        if self.hardware:
            self.text('Only allow if the IDs match. Anyone with plugin access could request expressions and read recent taps and inferred pickups.')
            self.allow=self.button('IDs match  •  Allow faces, sensors and drawings',self.enable)
            if not self.receipt:self.allow.config(state='disabled')
        self.button('Show plugin steps',self.plugin)
        self.button('Stop connection',self.stop)

    def enable(self):
        if not self.receipt or not self.live or self.live.cancel.is_set():return
        self.live.endpoint.allowed.set()
        self.page(4,'Ready for a wink')
        self.text(self.status,MINT)
        self.text('Keep this app open for faces, sensors and drawings. Save and Replay work with the gallery closed. USB audio is separate.')
        prompt='Use Boop & Chat to wink once. Tell me the ack_event_id only if animation_complete is true.'
        self.text(prompt,INK)
        self.button('Copy wink request',lambda:self.copy(prompt),True)
        self.button('Board status & sensor inbox',self.open_monitor)
        self.button('Touch Notes gallery',self.open_gallery)
        self.button('Copy drawing request',lambda:self.copy('Read my shared sketch once with read_drawing. Reply with draw_reply using the same drawing_id. Check display_confirmed.'))
        self.label.set('Waiting for the board to confirm a face…')
        self.text(self.label,GOLD,11,True)
        self.button('Stop connection',self.stop)

    def open_monitor(self):
        if not self.live or self.live.cancel.is_set() or not self.live.endpoint.allowed.is_set():return
        if self.monitor and self.monitor.win.winfo_exists():
            self.monitor.win.deiconify()
            self.monitor.win.lift()
            return
        from monitor import Monitor
        self.monitor=Monitor(self.win,self.live.endpoint)

    def open_gallery(self):
        if not self.live or self.live.cancel.is_set() or not self.live.endpoint.allowed.is_set():return
        if self.gallery:
            if self.gallery.w.winfo_exists():
                self.gallery.w.deiconify()
                self.gallery.w.lift()
                return
        from gallery import Gallery
        w=tk.Toplevel(self.win)
        try:self.gallery=Gallery(w,self.live.endpoint)
        except Exception:
            w.destroy()
            self.label.set('Could not open the collection. Check Windows storage.')

    def stop_gallery(self):
        if self.monitor and self.monitor.win.winfo_exists():self.monitor.win.destroy()
        self.monitor=None
        if self.gallery and self.gallery.w.winfo_exists():self.gallery.close()
        self.gallery=None

    def tick(self):
        while not self.events.empty():
            kind,value=self.events.get()
            if kind=='end':
                self.stop_gallery()
                self.live=None
                self.pending=None
                if self.closing:return self.close()
                page=self.tunnel if self.saved.path.exists() else self.credentials
                page(value or 'Stopped. Reconnect with the same key and plugin.')
            elif self.live and not self.live.cancel.is_set():
                if kind=='started':
                    self.receipt=False
                    self.label.set('Waiting for the test request…')
                    self.status.set(value)
                    if self.returning:self.test()
                    else:self.plugin()
                elif kind in ('health','discovery'):self.status.set(value)
                elif kind in ('practice','catalog'):
                    if self.live.endpoint.allowed.is_set():continue
                    self.receipt=True
                    if self.pending:
                        try:
                            self.saved.save(self.pending)
                            self.status.set('Connection saved for this Windows login')
                        except OSError:self.status.set('Connected once. Windows could not save the details.')
                        self.pending=None
                    self.label.set(('Practice wink received  •  simulation only' if kind=='practice' else 'Board catalog received')+'\n'+value)
                    if hasattr(self,'allow') and self.allow.winfo_exists():self.allow.config(state='normal')
                elif kind=='ack':self.label.set('Board confirmed a completed expression  •  ACK '+value)
                elif kind=='error':
                    if self.receipt and not self.live.endpoint.allowed.is_set():self.status.set(value)
                    else:self.label.set(value)
        self.win.after(120,self.tick)

    def stop(self):
        self.stop_gallery()
        if self.live:
            self.live.stop()
            self.page(4,'Stopping this session…')

    def close(self):
        self.stop_gallery()
        self.key.set('')
        if self.live:
            self.closing=True
            self.stop()
        else:
            self.win.destroy()
            self.root.deiconify()
