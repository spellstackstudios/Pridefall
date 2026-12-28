"""One picture of one window. Kept in memory, sent only to the local model.

Chrome, Electron and most modern apps draw on the graphics card. The older way of copying a window
returns a blank picture for them, so Windows is asked to draw the window instead.
"""
import ctypes as c
from ctypes import wintypes as w
import threading, time

from PIL import Image, ImageDraw, ImageGrab
import plugin_manager as pm
from plugins import guide as g

# Private library handles, so the argument types here never change the ones other modules use.
user = c.WinDLL('user32', use_last_error=True)
gdi = c.WinDLL('gdi32', use_last_error=True)
P = c.c_void_p
for f, args, res in (
        (user.GetWindowDC, [w.HWND], P), (user.ReleaseDC, [w.HWND, P], c.c_int), (user.PrintWindow, [w.HWND, P, w.UINT], w.BOOL),
        (user.GetWindowDisplayAffinity, [w.HWND, c.POINTER(w.DWORD)], w.BOOL), (user.IsHungAppWindow, [w.HWND], w.BOOL),
        (user.IsWindowVisible, [w.HWND], w.BOOL), (user.IsIconic, [w.HWND], w.BOOL), (user.GetWindow, [w.HWND, w.UINT], w.HWND),
        (user.GetWindowLongW, [w.HWND, c.c_int], w.LONG), (user.GetWindowRect, [w.HWND, c.POINTER(w.RECT)], w.BOOL),
        (user.GetWindowThreadProcessId, [w.HWND, c.POINTER(w.DWORD)], w.DWORD),
        (gdi.CreateCompatibleDC, [P], P), (gdi.CreateCompatibleBitmap, [P, c.c_int, c.c_int], P), (gdi.SelectObject, [P, P], P),
        (gdi.DeleteObject, [P], w.BOOL), (gdi.DeleteDC, [P], w.BOOL), (gdi.GetDIBits, [P, P, w.UINT, w.UINT, P, P, w.UINT], c.c_int)):
    f.argtypes, f.restype = args, res


class Header(c.Structure):
    _fields_ = [('size', w.DWORD), ('width', w.LONG), ('height', w.LONG), ('planes', w.WORD), ('bits', w.WORD), ('compression', w.DWORD),
                ('image', w.DWORD), ('x', w.LONG), ('y', w.LONG), ('used', w.DWORD), ('important', w.DWORD)]


class Refused(RuntimeError):
    """This window must not be looked at. The message is a sentence that can be spoken."""


def allowed(win):
    """Raise Refused for password managers and for windows that ask not to be captured. No other route may be tried."""
    from plugins import pilot
    if not pm.enabled('screen_vision'):
        raise Refused('Screen Vision is turned off, so I cannot look.')
    name = pilot.exe_of(win)
    if not name:
        raise Refused('I cannot tell which app that is, so I will not look at it.')
    if name in pilot.VAULTS:
        raise Refused('That is a password or security window, so I will not look at it.')
    blocked = w.DWORD()
    if user.GetWindowDisplayAffinity(win['handle'], c.byref(blocked)) and blocked.value:
        raise Refused('That window blocks screen capture.')


def blank(image):
    return all(lo == hi for lo, hi in image.getextrema())


def drawn(handle, wide, high):
    """Ask Windows to draw the window, including what the graphics card shows. None when it will not."""
    dc = user.GetWindowDC(handle)
    if not dc:
        return None
    memory = bitmap = old = None
    try:
        memory = gdi.CreateCompatibleDC(dc)
        bitmap = gdi.CreateCompatibleBitmap(dc, wide, high)
        if not memory or not bitmap:
            return None
        old = gdi.SelectObject(memory, bitmap)
        done = user.PrintWindow(handle, memory, 2)
        gdi.SelectObject(memory, old)
        old = None
        if not done:
            return None
        info = Header(40, wide, -high, 1, 32)
        data = c.create_string_buffer(wide * high * 4)
        if gdi.GetDIBits(memory, bitmap, 0, high, data, c.byref(info), 0) != high:
            return None
        return Image.frombuffer('RGB', (wide, high), data, 'raw', 'BGRX', 0, 1).copy()
    finally:
        if old:
            gdi.SelectObject(memory, old)
        if bitmap:
            gdi.DeleteObject(bitmap)
        if memory:
            gdi.DeleteDC(memory)
        user.ReleaseDC(handle, dc)


_busy, _gate = {}, threading.Lock()     # One unanswered request per window, so a stuck program never blinds the others.


def printed(win, wait=1.5):
    """drawn() with a deadline. A busy program can take forever to answer."""
    handle = win['handle']
    if user.IsHungAppWindow(handle):
        return None
    x, y, r, b = win['rect']
    result = []

    def work():
        try:
            result.append(drawn(handle, r - x, b - y))
        except (OSError, ValueError, MemoryError):
            pass
    with _gate:
        for h in [h for h, t in _busy.items() if not t.is_alive()]:
            del _busy[h]
        if handle in _busy or len(_busy) >= 4:
            return None
        _busy[handle] = thread = threading.Thread(target=work, daemon=True)
        thread.start()
    thread.join(wait)
    return result[0] if result else None


def above(win):
    """Windows in front of this one that overlap it, as (is_ours, rectangle)."""
    import os
    x, y, r, b = win['rect']
    h, found = win['handle'], []
    for _ in range(400):
        h = user.GetWindow(h, 3)
        if not h:
            break
        style = user.GetWindowLongW(h, -20)
        if not user.IsWindowVisible(h) or user.IsIconic(h) or style & 0x20 or g.cloaked(h):
            continue            # Hidden, or a click-through layer such as our own marker.
        box, pid = w.RECT(), w.DWORD()
        if not user.GetWindowRect(h, c.byref(box)):
            continue
        cut = max(x, box.left), max(y, box.top), min(r, box.right), min(b, box.bottom)
        if cut[2] - cut[0] > 12 and cut[3] - cut[1] > 12:       # Invisible window borders overlap by a few pixels.
            user.GetWindowThreadProcessId(h, c.byref(pid))
            found.append((pid.value == os.getpid(), cut))
    return found


def shown(win):
    """What the screen shows at this window. None when another program covers part of it."""
    cover = above(win)
    if not all(ours for ours, _ in cover):
        return None
    x, y, r, b = win['rect']
    with ImageGrab.grab(bbox=(x, y, r, b), all_screens=True) as frame:
        image = frame.convert('RGB')
    if not all(ours for ours, _ in above(win)):
        return None             # Something moved in front while the picture was taken.
    pen = ImageDraw.Draw(image)
    for _, (left, top, right, bottom) in cover:
        pen.rectangle((left - x, top - y, right - x, bottom - y), fill=(0, 0, 0))
    return image


def capture(win, region=True):
    """An RGB picture, or None when the window cannot be drawn. Raises Refused when it must not be."""
    allowed(win)
    x, y, r, b = win['rect']
    if user.IsIconic(win['handle']) or r - x < 8 or b - y < 8 or (r - x) * (b - y) > 24000000:
        return None
    image = printed(win)
    if image is not None and not blank(image):
        return image
    if not region:
        return None
    try:
        image = shown(win)
    except (OSError, ValueError):
        return None
    return None if image is None or blank(image) else image
