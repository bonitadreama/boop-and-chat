# SPDX-License-Identifier: GPL-3.0-only
"""Own just this wizard's Windows child processes, including the network helper."""
import ctypes as c
from ctypes import wintypes as w

class Limits(c.Structure):
    _fields_=[('process_time',c.c_int64),('job_time',c.c_int64),('flags',w.DWORD),
              ('minimum',c.c_size_t),('maximum',c.c_size_t),('active',w.DWORD),
              ('affinity',c.c_size_t),('priority',w.DWORD),('schedule',w.DWORD)]

class Extended(c.Structure):
    _fields_=[('basic',Limits),('io',c.c_uint64*6),('memory',c.c_size_t*4)]

def api(name,restype,*types):
    fn=getattr(c.WinDLL('kernel32',use_last_error=True),name)
    fn.restype=restype
    fn.argtypes=types
    return fn

create=api('CreateJobObjectW',w.HANDLE,c.c_void_p,w.LPCWSTR)
configure=api('SetInformationJobObject',w.BOOL,w.HANDLE,c.c_int,c.c_void_p,w.DWORD)
attach=api('AssignProcessToJobObject',w.BOOL,w.HANDLE,w.HANDLE)
close=api('CloseHandle',w.BOOL,w.HANDLE)

def own(proc):
    handle=create(None,None)
    if not handle:raise c.WinError(c.get_last_error())
    try:
        limits=Extended()
        limits.basic.flags=0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not configure(handle,9,c.byref(limits),c.sizeof(limits)) or not attach(handle,int(proc._handle)):
            raise c.WinError(c.get_last_error())
        return handle
    except BaseException:
        close(handle)
        raise
