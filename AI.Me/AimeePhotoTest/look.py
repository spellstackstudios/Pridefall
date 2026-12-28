"""One look for every window: colours, fonts, rounded corners, glass and motion.

Widgets are built with the names below (BG, CARD, MINT...). They are tokens: paint() swaps each one for
the colour of the chosen theme, so a theme, font or glass change reaches open windows at once.
Until load() runs, everything stays plain and still, which keeps the tests predictable.
"""
import colorsys, ctypes as ct, functools, math, time, tkinter as tk, weakref
from ctypes import wintypes as wt
from tkinter import font as tkfont, ttk
from PIL import Image, ImageDraw, ImageFont, ImageTk

BG, CARD, EDGE = '#0d1921', '#162732', '#28424a'
MINT, FG, SUB = '#74efd1', '#edf6f7', '#a4bcc7'
SEL, ON = '#205248', '#0c1820'                      # Selected rows, and text on an accent button.
WARN, WARNTEXT = '#4a3517', '#ffd890'
DANGER, ONDANGER = '#ae3145', '#fffdfd'
TOKENS = dict(BG=BG, CARD=CARD, EDGE=EDGE, MINT=MINT, FG=FG, SUB=SUB, SEL=SEL, ON=ON,
              WARN=WARN, WARNTEXT=WARNTEXT, DANGER=DANGER, ONDANGER=ONDANGER)
KEY = '#ff00ff'                                     # See-through colour of the companion and markers.


def _theme(bg, card, edge, accent, fg, sub, sel, on=None, light=False):
    more = dict(WARN='#ffe6b8', WARNTEXT='#5c3d00', DANGER='#b8324a') if light else {}
    return dict(TOKENS, BG=bg, CARD=card, EDGE=edge, MINT=accent, FG=fg, SUB=sub, SEL=sel, ON=on or bg, light=light, **more)


THEMES = {
    'Midnight mint': _theme(BG, CARD, EDGE, MINT, FG, SUB, SEL),
    'Lavender dusk': _theme('#17142a', '#241f3e', '#3b3462', '#c6adff', '#f3efff', '#b9b0d6', '#46387a'),
    'Rose cocoa': _theme('#20151a', '#33222a', '#543641', '#ffafc2', '#fff0f3', '#d6b3bd', '#6b3546'),
    'Ocean blue': _theme('#0b1628', '#142640', '#25406a', '#82c7ff', '#edf5ff', '#a5bbd8', '#214a7c'),
    'Forest moss': _theme('#111b15', '#1d2c22', '#31493a', '#aee3a4', '#f0f7ee', '#acc3ae', '#325a38'),
    'Warm ember': _theme('#1f1713', '#32251d', '#523c2e', '#ffc08a', '#fff4ea', '#d6bba5', '#6b4526'),
    'Vanilla latte': _theme('#f5ede3', '#fffaf3', '#e0d0bd', '#9a4f28', '#3a2c23', '#55422f', '#f0d9c2', '#fffaf3', True),
    'Cloud white': _theme('#ecf1f8', '#ffffff', '#d0dbea', '#3458c4', '#1c2738', '#3a475a', '#d6e2fb', '#ffffff', True),
}
# Comfortable faces that come with Windows. Only the installed ones are offered.
FONTS = ['Segoe UI Variable Text', 'Segoe UI', 'Candara', 'Corbel', 'Century Gothic', 'Trebuchet MS', 'Roboto',
         'Dubai', 'Bahnschrift', 'Sitka Text', 'Georgia', 'Segoe Print', 'Comic Sans MS', 'Ink Free', 'Cascadia Code']
SIZES = {'Small': .9, 'Normal': 1.0, 'Large': 1.15, 'Extra large': 1.3}
GLASS = ('Frosted', 'Clear', 'Off')
DEFAULTS = dict(theme='Midnight mint', font='Segoe UI Variable Text', size='Normal', glass='Frosted', clarity=35, corners=14, motion=1)
now = dict(DEFAULTS, font='Segoe UI', glass='Off', motion=0)        # Plain until load().
windows = weakref.WeakSet()
listeners = []                                      # Called after any change, for things drawn elsewhere.


# ---------------------------------------------------------------- settings

def _clean(name, value):
    if name == 'theme':
        return value if value in THEMES else DEFAULTS[name]
    if name == 'size':
        return value if value in SIZES else DEFAULTS[name]
    if name == 'glass':
        return value if value in GLASS else DEFAULTS[name]
    if name in ('clarity', 'corners', 'motion'):
        try:
            return max(0, min({'clarity': 100, 'corners': 24, 'motion': 1}[name], int(float(value))))
        except (TypeError, ValueError):
            return DEFAULTS[name]
    return str(value)


def load():
    from plugins import memory
    calm = wt.BOOL(True)
    ct.windll.user32.SystemParametersInfoW(0x1042, 0, ct.byref(calm), 0)    # Windows "Animation effects".
    start = dict(DEFAULTS, motion=int(bool(calm.value)))
    for name, usual in start.items():
        now[name] = _clean(name, memory.setting('look_' + name, usual))


