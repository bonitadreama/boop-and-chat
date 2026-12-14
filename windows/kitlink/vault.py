# SPDX-License-Identifier: GPL-3.0-only
"""Local-only Windows collection. The board initiates both reading and saving."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
from contextlib import closing
from .saved import transform
from .device_link import DeviceLink

HOME = Path(os.environ['LOCALAPPDATA']) / 'Boop and Chat' / 'Touch Notes'
COLORS = {'pink':'#ff9fc8','gold':'#ffda80','mint':'#62f3dd'}

def lines(wire):
    if not isinstance(wire,str) or len(wire)>783:
        raise ValueError('Page size')
    parts=wire.split('/')
    if len(parts)>16 or sum(map(len,parts))>768:
        raise ValueError('Too many points')
    result=[]
    for part in parts:
        if not re.fullmatch(r'(?:[0-9a-f]{4})+',part):
            raise ValueError('Ink')
        raw=bytes.fromhex(part)
        result.append(list(zip(raw[::2],raw[1::2])))
    return result

def token(value):
    if not isinstance(value,str) or not re.fullmatch('[0-9a-f]{32}',value):
        raise ValueError('ID')
    return value

def board_folder(cfg):
    return HOME / cfg['mac'].replace(':','')

class Vault:
    def __init__(self,folder):
        folder.mkdir(parents=True,exist_ok=True)
        self.db=folder/'notes.sqlite'
        with closing(sqlite3.connect(self.db)) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS notes(n INTEGER PRIMARY KEY AUTOINCREMENT, fingerprint TEXT UNIQUE, payload BLOB NOT NULL)')

    def save(self,item):
        lines(item['answer'])
        if item['mine']!='':
            lines(item['mine'])
        if item['color'] not in COLORS:
            raise ValueError('Color')
        dt.datetime.fromisoformat(item['time'])
        key=hashlib.sha256((token(item['drawing_id'])+token(item['reply_id'])).encode()).hexdigest()
        blob=transform(json.dumps(item).encode(),True)
        with closing(sqlite3.connect(self.db)) as db,db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT n,payload FROM notes WHERE fingerprint=?',(key,)).fetchone()
            if row:
                n,old=row
                known=json.loads(transform(old,False))
                if any(item[k]!=known[k] for k in ('mine','answer','color')):
                    raise ValueError('Receipt conflict')
            else:
                n=db.execute('INSERT INTO notes(fingerprint,payload) VALUES(?,?)',(key,blob)).lastrowid
        if self.read(n)['answer']!=item['answer']:
            raise IOError('Verification')
        return n

    def numbers(self):
        with closing(sqlite3.connect(self.db)) as db:
            return [r[0] for r in db.execute('SELECT n FROM notes ORDER BY n DESC')]

    def read(self,n):
        with closing(sqlite3.connect(self.db)) as db:
            blob=db.execute('SELECT payload FROM notes WHERE n=?',(n,)).fetchone()[0]
        return json.loads(transform(blob,False))

    def respond(self,q):
        rid=token(q['request_id'])
        if q['action']=='save' and q['mine']:
            item={k:q[k] for k in ('mine','answer','drawing_id','reply_id','color')}
            item['time']=dt.datetime.now().astimezone().isoformat(timespec='seconds')
            return dict(request_id=rid,action='saved',number=self.save(item))
        if q['action']!='view' or type(q['index'])!=int or q['index']<0:
            raise ValueError('Action')
        ids=self.numbers()
        if not ids:
            return dict(request_id=rid,action='empty')
        i=q['index']%len(ids)
        item=self.read(ids[i])
        return dict(request_id=rid,action='page',index=i,total=len(ids),number=ids[i],
                    date=item['time'][:10],mine=item['mine'],answer=item['answer'],color=item['color'])

class Link(DeviceLink):
    def __init__(self,cfg):
        self.cfg=cfg

    def config(self):
        return self.cfg

    def step(self,vault,allowed=lambda:True):
        if not allowed():return
        cfg=self.config()
        if not cfg:
            raise ConnectionError
        q=self.request(cfg,'/notes')
        if q.get('mac')!=cfg['mac'] or not q.get('boot_id'):
            raise ValueError('Identity')
        if q['action']=='idle' or not allowed():
            return
        response=vault.respond(q)
        if not allowed():return
        if self.request(cfg,'/notes',response).get('ok') is not True:
            raise ValueError('Expired')
        return response['action']
