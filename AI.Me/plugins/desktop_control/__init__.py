"""Explicit local window commands for Maistro. No shell or simulated typing."""
import ctypes as c
from ctypes import wintypes as w
import re

api = c.WinDLL("user32", use_last_error=True)
callback = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
api.EnumWindows.argtypes = (callback, w.LPARAM)
api.GetWindowTextW.argtypes = (w.HWND, w.LPWSTR, c.c_int)
api.GetForegroundWindow.restype = w.HWND
api.ShowWindowAsync.argtypes = (w.HWND, c.c_int)
for name in ("IsWindowVisible","IsIconic","SetForegroundWindow","IsZoomed"):
    getattr(api,name).argtypes = (w.HWND,)

def windows():
    items = []
    @callback
    def collect(hwnd, _):
        buf = c.create_unicode_buffer(512)
        if api.IsWindowVisible(hwnd) and api.GetWindowTextW(hwnd,buf,512):
            if buf.value not in ("Program Manager","Windows Input Experience"):
                items.append((hwnd,buf.value))
        return True
    api.EnumWindows(collect,0)
    return items

def normalize(value):
    return re.sub("[^a-z0-9]","",value.lower()).replace("maestro","maistro")

def parse(text):
    line = text.strip().lower().rstrip(".!?")
    if line in ("list windows","list open windows"):
        return ("list", "")
    match = re.fullmatch(r"(focus|maximize|minimize|restore) (.{1,75})",line)
    if not match:
        return None
    return match.groups()

def execute(command):
    action, name = command
    if action == "list":
        return "Visible windows: " + ", ".join(title for _,title in windows()[:12])
    key = normalize(name.removesuffix(" window"))
    if key in ("maistro","maistrovoice"):
        key = "maistroskydive"
    items = windows()
    hits = [(h,t) for h,t in items if normalize(t)==key]
    if key=="maistroskydive":
        current=[(h,t) for h,t in items if t.startswith("Maistro  /  Skydive  -  Voice 2")]
        if current:
            hits=current
    if not hits and len(key)>=3:
        hits = [(h,t) for h,t in items if key in normalize(t)]
    if len(hits)!=1:
        return "No unique window match. Say list windows and use a more specific title."
    h,title = hits[0]
    if action=="focus":
        if api.IsIconic(h):
            api.ShowWindowAsync(h,9)
        api.SetForegroundWindow(h)
    else:
        api.ShowWindowAsync(h,{"minimize":6,"maximize":3,"restore":9}[action])
    import time
    for _ in range(15):
        time.sleep(.05)
        if {"focus":api.GetForegroundWindow()==h,"maximize":bool(api.IsZoomed(h)),
            "minimize":bool(api.IsIconic(h)),
            "restore":not (api.IsIconic(h) or api.IsZoomed(h))}[action]:
            return f"{action.capitalize()} succeeded for {title}."
    return "Windows did not confirm the requested change."



