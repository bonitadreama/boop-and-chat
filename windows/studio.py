# SPDX-License-Identifier: MIT
# See ../practice/LICENSE
"""Offline expression samples and a scratch pad. No board or network access."""
import math
import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path

BG='#0b1721'
CARD='#142937'
INK='#f7f4ec'
DIM='#abc5ce'
MINT='#64e9d4'
PINK='#ffa7cc'
GOLD='#ffd07e'
FACES='neutral blink suspicious wink happy chompy side-eye wide soft sleepy booped tink thinking chaos smug curious heart-eyes'.split()

def label(parent,text,size=11,color=INK,bold=False,**kw):
    return tk.Label(parent,text=text,bg=parent['bg'],fg=color,anchor='w',
                    font=('Segoe UI',size,'bold' if bold else 'normal'),**kw)

def button(parent,text,action,color=CARD):
    return tk.Button(parent,text=text,command=action,font=('Segoe UI Semibold',10),
                     bg=color,fg=INK if color==CARD else BG,bd=0,relief='flat',padx=12,pady=7,
                     activebackground=MINT,activeforeground=BG,cursor='hand2')

def face(c,name):
    c.delete('all')
    col=GOLD if name in ('booped','tink') else MINT
    def line(*pts,color=col,width=8):
        c.create_line(*pts,fill=color,width=width,smooth=True,capstyle='round',joinstyle='round')
    def dot(x,y,r,color):
        c.create_oval(x-r,y-r,x+r,y+r,fill=color,outline='')
    for i,x in enumerate((104,236)):
        y=89
        if name=='heart-eyes':
            points=[]
            for j in range(72):
                a=j*math.pi/36
                points.extend((x+37*math.sin(a)**3,y-2.3*(13*math.cos(a)-5*math.cos(2*a)-2*math.cos(3*a)-math.cos(4*a))))
            c.create_polygon(*points,fill=PINK)
        elif name in ('happy','chompy','booped') or (name=='wink' and i==0):
            line(x-32,y+9,x,y-34,x+32,y+9,width=12)
        elif name in ('blink','sleepy','soft'):
            line(x-30,y,x,y+(24 if name=='soft' else 5),x+30,y)
            if name=='sleepy':line(x-24,y-20,x+22,y-20,width=4)
        elif name=='chaos':
            for sign in (-1,1):line(x-23,y+sign*23,x+23,y-sign*23,color=PINK if i else MINT)
        else:
            r=42 if name=='wide' else 34
            h=22 if name in ('smug','suspicious','side-eye') else 30 if name=='curious' and not i else 40
            c.create_oval(x-r,y-h,x+r,y+h,fill=col,outline='')
            u=x+{'side-eye':17,'thinking':-11,'suspicious':7}.get(name,0)
            v=y-(15 if name=='thinking' else 0)
            dot(u,v,14 if name!='wide' else 8,BG)
            dot(u-5,v-5,4,INK)
            if name in ('curious','smug','suspicious','side-eye'):
                b=y-h-(26 if i and name!='suspicious' else 11)
                line(x-26,b+(8 if i else -6),x+26,b,width=5)
    if name in ('happy','soft','heart-eyes','wink','booped'):
        line(151,147,170,171,189,147,width=5,color=PINK if name=='heart-eyes' else col)
    if name in ('chompy','curious'):
        r=18 if name=='chompy' else 8
        dot(170,146,r,MINT)
        dot(170,146,r-5,BG)
    if name=='smug':line(155,150,179,158,194,138,width=5)
    if name=='thinking':
        for i in range(3):dot(253+i*16,25,3+i,GOLD)
    if name=='tink':
        for x in (36,304):
            line(x-9,50,x+9,50,width=4)
            line(x,41,x,59,width=4)

def expressions(parent):
    c=tk.Canvas(parent,width=340,height=190,bg=BG,highlightthickness=0)
    c.pack()
    grid=tk.Frame(parent,bg=BG)
    grid.pack()
    buttons={}
    def show(name):
        face(c,name)
        for key,b in buttons.items():
            b.configure(bg=MINT if key==name else CARD,fg=BG if key==name else INK)
    for i,name in enumerate(FACES):
        b=button(grid,name.capitalize(),lambda n=name:show(n))
        b.grid(row=i//4,column=i%4,sticky='ew',padx=3,pady=3)
        buttons[name]=b
    show('happy')

def svg(strokes):
    shapes=['<svg xmlns="http://www.w3.org/2000/svg" width="320" height="320" viewBox="0 0 320 320">',
            '<rect width="320" height="320" fill="#142937"/>']
    for stroke in strokes:
        if not stroke:continue
        pts=' '.join(f'{int(x)},{int(y)}' for x,y in stroke+[stroke[-1]])
        shapes.append(f'<polyline points="{pts}" fill="none" stroke="{PINK}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>')
    return '\n'.join(shapes+['</svg>'])

def pad(parent,strokes):
    c=tk.Canvas(parent,width=320,height=320,bg=CARD,highlightthickness=0,cursor='pencil')
    c.pack(pady=8)
    timer=None
    def ink(a,b):
        c.create_line(*a,*b,fill=PINK,width=5,capstyle='round')
        if a==b:
            x,y=a
            c.create_oval(x-2,y-2,x+2,y+2,fill=PINK,outline='')
    def repaint(replay=False):
        nonlocal timer
        if timer is not None:c.after_cancel(timer)
        c.delete('all')
        for x in range(16,320,32):
            for y in range(16,320,32):c.create_rectangle(x,y,x+1,y+1,outline='#305061')
        segments=[(s[max(0,i-1)],p) for s in strokes for i,p in enumerate(s)]
        batch=max(1,len(segments)//60) if replay else len(segments)+1
        def run(i):
            nonlocal timer
            for a,b in segments[i:i+batch]:ink(a,b)
            timer=c.after(26,run,i+batch) if i+batch<len(segments) else None
        run(0)
    def trace(e,start=False):
        if timer is not None:repaint()
        p=(min(317,max(3,e.x)),min(317,max(3,e.y)))
        if start or not strokes:strokes.append([])
        s=strokes[-1]
        if not s or s[-1]!=p:
            ink(s[-1] if s else p,p)
            s.append(p)
    def export():
        if not strokes:return messagebox.showinfo('Sketch pad','Draw something first.')
        out=filedialog.asksaveasfilename(defaultextension='.svg',initialfile='my-sketch.svg',filetypes=[('SVG drawing','*.svg')])
        if out:
            try:Path(out).write_text(svg(strokes),encoding='utf8')
            except OSError:messagebox.showerror('Sketch pad','Choose a writable folder.')
    c.bind('<Button-1>',lambda e:trace(e,True))
    c.bind('<B1-Motion>',trace)
    row=tk.Frame(parent,bg=BG)
    row.pack(pady=6)
    for title,fn in [('Undo',lambda:(strokes and strokes.pop(),repaint())),('Clear',lambda:(strokes.clear(),repaint())),('Replay',lambda:repaint(True)),('Export SVG',export)]:
        button(row,title,fn,PINK if title=='Replay' else CARD).pack(side='left',padx=4)
    repaint()
