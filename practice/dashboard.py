"""Boop & Chat Windows command center. Practice can run entirely offline."""
import json
import re
import tkinter as tk
from tkinter import messagebox
import lesson
from studio import BG,CARD,DIM,INK,MINT,PINK,GOLD,label,button,face,expressions,pad

def latest():
    try:
        with (lesson.HERE/'receipts.txt').open('rb') as f:
            f.seek(max(0,f.seek(0,2)-512))
            rows=f.read().decode('ascii','ignore').splitlines()
    except FileNotFoundError:
        return None
    if rows:
        row=re.fullmatch(r'\S+  SIMULATED  (LOCAL|TOOL)  ([0-9a-f]{32})',rows[-1])
        if row:return row.groups()

class Center:
    def __init__(self,w,extension=None):
        self.w=w
        self.strokes=[]
        try:self.last=latest()
        except OSError:self.last=None
        self.timer=None
        self.active=''
        self.nav={}
        w.title('Boop & Chat   /   Command center')
        w.configure(bg=BG)
        w.resizable(False,False)
        rail=tk.Frame(w,bg=CARD,padx=17,pady=24)
        rail.pack(side='left',fill='y')
        label(rail,'Boop & Chat',18,MINT,True).pack(anchor='w')
        label(rail,'WINDOWS     /     PREVIEW',9,DIM).pack(anchor='w',pady=(1,22))
        self.page=tk.Frame(w,bg=BG,padx=28,pady=23)
        self.page.pack(side='left',fill='both',expand=True)
        self.badge=label(rail,'Practice only' if not extension else 'Checking bridge…',10,PINK,True)
        self.badge.pack(side='bottom',anchor='w')
        if extension:extension(self)
        self.section(rail,'PLAYGROUND')
        self.add('First wink',self.home)
        self.add('Expression studio',self.samples)
        self.add('Sketch pad',self.sketch)
        self.add('ChatGPT test',self.guide)
        self.open(next(iter(self.nav)))
        self.poll()

    def section(self,rail,text):
        self.rail=rail
        label(rail,text,9,DIM,True).pack(anchor='w',pady=(12,4))

    def add(self,name,fn):
        b=button(self.rail,name,lambda:self.open(name))
        b.configure(anchor='w',width=19)
        b.pack(fill='x',pady=1)
        self.nav[name]=(b,fn)

    def open(self,name):
        if self.active=='ChatGPT test' and hasattr(self,'setup') and hasattr(self.setup,'key'):
            self.setup.key.set('')
        self.active=name
        if self.timer is not None:
            self.w.after_cancel(self.timer)
            self.timer=None
        for child in self.page.winfo_children():child.destroy()
        for key,(b,_) in self.nav.items():
            b.configure(bg=MINT if key==name else CARD,fg=BG if key==name else INK)
        self.nav[name][1]()
        self.w.update_idletasks()
        width=max(740,self.w.winfo_reqwidth())
        height=max(540,self.w.winfo_reqheight())
        self.w.geometry(f'{width}x{height}')

    def title(self,name,sub):
        label(self.page,name,21,INK,True).pack(anchor='w')
        label(self.page,sub,10,DIM).pack(anchor='w',pady=(0,10))

    def home(self):
        self.title('Your first wink','Simulated on this PC   /   No board required')
        self.eyes=tk.Canvas(self.page,width=340,height=190,bg=BG,highlightthickness=0)
        self.eyes.pack()
        face(self.eyes,'neutral')
        button(self.page,'Practice a wink',self.wink,MINT).pack(pady=9)
        self.status=label(self.page,'Click above to create a local receipt.',11,INK,True)
        self.status.pack(pady=6)
        self.code=label(self.page,'',11,MINT)
        self.code.configure(font=('Consolas',12))
        self.code.pack()
        button(self.page,'Copy last receipt',self.copy).pack(pady=9)
        if self.last:self.receipt(False)
        if self.last:self.status.configure(text="Previous receipt   /   "+self.last[0])

    def copy(self):
        if self.last:
            self.w.clipboard_clear()
            self.w.clipboard_append(self.last[1])
            self.status.configure(text='Receipt copied   /   '+self.last[0])

    def receipt(self,animate=True):
        if self.active!='First wink':return
        self.status.configure(text='Local practice wink' if self.last[0]=='LOCAL' else 'Tool request received on this PC')
        self.code.configure(text=self.last[1])
        if animate:
            face(self.eyes,'wink')
            if self.timer is not None:self.w.after_cancel(self.timer)
            self.timer=self.w.after(1150,lambda:face(self.eyes,'neutral'))

    def wink(self):
        try:
            reply=lesson.answer(dict(id=1,method='tools/call',params=dict(name='practice_wink')),source='LOCAL')
            self.last=('LOCAL',json.loads(reply['result']['content'][0]['text'])['receipt_id'])
            self.receipt()
        except OSError:
            messagebox.showerror('Practice','Extract the files to a folder you can write to.')

    def poll(self):
        try:
            row=latest()
            if row and row!=self.last:
                self.last=row
                self.receipt()
        except OSError:
            if self.active=='First wink':self.status.configure(text='Check access to receipts.txt')
        self.w.after(400,self.poll)

    def samples(self):
        self.title('Expression studio','17 local previews   /   These never send a command.')
        expressions(self.page)

    def sketch(self):
        self.title('Sketch pad','Draw with your mouse. Export before closing to keep a copy.')
        pad(self.page,self.strokes)

    def guide(self):
        if not hasattr(self,'setup'):
            from connect import Setup
            self.setup=Setup(self)
        self.setup.page()

def run(extension=None):
    root=tk.Tk()
    Center(root,extension)
    root.mainloop()
