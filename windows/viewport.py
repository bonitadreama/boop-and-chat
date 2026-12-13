# SPDX-License-Identifier: GPL-3.0-only
"""Keep the installer and wizard usable on short displays."""
import tkinter as tk
from tkinter import ttk

def panel(window,bg,padx,pady):
    canvas=tk.Canvas(window,bg=bg,highlightthickness=0,bd=0)
    bar=ttk.Scrollbar(window,orient='vertical',command=canvas.yview)
    canvas.configure(yscrollcommand=bar.set)
    canvas.pack(side='left',fill='both',expand=True)
    body=tk.Frame(canvas,bg=bg,padx=padx,pady=pady)
    canvas.create_window(0,0,anchor='nw',window=body)
    def resize(event):
        height=min(event.height,max(250,window.winfo_screenheight()-125))
        canvas.configure(width=event.width,height=height,scrollregion=(0,0,event.width,event.height))
        if height<event.height:
            if not bar.winfo_manager():bar.pack(side='right',fill='y')
        else:
            bar.pack_forget()
            canvas.yview_moveto(0)
    def wheel(event):
        if bar.winfo_manager():canvas.yview_scroll(-1 if event.delta>0 else 1,'units')
    def reveal(event):
        widget=event.widget
        if not bar.winfo_manager() or not isinstance(widget,(tk.Button,tk.Entry,tk.Checkbutton)):return
        top=widget.winfo_rooty()-body.winfo_rooty()
        bottom=top+widget.winfo_height()
        if top<canvas.canvasy(0) or bottom>canvas.canvasy(canvas.winfo_height()):
            canvas.yview_moveto(max(0,top-50)/max(1,body.winfo_height()))
    body.bind('<Configure>',resize)
    window.bind('<MouseWheel>',wheel,add='+')
    window.bind('<FocusIn>',reveal,add='+')
    return body
