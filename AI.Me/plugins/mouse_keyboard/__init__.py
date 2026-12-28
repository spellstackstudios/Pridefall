"""Explicit, window-relative input. No clipboard, Enter, or command execution."""
import ctypes as c
from ctypes import wintypes as w
import re
import time
from plugins.desktop_control import api, windows

class Mouse(c.Structure):
    _fields_ = [("x",w.LONG),("y",w.LONG),("data",w.DWORD),("flags",w.DWORD),
                ("time",w.DWORD),("extra",c.c_size_t)]

class Key(c.Structure):
    _fields_ = [("vk",w.WORD),("scan",w.WORD),("flags",w.DWORD),
                ("time",w.DWORD),("extra",c.c_size_t)]

class Payload(c.Union):
    _fields_ = [("mouse",Mouse),("key",Key)]

class Input(c.Structure):
    _fields_ = [("kind",w.DWORD),("payload",Payload)]

api.GetClientRect.argtypes = (w.HWND,c.POINTER(w.RECT))
api.ClientToScreen.argtypes = (w.HWND,c.POINTER(w.POINT))
api.WindowFromPoint.argtypes = (w.POINT,)
api.WindowFromPoint.restype = w.HWND
api.GetAncestor.argtypes = (w.HWND,w.UINT)
api.GetAncestor.restype = w.HWND
api.SendInput.argtypes = (w.UINT,c.POINTER(Input),c.c_int)
api.GetAsyncKeyState.restype = w.SHORT

def parse(text):
    if re.match(r"^input\b", text.lstrip(), re.I):
        return text.lstrip()

def send(events):
    batch = (Input * len(events))(*events)
    if api.SendInput(len(batch),batch,c.sizeof(Input)) != len(batch):
        raise RuntimeError("Input incomplete. Check the target before retrying.")

def guard(h=None):
    if h is not None and api.GetForegroundWindow() != h:
        raise RuntimeError("Target is not in front.")
    if any(api.GetAsyncKeyState(k) & 0x8000 for k in (1,2,4,16,17,18,27,91,92)):
        raise RuntimeError("Release mouse buttons and modifier keys. Escape cancels.")

def execute(command):
    match = re.fullmatch(r"input (click|type|fill) (.+?) at (\d{1,5})[ ,]+(\d{1,5})(?: : (.+))?",command,re.I)
    if not match:
        return "Use Input click Window title at X Y or Input fill Window title at X Y : text"
    action,title,x,y,content = match.groups()
    if (action.lower()=="click") != (content is None):
        return "Only fill or type accepts text. Use space colon space before the text."
    if content and (len(content)>500 or not content.isprintable()):
        return "Use one printable line of up to 500 characters."
    hits = [h for h,t in windows() if t.casefold()==title.casefold()]
    if len(hits)!=1:
        return "Need one exact window title. Try List windows."
    h = hits[0]
    x,y = int(x),int(y)
    def point():
        rect = w.RECT()
        p = w.POINT(x,y)
        if not api.GetClientRect(h,c.byref(rect)) or x>=rect.right or y>=rect.bottom:
            raise RuntimeError("Point outside window client area.")
        if not api.ClientToScreen(h,c.byref(p)):
            raise RuntimeError("Cannot locate window.")
        return p
    point()
    if api.IsIconic(h):
        return "Restore the target first."
    api.SetForegroundWindow(h)
    time.sleep(.2)
    guard()
    p = point()
    if not api.SetCursorPos(p.x,p.y):
        return "Pointer movement failed."
    time.sleep(.08)
    guard()
    actual = w.POINT()
    if (not api.GetCursorPos(c.byref(actual)) or (actual.x,actual.y)!=(p.x,p.y)
            or api.GetAncestor(api.WindowFromPoint(actual),2)!=h):
        return "Pointer moved or point covered. No click sent."
    send([Input(0,Payload(mouse=Mouse(flags=f))) for f in (2,4)])
    if not content:
        return f"Click sent to {title} at {x}, {y}."
    time.sleep(.18)
    guard(h)
    if api.GetAncestor(api.WindowFromPoint(p),2)!=h:
        return "Target changed after click. Typing cancelled."
    for character in content:
        guard(h)
        raw = character.encode("utf-16-le")
        units = (w.WORD * (len(raw)//2)).from_buffer_copy(raw)
        send([Input(1,Payload(key=Key(scan=u,flags=f))) for u in units for f in (4,6)])
        time.sleep(.045)
    return f"Click and {len(content)} characters sent to {title}. No Enter sent."



