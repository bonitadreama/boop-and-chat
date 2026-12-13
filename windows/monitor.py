# SPDX-License-Identifier: GPL-3.0-only
"""Session-only status view. No new board requests, recordings or commands."""
import json
import sqlite3
import time
import tkinter as tk
from contextlib import closing
from pathlib import Path
from studio import BG, CARD, MINT, INK, DIM, label


def recent(db, boot):
    if not boot:
        return []
    with closing(sqlite3.connect(Path(db).resolve().as_uri()+'?mode=ro', uri=True, timeout=.1)) as con:
        rows = con.execute("SELECT time,kind,data FROM events WHERE kind IN ('TAP','PICKUP','ACK') ORDER BY id DESC LIMIT 80")
        lines = []
        for stamp, kind, raw in rows:
            event = json.loads(raw)
            if event.get('source') != 'waveshare-wifi' or event.get('boot_id') != boot or event.get('simulated') is not False:
                continue
            if kind == 'TAP':
                x = event.get('x')
                if not event.get('physical_touch') or type(x) is not int or not 0 <= x < 368:
                    continue
                text = 'Tap  /  '+('Left','Center','Right')[x*3//368]
            elif kind == 'ACK':
                text = 'Completed  /  '+str(event.get('expression',''))[:22]
            else:
                text = 'Pickup  /  inferred from motion'
            lines.append(time.strftime('%H:%M:%S', time.localtime(stamp))+'     '+text)
            if len(lines) == 7:
                break
    return lines


class Monitor:
    def __init__(self, parent, endpoint):
        self.endpoint = endpoint
        w = self.win = tk.Toplevel(parent)
        w.title('Boop & Chat   /   My Waveshare')
        w.configure(bg=BG, padx=22, pady=20)
        label(w,'MY WAVESHARE',10,MINT,True).pack(anchor='w')
        self.link = label(w,'Checking…',18,INK,True)
        self.link.pack(anchor='w',pady=6)
        self.health = label(w,'',10,DIM,justify='left')
        self.health.pack(anchor='w')
        label(w,'Recent activity',13,INK,True).pack(anchor='w',pady=(16,4))
        self.log = label(w,'',11,INK,justify='left',width=40,height=8)
        self.log.configure(bg=CARD,padx=12,pady=8)
        self.log.pack(fill='x')
        label(w,'Current boot  /  Newest first  /  Local time',10,DIM).pack(anchor='w',pady=6)
        self.tick()

    def tick(self):
        ep = self.endpoint
        if ep.closed.is_set() or not ep.allowed.is_set():
            self.win.destroy()
            return
        info = ep.device.status()
        online = info.get('hardware_connected')
        self.link.configure(text='Board connected' if online else 'Board offline')
        body = info.get('body',{})
        def status(key):
            if body.get(key+'_streaming'):
                return 'streaming'
            return 'ready' if body.get(key+'_ready') else 'unavailable'
        self.health.configure(text=(
            'USB speaker '+status('usb_audio')+'    /    Mic '+status('usb_mic')+'\n'
            'Motion '+status('imu')+'    /    Echo canceller '+status('aec')
        ) if online else 'Check power and local Wi-Fi.')
        try:
            rows = recent(ep.db,info.get('boot_id')) if online else []
            self.log.configure(text='\n'.join(rows) or ('Waiting for activity' if online else 'Offline'))
        except (ValueError,sqlite3.Error):
            self.log.configure(text='Inbox unavailable')
        self.win.after(1200,self.tick)

