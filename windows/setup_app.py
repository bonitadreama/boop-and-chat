# SPDX-License-Identifier: GPL-3.0-only
"""Windows installer. Nothing opens a serial port until the user confirms."""
import os,sys,threading,queue
from pathlib import Path
if sys.stdout is None:sys.stdout=open(os.devnull,'w')
if sys.stderr is None:sys.stderr=open(os.devnull,'w')
import tkinter as tk
from tkinter import messagebox, filedialog, ttk
import engine as e
from wizard import Wizard
import signin

BG='#0b1721'
PANEL='#142936'
INK='#f8f4ea'
MINT='#64e9d4'
MUTED='#b5cdd6'
GOLD='#ffce76'

class Window:
    def __init__(self,root):
        self.root=root
        self.events=queue.Queue()
        self.busy=False
        self.last=None
        root.title('Boop & Chat   /   First wink')
        root.configure(bg=BG)
        root.resizable(False,False)
        root.protocol('WM_DELETE_WINDOW',self.close)
        from viewport import panel
        self.shell=panel(root,BG,26,18)
        self.card=tk.Frame(self.shell,bg=BG)
        self.welcome=tk.Frame(self.shell,bg=BG)
        self.build_home()
        header=tk.Frame(self.card,bg=BG)
        header.pack(fill='x')
        self.back=tk.Button(header,text='‹  Home',command=self.home,bg=PANEL,fg=INK,bd=0,padx=10,pady=5,cursor='hand2')
        self.back.pack(side='left')
        self.connect=tk.Button(header,text='Connect ChatGPT  →',command=self.wizard,bg=PANEL,fg=INK,
            font=('Segoe UI',10,'bold'),relief='flat',cursor='hand2')
        self.connect.pack(side='left',padx=8)
        tk.Button(header,text='Studio',command=self.studio,bg=PANEL,fg=INK,relief='flat').pack(side='left')
        eyes=tk.Canvas(header,width=82,height=36,bg=BG,highlightthickness=0)
        eyes.pack(side='right')
        eyes.create_line(9,24,22,11,35,24,width=5,fill=MINT,smooth=True,capstyle='round')
        eyes.create_oval(52,5,66,30,fill=MINT,outline='')
        self.label(self.card,'Install or update',24,INK,True).pack(anchor='w')
        self.label(self.card,'Offline wink demo or full Wi-Fi build with USB audio.',10).pack(anchor='w',pady=(1,12))
        steps=tk.Frame(self.card,bg=PANEL,padx=16,pady=12)
        steps.pack(fill='x')
        self.label(steps,'1    Connect one board',12,INK,True).pack(anchor='w')
        self.label(steps,'Hold BOOT as you plug the board into your PC with a USB data cable. Release BOOT. A blank screen is normal.',10).pack(anchor='w')
        self.status=self.label(steps,'Looking for a board…',10,MINT,True)
        self.status.pack(anchor='w',pady=(6,0))
        self.confirm=tk.BooleanVar()
        self.check=tk.Checkbutton(self.card,text='I checked the model on my board or its packaging.\nWaveshare ESP32-S3-Touch-AMOLED-1.8 V2 • 16 MB',
            variable=self.confirm,command=self.enable,bg=BG,fg=INK,selectcolor=PANEL,
            activeforeground=MINT,activebackground=BG,font=('Segoe UI',10),justify='left',cursor='hand2')
        self.check.pack(anchor='w',pady=10)
        self.label(self.card,'2    Back up, then replace the app',12,INK,True).pack(anchor='w')
        self.label(self.card,'Two matching copies of the entire flash are required. Allow 15–25 minutes. Keep the computer awake and the cable plugged in. Backups may contain passwords. Keep them private.',10).pack(anchor='w')
        self.online=tk.BooleanVar()
        self.opt=tk.Checkbutton(self.card,text='Enable Wi-Fi for ChatGPT, drawings and Touch Notes',variable=self.online,
            command=self.wifi,bg=BG,fg=MUTED,selectcolor=PANEL,activebackground=BG,activeforeground=MINT,
            font=('Segoe UI',10),cursor='hand2')
        self.opt.pack(anchor='w',pady=6)
        self.form=tk.Frame(self.card,bg=BG)
        self.inputs=[]
        for text in ('Network name','Wi-Fi password'):
            col=tk.Frame(self.form,bg=BG)
            col.pack(side='left',padx=(0,8))
            self.label(col,text,9).pack(anchor='w')
            box=tk.Entry(col,font=('Segoe UI',11),width=23,show='*' if self.inputs else '')
            box.pack()
            self.inputs.append(box)
        self.place=tk.Frame(self.card,bg=BG)
        self.place.pack(fill='x')
        self.note=self.label(self.place,'3    After verification, reconnect normally without BOOT.',10,GOLD)
        self.note.pack(anchor='w',pady=5)
        self.bar=ttk.Progressbar(self.place,maximum=100,length=465)
        self.bar.pack(fill='x',pady=(0,10))
        self.action=tk.Button(self.place,command=lambda:self.begin(None),text='Back up & install',bg=MINT,fg=BG,
            disabledforeground='#416461',relief='flat',font=('Segoe UI',12,'bold'),pady=7,cursor='hand2')
        self.action.pack(fill='x')
        foot=tk.Frame(self.place,bg=BG)
        foot.pack(fill='x',pady=(8,0))
        for text,fn in [('Open backups',self.folder),('Update…',self.update),('Restore saved app…',self.restore)]:
            b=tk.Button(foot,text=text,bg=BG,fg=MUTED,activebackground=PANEL,activeforeground=INK,
                        command=fn,relief='flat',cursor='hand2',font=('Segoe UI',10))
            b.pack(side='left' if text.startswith('Open') else 'right')
        self.current=None
        self.enable()
        self.home()
        self.poll()
        self.drain()

    def build_home(self):
        from studio import face,button
        panel=self.welcome
        self.label(panel,'BOOP & CHAT     /     WINDOWS ALPHA 2',10,MINT,True).pack(anchor='w')
        self.label(panel,'Your first wink',23,INK,True).pack(anchor='w',pady=(6,0))
        self.label(panel,'Try the eyes right here. No board, account or key needed.',10).pack(anchor='w')
        self.eyes=tk.Canvas(panel,width=340,height=180,bg=BG,highlightthickness=0)
        self.eyes.pack()
        face(self.eyes,'neutral')
        self.revert=None
        self.hint=self.label(panel,'Local preview only. Nothing is sent to your board.',10,MUTED)
        self.hint.pack(pady=(0,8))
        row=tk.Frame(panel,bg=BG)
        row.pack(fill='x')
        button(row,'Try a wink',self.wink,MINT).pack(side='left',expand=True,fill='x',padx=(0,4))
        button(row,'Faces & sketch pad',self.studio).pack(side='left',expand=True,fill='x')
        tk.Frame(panel,height=1,bg=PANEL).pack(fill='x',pady=16)
        button(panel,'Connect ChatGPT',self.wizard).pack(fill='x')
        self.label(panel,'Practice with a private tunnel or connect a paired board.',10).pack(anchor='w',pady=(3,14))
        button(panel,'Set up or update a Waveshare',self.install_page).pack(fill='x')
        self.label(panel,'Experimental hardware tools. Use a spare board only.',10,GOLD).pack(anchor='w',pady=(3,0))

    def wink(self):
        from studio import face
        if self.revert is not None:self.root.after_cancel(self.revert)
        self.hint.configure(text='You made a local wink. Try another face in the studio.',fg=MINT)
        face(self.eyes,'wink')
        self.revert=self.root.after(1250,lambda:face(self.eyes,'neutral'))

    def home(self):
        if self.busy:return
        self.current=None
        self.confirm.set(False)
        for item in self.inputs:item.delete(0,'end')
        self.online.set(False)
        self.wifi()
        self.card.pack_forget()
        self.welcome.pack(fill='x')
        self.shell.master.yview_moveto(0)
        self.enable()

    def install_page(self):
        if self.busy:return
        self.welcome.pack_forget()
        self.card.pack(fill='x')
        self.status.configure(text='Looking for a board…')
        self.shell.master.yview_moveto(0)
        self.enable()

    def studio(self):
        if self.busy:return
        from studio import expressions,pad
        window=tk.Toplevel(self.root)
        window.title('Local previews • No commands sent')
        tabs=ttk.Notebook(window)
        tabs.pack()
        for title,draw in [('Expressions',expressions),('Sketch pad',lambda p:pad(p,[]))]:
            pane=tk.Frame(tabs,bg=BG,padx=16,pady=10)
            tabs.add(pane,text=title)
            draw(pane)

    def wizard(self):
        if self.busy:return
        self.home()
        self.root.withdraw()
        Wizard(self.root)

    def label(self,parent,text,size,color=MUTED,bold=False):
        return tk.Label(parent,text=text,bg=parent['bg'],fg=color,justify='left',wraplength=455,
            font=('Segoe UI',size,'bold' if bold else 'normal'))

    def wifi(self):
        if self.online.get():
            self.form.pack(before=self.place,anchor='w')
            self.note.config(text='Use trusted 2.4 GHz Wi-Fi only. Credentials stay in flash. The local bridge uses HTTP. ChatGPT setup is separate.')
        else:
            self.form.pack_forget()
            self.note.config(text='After verification, reconnect without BOOT and tap the screen.')

    def enable(self):
        self.back.config(state='disabled' if self.busy else 'normal')
        self.connect.config(state='disabled' if self.busy else 'normal')
        self.action.config(state='normal' if self.current and self.confirm.get() and not self.busy else 'disabled')

    def poll(self):
        if self.card.winfo_manager() and not self.busy and self.root.state()!='withdrawn':
            try:
                p=e.unique(e.candidates())
                current=(p.device,p.serial_number)
                text=f'{p.device} detected • confirm the exact model below'
            except e.Stop as err:
                current,text=None,str(err)
            except Exception:
                current,text=None,'Cannot check USB. Reconnect and restart this app.'
            if self.current!=current:self.confirm.set(False)
            self.current=current
            self.status.config(text=text)
            self.enable()
        self.root.after(1200,self.poll)

    def close(self):
        if self.busy:
            messagebox.showinfo('Keep connected','Please wait for verification before closing.')
        else:self.root.destroy()

    def folder(self):
        e.BACKUPS.mkdir(exist_ok=True,parents=True)
        os.startfile(str(self.last or e.BACKUPS))

    def update(self):
        if self.busy:return
        if not self.current or not self.confirm.get():
            messagebox.showinfo('Check your board','Connect in BOOT mode and confirm the model first.')
            return
        f=filedialog.askopenfilename(title='Choose backup.json from your last verified install',initialdir=e.BACKUPS,
                                     filetypes=[('Backup manifest','backup.json')])
        if f and Path(f).name=='backup.json' and messagebox.askokcancel('Update this board?',
            'Make two fresh backups, verify the current installation and install the bundled app. Your existing Wi-Fi and pairing settings will be reused.'):
            self.begin(None,Path(f).parent)

    def restore(self):
        if self.busy:return
        if not self.current or not self.confirm.get():
            messagebox.showinfo('Check the board','Connect in BOOT mode and confirm the model first.')
            return
        f=filedialog.askopenfilename(title='Pick backup.json from this board',initialdir=e.BACKUPS,
                                     filetypes=[('Backup manifest','backup.json')])
        if f and Path(f).name=='backup.json' and messagebox.askokcancel('Restore saved app?',
            'Back up the current flash twice, then replace only the app sectors saved by that install. Settings and other partitions stay as they are. Use this only to undo that installation.'):
            self.begin(Path(f).parent)

    def begin(self,restore,update=None):
        if self.busy or not self.current or not self.confirm.get():return
        ssid,pw=('','')
        if self.online.get() and not restore and not update:
            ssid,pw=[x.get() for x in self.inputs]
            if not ssid or not pw:
                messagebox.showerror('Missing Wi-Fi details','Fill both fields or untick Wi-Fi for the offline demo.')
                return
        self.busy=True
        self.enable()
        self.check.config(state='disabled')
        self.opt.config(state='disabled')
        self.inputs[1].delete(0,'end')
        self.form.pack_forget()
        self.status.config(text='Checking your board…')
        self.note.config(text='Keep USB connected until the final result.')
        self.bar['value']=0
        threading.Thread(target=self.worker,args=(self.current,ssid,pw,restore,update),daemon=False).start()

    def worker(self,port,ssid,pw,restore,update):
        board=None
        phase=0
        def report(msg,percent):
            nonlocal phase
            phase=percent
            self.events.put(('progress',msg,percent))
        try:
            app,table=e.assets()
            if not restore:e.personalize(app,ssid,pw)
            board=e.Board(port)
            path=e.transfer(board,app,table,report,ssid=ssid,password=pw,restore=restore,update=update)
            msg='Reconnect without BOOT. '
            msg+=('Check your previous app.' if restore else 'Use Connect ChatGPT with the pairing file in this folder.' if (path/'pairing.json').is_file() else 'Tap the screen for a local test wink.')
            result=('ok',msg,path)
        except Exception as err:
            msg=str(err) if isinstance(err,e.Stop) else 'USB or disk error. Check the cable, free space and BOOT mode.'
            if phase>=82:msg+=' The app may have changed. Keep your backup and use Restore.'
            else:msg+=' No flash write started.'
            result=('stop',msg,None)
        finally:
            if board:
                try:board.close()
                except Exception:pass
        self.events.put(result)

    def drain(self):
        while not self.events.empty():
            kind,msg,value=self.events.get()
            if kind=='progress':
                self.bar['value']=value
                self.status.config(text=f'{value}%   {msg}')
                continue
            self.busy=False
            self.last=value
            self.confirm.set(False)
            self.check.config(state='normal')
            self.opt.config(state='normal')
            self.online.set(False)
            self.note.config(text=msg)
            self.enable()
            if kind=='stop':messagebox.showwarning('Setup stopped',msg)
            else:messagebox.showinfo('App verified',msg+'\n\nPrivate backup folder: '+str(value))
        self.root.after(120,self.drain)


