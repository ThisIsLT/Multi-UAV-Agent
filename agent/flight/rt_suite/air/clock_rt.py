"""Windows high resolution relative timer local to this thread; no OS timer changes."""
import sys,time,threading
if sys.platform=='win32':
    import ctypes
    import ctypes.wintypes as W
    k=ctypes.WinDLL('kernel32',use_last_error=True)
    create=k.CreateWaitableTimerExW
    create.argtypes=[W.LPVOID,W.LPCWSTR,W.DWORD,W.DWORD];create.restype=W.HANDLE
    wait=k.WaitForSingleObject
    wait.argtypes=[W.HANDLE,W.DWORD];wait.restype=W.DWORD
    arm=k.SetWaitableTimer
    arm.argtypes=[W.HANDLE,ctypes.POINTER(ctypes.c_longlong),W.LONG,W.LPVOID,W.LPVOID,W.BOOL];arm.restype=W.BOOL
    close=k.CloseHandle;close.argtypes=[W.HANDLE]
class Timer:
    def __init__(self):
        self.h=create(None,None,2,0x100002) if sys.platform=='win32' else None
    def pause(self,stamp):
        s=stamp-time.perf_counter()
        if s<=0:return
        if not self.h:time.sleep(s);return
        delay=ctypes.c_longlong(-max(round(s*1.e7),1))
        if not arm(self.h,ctypes.byref(delay),0,None,None,False):raise ctypes.WinError(ctypes.get_last_error())
        if wait(self.h,30000)!=0:raise TimeoutError('wake timer')
    def close(self):
        if self.h:close(self.h);self.h=None
