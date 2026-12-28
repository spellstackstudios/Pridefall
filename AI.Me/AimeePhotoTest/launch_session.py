"""Serialize Windows launches and hand off from existing AI.Me sessions."""
import ctypes as ct
from ctypes import wintypes as wt
import time

# Keep the old event name so that launches can close pre-upgrade builds too.
NAME = 'PridefallAImePhase1'
api = ct.WinDLL('kernel32', use_last_error=True)
api.CreateMutexW.argtypes = [ct.c_void_p, wt.BOOL, wt.LPCWSTR]
api.CreateMutexW.restype = wt.HANDLE
api.CreateEventW.argtypes = [ct.c_void_p, wt.BOOL, wt.BOOL, wt.LPCWSTR]
api.CreateEventW.restype = wt.HANDLE
api.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
api.WaitForSingleObject.restype = wt.DWORD
for fn in (api.SetEvent,api.CloseHandle,api.ReleaseMutex):
    fn.argtypes = [wt.HANDLE]
    fn.restype = wt.BOOL


class Session:
    def __init__(self,name=NAME,timeout=18):
        self.handle=self.sky=None
        gate=api.CreateMutexW(None,False,name+'.Launch')
        if not gate:
            raise ct.WinError(ct.get_last_error())
        try:
            result=api.WaitForSingleObject(gate,int(timeout*1000))
            if result==258:
                raise TimeoutError('Another AI.Me launch is still waiting for shutdown.')
            if result not in (0,128):
                raise ct.WinError(ct.get_last_error())
            try:
                self.claim(name,timeout)
            finally:
                api.ReleaseMutex(gate)
        finally:
            api.CloseHandle(gate)
        # The control panel sets this event to open Skydive in the running session.
        self.sky=api.CreateEventW(None,False,False,name+'.Skydive')

    def claim(self,name,timeout):
        deadline=time.monotonic()+timeout
        while True:
            ct.set_last_error(0)
            signal=api.CreateEventW(None,False,False,name)
            error=ct.get_last_error()
            if not signal:
                raise ct.WinError(error)
            if error!=183:  # ERROR_ALREADY_EXISTS
                self.handle=signal
                return
            # Never wait with our own handle open. Windows removes this event
            # only once every earlier process has released its handle.
            try:
                if not api.SetEvent(signal):
                    raise ct.WinError(ct.get_last_error())
            finally:
                api.CloseHandle(signal)
            if time.monotonic()>=deadline:
                raise TimeoutError('The previous AI.Me session has not exited. Close its open dialogs and try again. No second session was started.')
            time.sleep(.1)

    def requested(self):
        return bool(self.handle and api.WaitForSingleObject(self.handle,0)==0)

    def skydive(self):
        return bool(self.sky and api.WaitForSingleObject(self.sky,0)==0)

    def close(self):
        if self.sky:
            api.CloseHandle(self.sky)
            self.sky=None
        if self.handle:
            api.CloseHandle(self.handle)
            self.handle=None