if __name__=='__main__':
    if '--self-test' in sys.argv:
        import esptool
        from serial.tools import list_ports
        from esptool.targets.esp32s3 import ESP32S3ROM
        from esptool.loader import StubFlasher
        StubFlasher(ESP32S3ROM)
        e.personalize(e.assets()[0])
        from unittest.mock import patch
        with patch.object(e,'candidates',return_value=[]):
            root=tk.Tk()
            root.withdraw()
            ui=Window(root)
            root.update_idletasks()
            if str(ui.action['state'])!='disabled':sys.exit(2)
            assert ui.welcome.winfo_manager() and not ui.card.winfo_manager()
            ui.wink()
            assert 'local wink' in ui.hint['text']
            ui.install_page()
            assert ui.card.winfo_manager()
            ui.online.set(True)
            ui.wifi()
            root.update_idletasks()
            ui.inputs[1].insert(0,'example only')
            ui.home()
            assert not ui.inputs[1].get() and not ui.online.get()
            w=Wizard(root,hidden=True)
            w.mode(True)
            w.mode(False)
            w.credentials()
            w.receipt=False
            w.plugin()
            w.test()
            root.update_idletasks()
            import gallery, studio
            from kitlink.vault import Vault
            from kitlink.runtime import profile
            from kitlink import tools
            assert len(tools.dispatch(dict(id=1,method='tools/list'))['result']['tools'])==7
            assert gallery.render('0000ffff/ff00','#ffa7cc',64).size==(64,64)
            assert len(studio.FACES)==17
            import tempfile
            with tempfile.TemporaryDirectory() as tmp:
                assert Vault(Path(tmp)).numbers()==[]
                profile(Path(tmp),'tunnel_'+'a'*32,'http://127.0.0.1:12345/mcp/test')
            root.destroy()
        sys.exit(0)
    else:
        app=tk.Tk()
        window=Window(app)
        if signin.FLAG in sys.argv:
            window.wizard()
        app.mainloop()
