"""Optional Windows x64 practice setup. Connection details stay in this session."""
import queue,threading,tkinter as tk,webbrowser
from studio import label,button,CARD,MINT,INK,DIM,GOLD
from practice_link import Connection,Help,validate

class Setup:
    def __init__(self,ui):
        self.ui=ui
        self.events=queue.Queue()
        self.tid=tk.StringVar(ui.w)
        self.status=tk.StringVar(ui.w,'Practice connection off')
        self.live=None
        self.closing=False
        self.badge=label(ui.rail,'',9,DIM,textvariable=self.status,wraplength=160,justify='left')
        self.badge.pack(side='bottom',anchor='w',pady=6)
        ui.w.protocol('WM_DELETE_WINDOW',self.close)
        self.tick()

    def page(self):
        p=self.ui.page
        self.ui.title('ChatGPT test','Optional   /   One simulated wink tool   /   Windows x64')
        if self.live:
            label(p,'3    Add the private plugin',12,MINT,True).pack(anchor='w',pady=8)
            label(p,'Open Plugins → Add → Add custom MCP server.\nName it Boop and Chat Practice. Choose Tunnel and\npaste your ID. For this private simulator only, select\nNo authentication. Review the warning before creating.',10,INK,justify='left').pack(anchor='w')
            row=tk.Frame(p,bg=p['bg'])
            row.pack(anchor='w',pady=10)
            button(row,'Copy tunnel ID',self.copy).pack(side='left')
            button(row,'Open Plugins',lambda:webbrowser.open('https://chatgpt.com/plugins')).pack(side='left',padx=6)
            label(p,'4    Try it in your own chat',12,MINT,True).pack(anchor='w',pady=8)
            label(p,'Select the plugin. Ask it to call practice_wink once and\nreturn the full receipt_id. Watch First wink and compare\nall 32 characters. Stop here when you finish.',10,INK,justify='left').pack(anchor='w')
            button(p,'Stop connection',self.stop,GOLD).pack(anchor='w',pady=14)
            return
        label(p,'1    Get the official tunnel client',12,MINT,True).pack(anchor='w')
        label(p,'Extract the Windows x64 v0.0.22 package beside this app.\nKeep all its files together. See SETUP.md for help.',10,DIM,justify='left').pack(anchor='w')
        button(p,'Open official releases',lambda:webbrowser.open('https://github.com/openai/tunnel-client/releases')).pack(anchor='w',pady=7)
        label(p,'2    Set up a practice tunnel',12,MINT,True).pack(anchor='w')
        label(p,'Use your own organization and ChatGPT workspace.\nChoose a dedicated key with Tunnels Read and Use only.',10,DIM,justify='left').pack(anchor='w')
        row=tk.Frame(p,bg=p['bg'])
        row.pack(anchor='w',pady=7)
        for text,slug in [('Open Tunnels','tunnels'),('Open API keys','api-keys')]:
            button(row,text,lambda s=slug:webbrowser.open('https://platform.openai.com/settings/organization/'+s)).pack(side='left',padx=(0,8))
        self.key=tk.StringVar(self.ui.w)
        for title,var,mask in [('Tunnel ID',self.tid,''),('Secret key   /   Session only',self.key,'*')]:
            label(p,title,10).pack(anchor='w')
            tk.Entry(p,width=42,textvariable=var,show=mask,font=('Consolas',11),bg=CARD,fg=INK,insertbackground=INK,relief='flat').pack(anchor='w',ipady=5,pady=(0,5))
        button(p,'Connect practice',self.start,MINT).pack(anchor='w',pady=5)

    def copy(self):
        self.ui.w.clipboard_clear()
        self.ui.w.clipboard_append(self.tid.get().strip())

    def start(self):
        if self.live:return
        tid,key=self.tid.get().strip(),self.key.get().strip()
        try:validate(tid,key)
        except Help as exc:
            self.status.set(str(exc))
            return
        self.key.set('')
        self.live=Connection(lambda kind,msg:self.events.put((kind,msg)))
        self.status.set('Starting practice…')
        threading.Thread(target=self.live.run,args=(tid,key,None),daemon=True).start()
        self.ui.open('ChatGPT test')

    def stop(self):
        if self.live:
            self.status.set('Stopping…')
            self.live.stop()

    def close(self):
        if not self.live:return self.ui.w.destroy()
        self.closing=True
        self.stop()

    def tick(self):
        while not self.events.empty():
            kind,value=self.events.get()
            if kind=='end':
                self.live=None
                self.status.set(value or 'Practice connection off')
                if self.closing:return self.ui.w.destroy()
                self.ui.open('ChatGPT test')
            elif self.live and not self.live.cancel.is_set():
                self.status.set(value)
        self.ui.w.after(150,self.tick)