def change(save=True, **values):
    """Apply new settings to every open window, and remember them."""
    values = {k: _clean(k, v) for k, v in values.items()}
    moved = {k for k, v in values.items() if now[k] != v}
    now.update(values)
    if save:
        from plugins import memory
        memory.configure(**{'look_' + k: v for k, v in values.items()})
    if moved and moved <= {'clarity'} and not (light() and frosted()):
        for w in list(windows):
            frame(w)
    elif moved - {'motion'}:
        refresh()


def color(token):
    """The current theme's colour for a token. Other colours pass through."""
    name = _names.get(str(token).lower())
    if not name:
        return token
    value = THEMES[now['theme']][name]
    if light() and frosted():
        # The blur behind adds light to everything, so ink starts darker and fills leave room.
        less = {'FG': .75, 'SUB': .75, 'WARNTEXT': .75, 'MINT': .35, 'SEL': 0, 'EDGE': 0}.get(name)
        if less is not None:
            return mix(value, '#000000', less * _frost() or _dim())
    return value


_names = {v: k for k, v in TOKENS.items()}


def light():
    return THEMES[now['theme']]['light']


def frosted():
    return now['glass'] == 'Frosted'


def _frost():
    """0 is nearly solid, 1 is full frost. The first 30% of the see-through setting."""
    return min(1, now['clarity'] / 30)


def _dim():
    # Windows adds painted colours to the blurred backdrop. Light colours need room, or they all turn white.
    return .04 + .17 * _frost()


