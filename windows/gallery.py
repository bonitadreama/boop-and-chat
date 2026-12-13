# SPDX-License-Identifier: GPL-3.0-only
"""Touch Notes desktop viewer and local board service."""
from pathlib import Path
import datetime as dt
import sys, threading, queue, os
import tkinter as tk
from tkinter import filedialog, messagebox
from PIL import Image,ImageDraw,ImageTk
from kitlink.vault import Vault,Link,lines,COLORS,HOME

NAVY='#101923'
PAPER='#122935'
INK='#f4f6f3'
MINT=COLORS['mint']
ROSE=COLORS['pink']
DIM='#adc5cd'
PANEL='#1c303e'

def render(wire,color,side,count=192):
    size=side*2
    image=Image.new('RGB',(size,size),PAPER)
    d=ImageDraw.Draw(image)
    for i in range(1,18):
        for j in range(1,18):
            x,y=i*size/18,j*size/18
            r=size/400
            d.ellipse((x-r,y-r,x+r,y+r),'#294553')
    r=size/125
    for stroke in lines(wire):
        points=[tuple(round(size*(.05+.9*v/255)) for v in p) for p in stroke[:count]]
        if len(points)>1:
            d.line(points,color,width=round(2*r),joint='curve')
        for x,y in points:
            d.ellipse((x-r,y-r,x+r,y+r),color)
        count-=len(points)
        if count<=0:
            break
    return image.resize((side,side),Image.Resampling.LANCZOS)

class Gallery:
    def __init__(self,w,cfg):
        self.cfg=cfg
        vault=Vault(HOME / cfg['mac'].replace(':',''))
        self.w=w
        self.vault=vault
        self.timer=None
        self.current=None
        w.title('Touch Notes   •   Boop & Chat')
        w.configure(bg=NAVY)
        w.resizable(False,False)
        def label(parent,text,sz,fg=INK):
            obj=tk.Label(parent,text=text,font=('Segoe UI Semibold',sz),bg=NAVY,fg=fg)
            obj.pack(anchor='w')
            return obj
        def button(parent,name,fn,bg=PANEL):
            obj=tk.Button(parent,text=name,command=fn,font=('Segoe UI Semibold',10),bd=0,
                          bg=bg,fg=INK if bg==PANEL else NAVY,padx=14,pady=8,cursor='hand2',
                          activebackground=MINT,activeforeground=NAVY,disabledforeground='#748996')
            obj.pack(side='left',padx=(0,8))
            return obj
        left=tk.Frame(w,bg=NAVY)
        left.pack(side='left',fill='y',padx=(26,18),pady=24)
        label(left,'B O O P   &   C H A T',9,MINT)
        label(left,'Touch Notes',23)
        self.status=label(left,'Checking board…',10,DIM)
        self.list=tk.Listbox(left,width=25,height=13,font=('Segoe UI',11),bg=PANEL,fg=INK,bd=0,
                            selectbackground=ROSE,selectforeground=NAVY,highlightthickness=0,exportselection=False)
        self.list.pack(fill='both',expand=True,pady=16)
        self.list.bind('<<ListboxSelect>>',self.select)
        label(left,'Tap Save on a reply to keep\nboth drawings on this PC.',10,DIM)
        right=tk.Frame(w,bg=NAVY)
        right.pack(side='left',padx=(0,26),pady=24)
        self.title=label(right,'Your collection',16)
        self.date=label(right,'Open Draw on the Waveshare',10,DIM)
        self.art=tk.Canvas(right,width=392,height=392,bg=PAPER,highlightthickness=0)
        self.art.pack(pady=14)
        row=tk.Frame(right,bg=NAVY)
        row.pack(anchor='w')
        self.play=button(row,'Replay',lambda:self.paint(True),MINT)
        self.flip=button(row,'See yours',self.turn)
        self.export=button(row,'Export PNG',self.png)
        for b in (self.play,self.flip,self.export):
            b.config(state='disabled')
        self.reload()
        self.events=queue.Queue()
        self.stop=threading.Event()
        w.protocol('WM_DELETE_WINDOW',self.close)
        threading.Thread(target=self.worker,daemon=True).start()
        self.check()

    def close(self):
        self.stop.set()
        self.w.destroy()

    def worker(self):
        link=Link(self.cfg)
        while not self.stop.is_set():
            try:
                action=link.step(self.vault)
                self.events.put(('Board connected',action))
            except Exception:
                self.events.put(('Check board or Wi-Fi',None))
            self.stop.wait(.85)

    def check(self):
        if self.stop.is_set():return
        while not self.events.empty():
            state,action=self.events.get()
            self.status.config(text=state,fg=MINT if state=='Board connected' else DIM)
            if action=='saved' or self.ids!=self.vault.numbers():
                self.reload()
        self.w.after(250,self.check)

    def reload(self):
        self.ids=self.vault.numbers()
        self.list.delete(0,'end')
        for n in self.ids:
            record=self.vault.read(n)
            when=dt.datetime.fromisoformat(record['time'])
            name=when.strftime('%b %d   %I:%M %p')
            self.list.insert('end',f'  #{n}    {name}')
        if self.ids:
            self.list.selection_set(0)
            self.select()

    def select(self,*_):
        if not self.list.curselection():
            return
        self.n=self.ids[self.list.curselection()[0]]
        self.current=self.vault.read(self.n)
        self.own=False
        self.play.config(state='normal')
        self.export.config(state='normal')
        self.flip.config(state='normal' if self.current['mine'] else 'disabled')
        self.paint(False)

    def turn(self):
        self.own=not self.own
        self.paint(True)

    def paint(self,animate):
        if self.timer:
            self.w.after_cancel(self.timer)
            self.timer=None
        item=self.current
        self.title.config(text=f'#{self.n}   '+('Your sketch' if self.own else 'From your chat'))
        self.date.config(text=dt.datetime.fromisoformat(item['time']).strftime('%B %d, %Y   ·   %I:%M %p'))
        self.flip.config(text='See reply' if self.own else 'See yours')
        self.wire=item['mine' if self.own else 'answer']
        self.color=ROSE if self.own else COLORS[item['color']]
        length=sum(map(len,lines(self.wire)))
        def frame(n):
            self.image=ImageTk.PhotoImage(render(self.wire,self.color,392,n))
            self.art.delete('all')
            self.art.create_image(0,0,image=self.image,anchor='nw')
            self.timer=None
            if n<length:
                self.timer=self.w.after(max(32,1700//length),frame,min(length,n+max(1,length//45)))
        frame(1 if animate else length)

    def png(self):
        path=filedialog.asksaveasfilename(defaultextension='.png',filetypes=[('PNG image','*.png')],
                initialfile=f'touch-note-{self.n}-'+('mine' if self.own else 'reply')+'.png')
        if path:
            try:
                render(self.wire,self.color,1440).save(path,'PNG')
            except OSError:
                messagebox.showerror('Touch Notes','Could not export. Try another folder.')
