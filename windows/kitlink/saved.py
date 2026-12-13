# SPDX-License-Identifier: GPL-3.0-only
"""Private per-mode Windows DPAPI storage. Only explicit reconnect decrypts."""
import ctypes as c
from ctypes import wintypes as w
import json, os, tempfile
from .runtime import validate

class Blob(c.Structure):
    _fields_=[('length',w.DWORD),('data',c.c_void_p)]

def transform(raw,protect):
    lib=c.WinDLL('crypt32',use_last_error=True)
    fn=lib.CryptProtectData if protect else lib.CryptUnprotectData
    fn.argtypes=[c.POINTER(Blob),c.c_void_p,c.c_void_p,c.c_void_p,c.c_void_p,w.DWORD,c.POINTER(Blob)]
    fn.restype=w.BOOL
    free=c.WinDLL('kernel32').LocalFree
    free.argtypes=[c.c_void_p]
    free.restype=c.c_void_p
    buf=c.create_string_buffer(raw)
    source=Blob(len(raw),c.addressof(buf))
    result=Blob()
    try:
        if not fn(c.byref(source),None,None,None,None,1,c.byref(result)):
            raise OSError('Windows protection unavailable')
        return c.string_at(result.data,result.length)
    finally:
        c.memset(buf,0,len(raw))
        if result.data:
            c.memset(result.data,0,result.length)
            free(result.data)

class Saved:
    def __init__(self,home,hardware):
        self.mode='board' if hardware else 'practice'
        self.path=home/'Connections'/(self.mode+'.dpapi')

    def seal(self,tid,key):
        validate(tid,key)
        return transform(json.dumps([self.mode,tid,key]).encode(),True)

    def save(self,encrypted):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=self.path.parent,delete=False) as f:
            try:
                f.write(encrypted)
                f.close()
                os.replace(f.name,self.path)
            finally:
                f.close()
                if os.path.exists(f.name):os.unlink(f.name)

    def read(self):
        if self.path.stat().st_size>8192:raise ValueError
        mode,tid,key=json.loads(transform(self.path.read_bytes(),False))
        if mode!=self.mode:raise ValueError
        validate(tid,key)
        return tid,key

    def forget(self):
        self.path.unlink(missing_ok=True)