def rgb(value):
    return tuple(int(value[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    return '#%02x%02x%02x' % tuple(round(x + (y - x) * t) for x, y in zip(rgb(a), rgb(b)))


def named(root, value):
    """Any Tk colour name as #rrggbb."""
    value = str(value)
    return value.lower() if value.startswith('#') and len(value) == 7 else '#%02x%02x%02x' % tuple(v // 257 for v in root.winfo_rgb(value))


# ---------------------------------------------------------------- fonts

def _root():
    return tk._default_root


def scale():
    return SIZES[now['size']]


def scaled(n):
    return round(n * scale())


def font(size=10, bold=False, mono=False, fixed=False, family=None):
    """A shared font that follows the settings. mono keeps code aligned, fixed keeps small companion buttons in place."""
    root = _root()
    fonts = root.__dict__.setdefault('_look_fonts', {})
    key = (size, bool(bold), mono, fixed, family)
    if key not in fonts:
        fonts[key] = tkfont.Font(root=root, **_face(key))
    return fonts[key]


def _face(key):
    size, bold, mono, fixed, family = key
    return dict(family=family or ('Cascadia Mono' if mono else 'Segoe UI' if fixed else now['font']),
                size=size if fixed or family else max(8, round(size * scale())), weight='bold' if bold else 'normal')


def installed():
    have = set(tkfont.families(_root()))
    return [f for f in FONTS if f in have]


@functools.lru_cache(8)
def font_file(family, bold=True):
    """The file behind a font, for text drawn as an image. Falls back to Segoe UI."""
    import winreg
    files = {}
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts') as key:
            for i in range(winreg.QueryInfoKey(key)[1]):
                name, value, _ = winreg.EnumValue(key, i)
                files[name.split(' (')[0].casefold()] = value
    except OSError:
        pass
    for name in ([family + ' Bold'] if bold else []) + [family, family + ' Regular']:
        file = files.get(name.casefold())
        try:
            if file and ImageFont.truetype(file, 12):
                return file
        except OSError:
            pass                                    # Listed by Windows but missing or unreadable.
    return 'segoeuib.ttf' if bold else 'segoeui.ttf'


# ---------------------------------------------------------------- drawing

@functools.lru_cache(64)
def _corner(r):
    im = Image.new('L', (r * 4, r * 4))
    ImageDraw.Draw(im).ellipse((0, 0, r * 8 - 1, r * 8 - 1), fill=255)
    return im.resize((r, r), Image.Resampling.LANCZOS)


def mask(w, h, r):
    im = Image.new('L', (w, h), 255)
    r = int(max(0, min(r, w // 2, h // 2)))
    if r:
        c = _corner(r)
        for at, turn in [((0, 0), None), ((w - r, 0), Image.Transpose.FLIP_LEFT_RIGHT),
                         ((0, h - r), Image.Transpose.FLIP_TOP_BOTTOM), ((w - r, h - r), Image.Transpose.ROTATE_180)]:
            im.paste(c.transpose(turn) if turn is not None else c, at)
    return im


def slab(w, h, r, fill, back, edge=None):
    """A rounded rectangle on a plain background. On the see-through colour the rim stays hard, to avoid pink fringes."""
    w, h = max(1, int(w)), max(1, int(h))
    hard = back == KEY
    cut = (lambda m: m.point(lambda v: 255 if v > 127 else 0)) if hard else (lambda m: m)
    im = Image.new('RGB', (w, h), back)
    im.paste(edge or fill, (0, 0, w, h), cut(mask(w, h, r)))
    if edge and w > 4 and h > 4:
        im.paste(fill, (1, 1, w - 1, h - 1), cut(mask(w - 2, h - 2, r - 1)))
    return im


def radius(h=999):
    return min(now['corners'], h // 2)


# ---------------------------------------------------------------- motion

def tween(widget, ms, step, done=None, slot='move'):
    """Call step(0..1) with an ease-out. A newer tween in the same slot replaces an older one. Always ends at 1."""
    jobs = widget.__dict__.setdefault('_look_jobs', {})
    ticket = jobs[slot] = object()
    root, start = widget._root(), time.perf_counter()

    def tick():
        try:
            if jobs.get(slot) is not ticket or not widget.winfo_exists():
                return
            t = min(1, (time.perf_counter() - start) * 1000 / ms) if now['motion'] and ms else 1
            step(1 - (1 - t) ** 3)
            if t < 1:
                root.after(15, tick)
            else:
                jobs.pop(slot, None)
                if done:
                    done()
        except tk.TclError:
            pass                                    # The window closed in the middle.
    tick()


def opacity():
    if now['glass'] == 'Clear':
        return 1 - now['clarity'] / 100 * .5
    return 1 - max(0, now['clarity'] - 30) / 70 * .14 if frosted() else 1.0


def reveal(w):
    """Show a window, with a short fade and rise when motion is on."""
    hidden = not w.winfo_ismapped()
    if not (hidden and now['motion']):
        w.deiconify()
        w.lift()
        return
    w.update_idletasks()
    w.attributes('-alpha', 0)
    w.deiconify()
    w.lift()
    home = w.geometry().split('+')[1:] if w.state() == 'normal' else None
    try:
        x, y = map(int, home or ())
    except ValueError:
        x = None                                    # Maximized, or on a screen to the left.

    def step(t):
        w.attributes('-alpha', opacity() * t)
        if x is not None:
            w.geometry(f'+{x}+{y + round(14 * (1 - t))}')
    tween(w, 190, step, slot='reveal')


def resize(w, wide, high, x, y, ms=170):
    """Move and size a window smoothly."""
    w.update_idletasks()
    a = (w.winfo_width(), w.winfo_height(), w.winfo_x(), w.winfo_y())
    b = (wide, high, x, y)
    tween(w, ms, lambda t: w.geometry('%dx%d+%d+%d' % tuple(round(p + (q - p) * t) for p, q in zip(a, b))), slot='size')


def pulse(label, active=lambda: True):
    """Breathe a small status dot while it is visible."""
    begin = time.perf_counter()

    def tick():
        try:
            if not label.winfo_exists():
                return
            if label.winfo_ismapped():
                t = (.5 + .5 * math.cos((time.perf_counter() - begin) * 3.6)) if now['motion'] and active() else 1
                shade = mix(color(CARD), color(MINT), .35 + .65 * t)
                if str(label['fg']) != shade:
                    label.config(fg=shade)
            label._root().after(60 if now['motion'] else 400, tick)
        except tk.TclError:
            pass
    label._look_skip = ('foreground',)
    tick()


# ---------------------------------------------------------------- windows

class _Accent(ct.Structure):
    _fields_ = [('state', ct.c_int), ('flags', ct.c_int), ('color', ct.c_uint), ('animation', ct.c_int)]


class _Attribute(ct.Structure):
    _fields_ = [('kind', ct.c_int), ('data', ct.c_void_p), ('size', ct.c_size_t)]


def _ref(value, alpha=0):
    r, g, b = rgb(value)
    return alpha << 24 | b << 16 | g << 8 | r


def tint():
    """The frost colour. Measured on Windows 11: its alpha hardly matters, but a grey tint is
    nearly solid and a coloured one lets five times more through."""
    if light():
        h = colorsys.rgb_to_hsv(*(v / 255 for v in rgb(color(MINT))))[0]
        base = '#%02x%02x%02x' % tuple(round(255 * v) for v in colorsys.hsv_to_rgb(h, .4, .08))
    else:
        base = color(BG)
    return mix('#' + '%02x' % max(rgb(base)) * 3, base, _frost())


def frame(w):
    """Title bar colour, rounded frame and glass for one window."""
    try:
        if not w.winfo_exists():
            return
        user, dwm = ct.windll.user32, ct.windll.dwmapi
        handle = wt.HWND(user.GetAncestor(wt.HWND(w.winfo_id()), 2))
        for name, value in [(20, 0 if light() else 1), (33, 2), (34, _ref(color(EDGE))), (35, _ref(color(BG))), (36, _ref(color(FG)))]:
            v = ct.c_uint(value)
            dwm.DwmSetWindowAttribute(handle, name, ct.byref(v), 4)
        if frosted() or getattr(w, '_look_frost', False):
            a = _Accent(4 if frosted() else 0, 2, _ref(tint(), 200), 0)
            data = _Attribute(19, ct.cast(ct.pointer(a), ct.c_void_p), ct.sizeof(a))
            user.SetWindowCompositionAttribute(handle, ct.byref(data))
            w._look_frost = frosted()
        if 'reveal' not in w.__dict__.get('_look_jobs', {}):
            if float(w.attributes('-alpha')) != opacity():
                w.attributes('-alpha', opacity())
    except (tk.TclError, AttributeError, OSError):
        pass                                        # Older Windows: a plain window still works.


OPTIONS = ('background', 'foreground', 'activebackground', 'activeforeground', 'insertbackground', 'selectbackground',
           'selectforeground', 'selectcolor', 'highlightbackground', 'highlightcolor', 'troughcolor', 'disabledforeground',
           'disabledbackground', 'readonlybackground')


def _shade(token, option):
    if token == BG and 'background' in option and frosted():
        return mix(color(BG), '#000000', _dim()) if light() else '#000000'      # Black is empty glass.
    return color(token)


def paint(widget):
    """Swap tokens for theme colours on a widget and everything inside it."""
    if hasattr(widget, 'restyle'):
        widget.restyle()
    elif isinstance(widget, ttk.Combobox):
        _dropdown(widget)
    elif not isinstance(widget, ttk.Widget):
        seen = widget.__dict__.setdefault('_look_tokens', {})
        skip = getattr(widget, '_look_skip', ())
        for option in set(widget.keys()) & set(OPTIONS) - set(skip):
            _swap(seen, option, str(widget.cget(option)), lambda v, o=option: widget.configure(**{o: v}))
        if isinstance(widget, tk.Text):
            for tag in widget.tag_names():
                for option in ('background', 'foreground'):
                    _swap(seen, (tag, option), str(widget.tag_cget(tag, option)), lambda v, t=tag, o=option: widget.tag_configure(t, **{o: v}))
    for child in widget.winfo_children():
        if not isinstance(child, tk.Toplevel):
            paint(child)


def _swap(seen, key, current, put):
    token, painted = seen.get(key, (None, None))
    if current.lower() != str(painted).lower():
        token = current.lower() if current.lower() in _names else None
    if token:
        value = _shade(token, key if isinstance(key, str) else key[1])
        if value != current:
            put(value)
        seen[key] = (token, value)


def _room(w):
    """Grow a window whose contents no longer fit, for example after choosing a taller font."""
    if getattr(w, '_look_fixed', False) or w.state() == 'zoomed':
        return
    w.update_idletasks()
    size = w.geometry().split('+')[0].split('-')[0].split('x')
    wide, high = map(int, size)
    if wide < 50:
        return
    most = w.winfo_screenheight() - 90
    need = max(wide, min(w.winfo_reqwidth(), w.winfo_screenwidth() - 40)), max(high, min(w.winfo_reqheight(), most))
    if need != (wide, high):
        x, y = w.winfo_x(), w.winfo_y()
        over = x + need[0] + 12 - w.winfo_screenwidth()
        w.geometry('%dx%d' % need + (f'+{max(0, x - over)}+{y}' if over > 0 and w.winfo_ismapped() else ''))


def dress(w):
    """Give a finished window the current look, and keep it up to date."""
    _styles(w._root())
    paint(w)
    if w not in windows:
        windows.add(w)
        w.bind('<Map>', lambda e: e.widget is w and frame(w), add='+')
    _room(w)
    w.update_idletasks()
    frame(w)


def refresh():
    root = _root()
    if root is None:
        return
    for key, f in root.__dict__.get('_look_fonts', {}).items():
        f.configure(**_face(key))
    _styles(root)
    for w in list(windows):
        try:
            if w.winfo_exists():
                paint(w)
                _room(w)
                frame(w)
        except tk.TclError:
            pass
    for fn in list(listeners):
        fn()


# ---------------------------------------------------------------- widgets

def _behind(widget):
    return named(widget, widget.master['bg'])


class Button(tk.Canvas):
    """A rounded button with the parts of tk.Button this app uses."""
    OWN = ('text', 'command', 'bg', 'fg', 'font', 'padx', 'pady', 'state', 'textvariable')

    def __init__(self, parent, **kw):
        self.o = dict(text='', command=None, bg=CARD, fg=FG, font=None, padx=12, pady=7, state='normal', textvariable=None)
        self.level = self.press = 0
        self.trace = None
        super().__init__(parent, highlightthickness=0, bd=0, takefocus=1, width=1, height=1)
        self.pic = self.create_image(0, 0, anchor='nw')
        self.txt = self.create_text(0, 0)
        self.configure(**kw)
        self.bind('<Configure>', lambda e: self.draw())
        self.bind('<Enter>', lambda e: self.glow(1))
        self.bind('<Leave>', lambda e: self.glow(0))
        self.bind('<ButtonPress-1>', self._down)
        self.bind('<ButtonRelease-1>', self._up)
        self.bind('<FocusIn>', lambda e: self.draw())
        self.bind('<FocusOut>', lambda e: self.draw())
        for key in ('<space>', '<Return>'):
            self.bind(key, lambda e: (self.invoke(), 'break')[1])
        self.bind('<Destroy>', self._gone)

    def _gone(self, event):
        if self.trace:
            self.trace[0].trace_remove('write', self.trace[1])
            self.trace = None

    def configure(self, cnf=None, **kw):
        kw = {**(cnf or {}), **kw}
        for old, new in (('background', 'bg'), ('foreground', 'fg')):
            if old in kw:
                kw[new] = kw.pop(old)
        for name in ('relief', 'bd', 'activebackground', 'activeforeground', 'highlightthickness', 'overrelief'):
            kw.pop(name, None)
        mine = {k: kw.pop(k) for k in list(kw) if k in self.OWN}
        if kw:
            super().configure(**kw)
        if any(self.o[k] is not v and self.o[k] != v for k, v in mine.items()):
            self.o.update(mine)
            if mine.get('textvariable') is not None:
                var = mine['textvariable']
                self.trace = (var, var.trace_add('write', lambda *_: self.fit()))
            self.fit()
    config = configure

    def cget(self, key):
        return self.o[key] if key in self.OWN else super().cget(key)

    def __getitem__(self, key):
        return self.cget(key)

    def label(self):
        var = self.o['textvariable']
        return var.get() if var is not None else self.o['text']

    def fit(self):
        f = self.o['font'] = self.o['font'] or font(10, True)
        super().configure(width=f.measure(self.label()) + 2 * self.o['padx'], height=f.metrics('linespace') + 2 * self.o['pady'],
                          cursor='arrow' if self.o['state'] == 'disabled' else 'hand2')
        self.draw()

    def restyle(self):
        self.fit()

    def colors(self):
        return color(self.o['bg']), color(self.o['fg'])

    def draw(self):
        if not self.winfo_exists():
            return
        back = _behind(self)
        super().configure(bg=back)
        w = self.winfo_width() if self.winfo_width() > 1 else int(super().cget('width'))
        h = self.winfo_height() if self.winfo_height() > 1 else int(super().cget('height'))
        fill, ink = self.colors()
        fill = mix(fill, '#ffffff' if not light() else color(MINT), .16 * self.level)
        if self.press:
            fill = mix(fill, '#000000', .14)
        if self.o['state'] == 'disabled':
            fill = mix(fill, color(CARD), .85)
            ink = mix(fill, color(FG), .45)
        # Keyboard focus gets a ring. Everything else a rim just lighter than the button.
        edge = color(MINT) if self.focus_get_safe() else mix(fill, color(FG), .10)
        self.photo = ImageTk.PhotoImage(slab(w, h, radius(h), fill, back, edge), master=self)
        self.itemconfigure(self.pic, image=self.photo)
        self.itemconfigure(self.txt, text=self.label(), font=self.o['font'], fill=ink)
        self.coords(self.txt, w // 2, h // 2)

    def focus_get_safe(self):
        try:
            return self.focus_get() is self
        except (KeyError, tk.TclError):
            return False                            # Focus is in a native popup.

    def glow(self, to):
        if self.o['state'] == 'disabled':
            to = 0
        if not to:
            self.press = 0
        start = self.level

        def step(t):
            self.level = start + (to - start) * t
            self.draw()
        tween(self, 130, step, slot='glow')

    def _down(self, event):
        if self.o['state'] != 'disabled':
            self.press = 1
            self.draw()

    def _up(self, event):
        pressed, self.press = self.press, 0
        self.draw()
        if pressed and 0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height():
            self.invoke()

    def invoke(self):
        if self.o['state'] != 'disabled' and self.o['command']:
            return self.o['command']()


class Choice(Button):
    """One pill in a row of options that share a variable."""
    def __init__(self, parent, variable, value, swatch=None, **kw):
        self.variable, self.value, self.swatch = variable, value, swatch
        super().__init__(parent, **kw)
        self.follow = variable.trace_add('write', lambda *_: self.draw())

    def _gone(self, event):
        super()._gone(event)
        if self.follow:
            self.variable.trace_remove('write', self.follow)
            self.follow = None

    def colors(self):
        chosen = self.variable.get() == self.value
        if self.swatch:
            return self.swatch['CARD'], self.swatch['MINT' if chosen else 'FG']
        return (color(SEL), color(MINT) if not light() else color(FG)) if chosen else super().colors()

    def draw(self):
        super().draw()
        if self.winfo_exists():
            self.delete('chosen')
            if self.variable.get() == self.value:
                h, y = self.winfo_height(), self.winfo_height() - 5
                shade = self.swatch['MINT'] if self.swatch else color(MINT)
                w = self.winfo_width()
                self.create_line(w / 2 - 9, y, w / 2 + 9, y, fill=shade, width=2, capstyle='round', tags='chosen')

    def invoke(self):
        self.variable.set(self.value)
        return super().invoke()


class Switch(tk.Canvas):
    """A sliding on/off switch with a label."""
    def __init__(self, parent, text='', variable=None, command=None, fg=FG, font=None, size=10):
        self.text, self.variable, self.command, self.fg = text, variable, command, fg
        self.font = font or globals()['font'](size)
        super().__init__(parent, highlightthickness=0, bd=0, takefocus=1, cursor='hand2')
        self.at = 1.0 if variable.get() else 0.0
        self.follow = variable.trace_add('write', lambda *_: self.slide())
        self.bind('<ButtonRelease-1>', lambda e: self.invoke())
        self.bind('<space>', lambda e: self.invoke())
        for event in ('<FocusIn>', '<FocusOut>'):
            self.bind(event, lambda e: self.draw())
        self.bind('<Destroy>', self._gone)
        self.restyle()

    def _gone(self, event):
        if self.follow:
            self.variable.trace_remove('write', self.follow)
            self.follow = None

    def restyle(self):
        self.h = max(18, self.font.metrics('linespace'))
        self.configure(width=36 + 8 + self.font.measure(self.text) + 4, height=self.h + 6)
        self.draw()

    def slide(self):
        start, to = self.at, 1.0 if self.variable.get() else 0.0

        def step(t):
            self.at = start + (to - start) * t
            self.draw()
        tween(self, 140, step, slot='slide')

    def draw(self):
        if not self.winfo_exists():
            return
        back = _behind(self)
        super().configure(bg=back)
        self.delete('all')
        off = mix(color(EDGE), color(FG), .18)
        rail = mix(off, color(MINT), self.at)
        im = slab(34, 18, 9, rail, back)
        x = 2 + round(16 * self.at)
        knob = mix(color(FG) if not light() else '#ffffff', color(ON), self.at)
        im.paste(knob, (x, 2, x + 14, 16), mask(14, 14, 7))
        self.photo = ImageTk.PhotoImage(im, master=self)
        y = (self.h + 6) // 2
        self.create_image(1, y, image=self.photo, anchor='w')
        focused = Button.focus_get_safe(self)
        self.create_text(43, y, text=self.text, anchor='w', font=self.font, fill=color(MINT if focused else self.fg))

    def invoke(self):
        self.variable.set(not self.variable.get())
        if self.command:
            self.command()


class Progress(tk.Canvas):
    """A thin rounded bar. set() takes 0 to 1."""
    def __init__(self, parent):
        self.value = 0.
        super().__init__(parent, highlightthickness=0, bd=0, width=200, height=10)
        self.bind('<Configure>', lambda e: self.draw())

    def restyle(self):
        self.draw()

    def set(self, value):
        value = max(0., min(1., value))
        if round(value * 1000) != round(self.value * 1000):
            self.value = value
            self.draw()

    def draw(self):
        w = self.winfo_width()
        if w < 20:
            return
        back = _behind(self)
        super().configure(bg=back)
        im = Image.new('RGB', (w, 10), back)
        im.paste(slab(w, 8, 4, color(EDGE), back), (0, 1))
        im.paste(slab(max(8, round(w * self.value)), 8, 4, color(MINT), back), (0, 1))
        self.photo = ImageTk.PhotoImage(im, master=self)
        self.delete('all')
        self.create_image(0, 0, image=self.photo, anchor='nw')


class Slider(tk.Canvas):
    """A rounded slider that shows its value. command(value) runs while dragging, done(value) at the end."""
    def __init__(self, parent, from_=0, to=100, command=None, done=None, show=str):
        self.low, self.high, self.command, self.done, self.show = from_, to, command, done, show
        self.value = from_
        super().__init__(parent, highlightthickness=0, bd=0, takefocus=1, cursor='hand2', width=200, height=30)
        self.bind('<Configure>', lambda e: self.draw())
        self.bind('<ButtonPress-1>', self.drag)
        self.bind('<B1-Motion>', self.drag)
        self.bind('<ButtonRelease-1>', lambda e: self.done and self.done(self.value))
        for key, way in (('<Left>', -1), ('<Right>', 1)):
            self.bind(key, lambda e, d=way: self.nudge(d))
        for event in ('<FocusIn>', '<FocusOut>'):
            self.bind(event, lambda e: self.draw())

    def restyle(self):
        self.draw()

    def get(self):
        return self.value

    def set(self, value):
        self.value = max(self.low, min(self.high, int(round(float(value)))))
        self.draw()

    def nudge(self, way):
        self.set(self.value + way * max(1, (self.high - self.low) // 20))
        for fn in (self.command, self.done):
            if fn:
                fn(self.value)

    def drag(self, event):
        self.focus_set()
        before = self.value
        self.set(self.low + (event.x - 12) / max(1, self.winfo_width() - 24 - 62) * (self.high - self.low))
        if self.command and self.value != before:
            self.command(self.value)

    def draw(self):
        w = self.winfo_width()
        if w < 100:
            return
        back = _behind(self)
        super().configure(bg=back)
        self.delete('all')
        track = w - 24 - 62
        x = 12 + round(track * (self.value - self.low) / (self.high - self.low))
        im = Image.new('RGB', (w - 62, 30), back)
        im.paste(slab(track + 12, 6, 3, color(EDGE), back), (6, 12))
        im.paste(slab(max(6, x - 2), 6, 3, color(MINT), back), (6, 12))
        size = 20 if Button.focus_get_safe(self) else 18
        im.paste(color(MINT), (x - size // 2, 15 - size // 2, x - size // 2 + size, 15 - size // 2 + size), mask(size, size, size // 2))
        im.paste(color(CARD), (x - 4, 11, x + 4, 19), mask(8, 8, 4))
        self.photo = ImageTk.PhotoImage(im, master=self)
        self.create_image(0, 15, image=self.photo, anchor='w')
        self.create_text(w - 6, 15, text=self.show(self.value), anchor='e', font=font(10, True), fill=color(FG))


class Box(tk.Canvas):
    """The rounded card behind a text field, list or message."""
    def __init__(self, parent):
        super().__init__(parent, highlightthickness=0, bd=0, width=1, height=1)
        self.inner, self.focus, self.photo, self.last = None, 0.0, None, None
        self.pic = self.create_image(0, 0, anchor='nw')
        self.bind('<Configure>', lambda e: self.draw())
        self.bind('<Button-1>', lambda e: self.inner.focus_set())

    def restyle(self):
        self.last = None
        self.draw()

    def lit(self, to):
        start = self.focus

        def step(t):
            self.focus = start + (to - start) * t
            self.draw()
        tween(self, 150, step, slot='focus')

    def draw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 4 or h < 4 or not self.inner:
            return
        fill = named(self, self.inner['bg'])
        if fill in _names and not self.inner.__dict__.get('_look_tokens'):
            fill = color(fill)
        look = (w, h, now['corners'], fill, _behind(self), mix(color(EDGE), color(MINT), self.focus * .8))
        if look != self.last:
            self.last = look
            super().configure(bg=look[4])
            self.photo = ImageTk.PhotoImage(slab(*look), master=self)
            self.itemconfigure(self.pic, image=self.photo)


def _soft(kind, lights=False):
    """kind, placed inside a rounded Box. pack, grid and place act on the box, like tkinter's ScrolledText."""
    class Soft(kind):
        def __init__(self, parent, scroll=False, padx=10, pady=6, **kw):
            box = self.box = Box(parent)
            for name in ('relief', 'bd', 'highlightthickness'):
                kw.pop(name, None)
            if kind in (tk.Text, tk.Listbox):
                kw.setdefault('width', 24)          # They stretch to fill. Tk's 80 columns would force wide windows.
            super().__init__(box, bd=0, relief='flat', highlightthickness=0, **kw)
            box.inner = self
            if scroll:
                bar = ttk.Scrollbar(box, orient='vertical', command=self.yview)
                self.configure(yscrollcommand=bar.set)
                bar.pack(side='right', fill='y', padx=(0, 5), pady=8)
            super().pack(fill='both', expand=True, padx=padx, pady=pady)
            taken = vars(kind).keys()
            for name in (vars(tk.Pack).keys() | vars(tk.Grid).keys() | vars(tk.Place).keys()) - taken:
                if name[0] != '_' and name not in ('config', 'configure'):
                    setattr(self, name, getattr(box, name))
            if lights:
                self.bind('<FocusIn>', lambda e: box.lit(1), add='+')
                self.bind('<FocusOut>', lambda e: box.lit(0), add='+')

        def configure(self, cnf=None, **kw):
            out = super().configure(cnf, **kw)
            if {'bg', 'background'} & set({**(cnf or {}), **kw}) and getattr(self, 'box', None):
                self.box.draw()
            return out
        config = configure
    Soft.__name__ = Soft.__qualname__ = kind.__name__
    return Soft


Entry = _soft(tk.Entry, True)
Text = _soft(tk.Text, True)
Listbox = _soft(tk.Listbox)


class Message(_soft(tk.Message)):
    """Text that wraps to the width it is given."""
    def __init__(self, parent, **kw):
        super().__init__(parent, **kw)
        self.box.bind('<Configure>', self._wrap, add='+')

    def _wrap(self, event):
        width = max(60, event.width - 34)
        if int(str(self.cget('width'))) != width:
            self.configure(width=width)


def outline(canvas, x0, y0, x1, y1, r, **kw):
    """A rounded outline drawn with Tk lines, for see-through layers."""
    r = max(0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    points = []
    for cx, cy, a in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(7):
            t = math.radians(a + i * 15)
            points += [cx + r * math.cos(t), cy + r * math.sin(t)]
    return canvas.create_polygon(points, **{'fill': '', **kw})


# ---------------------------------------------------------------- ttk: dropdowns, tabs, scrollbars, progress

def _piece(w, h, r, fill, edge=None):
    im = Image.new('RGBA', (w, h))
    if edge:
        im.paste(edge, (0, 0, w, h), mask(w, h, r))
        im.paste(fill, (1, 1, w - 1, h - 1), mask(w - 2, h - 2, r - 1))
    else:
        im.paste(fill, (0, 0, w, h), mask(w, h, r))
    return im


def _pieces():
    c, r = color, min(now['corners'], 15)
    arrow = Image.new('RGBA', (88, 64))
    ImageDraw.Draw(arrow).line([(24, 24), (40, 40), (56, 24)], fill=c(MINT), width=7, joint='curve')
    chip = min(r, 14)
    return dict(
        field=_piece(40, 34, r, c(CARD), c(EDGE)), fieldon=_piece(40, 34, r, c(CARD), mix(c(EDGE), c(MINT), .7)),
        arrow=arrow.resize((22, 16), Image.Resampling.LANCZOS),
        tab=Image.new('RGBA', (40, 32)), tabhover=_piece(40, 32, chip, c(CARD)), tabon=_piece(40, 32, chip, c(SEL)),
        vthumb=_piece(8, 24, 4, mix(c(CARD), c(SUB), .45)), hthumb=_piece(24, 8, 4, mix(c(CARD), c(SUB), .45)),
        vrail=Image.new('RGBA', (8, 12)), hrail=Image.new('RGBA', (12, 8)),
        vgone=Image.new('RGBA', (8, 24)), hgone=Image.new('RGBA', (24, 8)),
        bar=_piece(24, 8, 4, c(MINT)), rail=_piece(24, 8, 4, c(EDGE)),
        btn=_piece(40, 34, r, c(CARD), c(EDGE)), btnon=_piece(40, 34, r, mix(c(CARD), c(FG), .14), c(EDGE)))


def _styles(root):
    style = ttk.Style(root)
    pics = root.__dict__.get('_look_pics')
    look = (now['theme'], now['corners'], frosted(), now['font'], now['size'])
    if pics and root._look_seen == look:
        return
    root._look_seen = look
    made = _pieces()
    if pics is None:
        pics = root._look_pics = {k: ImageTk.PhotoImage(v, master=root) for k, v in made.items()}
        style.theme_create('soft', parent='clam')
        style.theme_use('soft')
        make = style.element_create
        make('Soft.field', 'image', pics['field'], ('focus', pics['fieldon']), ('active', pics['fieldon']), border=16, sticky='nsew', padding=(10, 4, 4, 4))
        make('Soft.arrow', 'image', pics['arrow'], sticky='')
        make('Soft.tab', 'image', pics['tab'], ('selected', pics['tabon']), ('active', pics['tabhover']), border=15, sticky='nsew', padding=(10, 5))
        make('Soft.vthumb', 'image', pics['vthumb'], ('disabled', pics['vgone']), border=(0, 5), sticky='ns')
        make('Soft.hthumb', 'image', pics['hthumb'], ('disabled', pics['hgone']), border=(5, 0), sticky='ew')
        make('Soft.vrail', 'image', pics['vrail'], sticky='ns')
        make('Soft.hrail', 'image', pics['hrail'], sticky='ew')
        make('Soft.bar', 'image', pics['bar'], border=(5, 0), sticky='ew')
        make('Soft.rail', 'image', pics['rail'], border=(5, 0), sticky='ew')
        make('Soft.btn', 'image', pics['btn'], ('active', pics['btnon']), border=16, sticky='nsew', padding=(12, 4))
        fill = {'sticky': 'nsew'}
        style.layout('TCombobox', [('Soft.field', {**fill, 'children': [
            ('Soft.arrow', {'side': 'right', 'sticky': 'e'}),
            ('Combobox.padding', {**fill, 'expand': 1, 'children': [('Combobox.textarea', fill)]})]})])
        style.layout('TNotebook', [('Notebook.client', fill)])
        style.layout('TNotebook.Tab', [('Soft.tab', {**fill, 'children': [('Notebook.label', {'sticky': ''})]})])
        style.layout('Vertical.TScrollbar', [('Soft.vrail', {'sticky': 'ns', 'children': [('Soft.vthumb', {'expand': 1, 'sticky': 'nsew'})]})])
        style.layout('Horizontal.TScrollbar', [('Soft.hrail', {'sticky': 'ew', 'children': [('Soft.hthumb', {'expand': 1, 'sticky': 'nsew'})]})])
        style.layout('Horizontal.TProgressbar', [('Soft.rail', {**fill, 'children': [('Soft.bar', {'side': 'left', 'sticky': 'ns'})]})])
        style.layout('TButton', [('Soft.btn', {**fill, 'children': [('Button.label', {'sticky': ''})]})])
    else:
        for name, im in made.items():
            pics[name].paste(im)
    back = _shade(BG, 'background')
    c = color
    style.configure('.', background=back, foreground=c(FG), font=font(10), borderwidth=0, focuscolor=back)
    style.configure('TCombobox', fieldbackground=c(CARD), background=back, foreground=c(FG), selectbackground=c(CARD),
                    selectforeground=c(FG), insertcolor=c(MINT), padding=2)
    dim = mix(c(CARD), c(FG), .5)
    style.map('TCombobox', fieldbackground=[('disabled', c(CARD)), ('readonly', c(CARD))], foreground=[('disabled', dim)],
              selectbackground=[('!focus', c(CARD)), ('readonly', c(CARD))], selectforeground=[('disabled', dim)], background=[('active', back)])
    style.configure('TNotebook', background=back, borderwidth=0, bordercolor=back, lightcolor=back, darkcolor=back, tabmargins=(0, 0, 0, 4))
    style.configure('TNotebook.Tab', background=back, foreground=c(SUB), font=font(10, True))
    style.map('TNotebook.Tab', background=[('active', back), ('selected', back)],
              foreground=[('selected', c(FG) if light() else c(MINT)), ('active', c(FG))])
    for kind in ('Vertical.TScrollbar', 'Horizontal.TScrollbar', 'Horizontal.TProgressbar'):
        style.configure(kind, background=c(CARD), troughcolor=c(CARD))
        style.map(kind, background=[('active', c(CARD)), ('disabled', c(CARD))])
    style.configure('TButton', background=back, foreground=c(FG), font=font(10, True), anchor='center')
    style.map('TButton', background=[('active', back)], foreground=[('disabled', dim)])
    for option, value in (('background', c(CARD)), ('foreground', c(FG)), ('selectBackground', c(SEL)), ('selectForeground', c(FG)),
                          ('borderWidth', 0), ('highlightThickness', 0)):
        root.option_add('*TCombobox*Listbox.' + option, value)
    root.option_add('*TCombobox*Listbox.font', font(10))


def _dropdown(box):
    """The popup list of a dropdown keeps the colours it was made with, so set them again."""
    try:
        name = box.tk.call('ttk::combobox::PopdownWindow', box) + '.f.l'
        box.tk.call(name, 'configure', '-background', color(CARD), '-foreground', color(FG),
                    '-selectbackground', color(SEL), '-selectforeground', color(FG), '-font', str(font(10)))
    except tk.TclError:
        pass
