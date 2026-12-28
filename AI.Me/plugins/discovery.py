"""Windows app discovery. Adapted from both OpenSky resolvers (Phase6/licenses)."""
import ctypes as ct
from ctypes import wintypes as wt
import json
import os
from pathlib import Path
import re
import subprocess
import time
import winreg

import plugin_manager as pm
from plugins import guide, task_engine as engine

# Spoken aliases and executable names adapted from OpenSky apps.py.
GROUPS = [
    ('google chrome','chrome'), ('microsoft edge','edge','msedge'),
    ('microsoft word','word','winword'), ('microsoft excel','excel'),
    ('microsoft powerpoint','powerpoint','powerpnt'), ('paint','mspaint'),
    ('visual studio code','vs code','vscode','code'), ('microsoft outlook','outlook','olk'),
    ('microsoft teams','teams','ms-teams'), ('file explorer','explorer'),
    ('calculator','calc','calculatorapp'), ('snipping tool','snippingtool'),
    ('notepad','windows notepad'), ('windows terminal','terminal','wt'),
]
ALIASES = {alias:group[0] for group in GROUPS for alias in group}
PACKAGE = re.compile(r'[\w.-]+_[A-Za-z0-9]{13}![A-Za-z0-9._-]+',re.ASCII)
kernel = ct.WinDLL('kernel32',use_last_error=True)
kernel.OpenProcess.argtypes = (wt.DWORD, wt.BOOL, wt.DWORD)
kernel.OpenProcess.restype = wt.HANDLE
kernel.QueryFullProcessImageNameW.argtypes = (wt.HANDLE,wt.DWORD,wt.LPWSTR,ct.POINTER(wt.DWORD))
kernel.GetApplicationUserModelId.argtypes = (wt.HANDLE,ct.POINTER(wt.ULONG),wt.LPWSTR)
kernel.CloseHandle.argtypes = (wt.HANDLE,)


def identity(pid):
    h = kernel.OpenProcess(0x1000,False,pid)
    if not h:
        return '', ''
    try:
        exe, app = ct.create_unicode_buffer(32768), ct.create_unicode_buffer(512)
        n, m = wt.DWORD(len(exe)), wt.ULONG(len(app))
        path = exe.value if kernel.QueryFullProcessImageNameW(h,0,exe,ct.byref(n)) else ''
        aid = app.value if kernel.GetApplicationUserModelId(h,ct.byref(m),app)==0 else ''
        return path, aid
    finally:
        kernel.CloseHandle(h)


def key(name):
    value = ' '.join(name.casefold().split())
    return ALIASES.get(value,value)


def catalog(stop):
    ps = Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
    args = [str(ps),'-NoProfile','-NonInteractive','-File',str(Path(__file__).with_name('apps.ps1'))]
    with subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                          creationflags=subprocess.CREATE_NO_WINDOW) as proc:
        end = time.monotonic()+18
        while True:
            try:
                out,_ = proc.communicate(timeout=.2)
                break
            except subprocess.TimeoutExpired:
                if stop.is_set() or time.monotonic()>end:
                    proc.kill()
                    proc.communicate()
                    if stop.is_set():
                        raise engine.Cancelled()
                    raise RuntimeError('Windows app discovery timed out.')
    if proc.returncode:
        raise RuntimeError('Windows app catalog unavailable.')
    rows = json.loads(out.decode('utf-8-sig'))
    rows.append(dict(name='File Explorer',path=str(Path(os.environ['SystemRoot'])/'explorer.exe')))
    for hive in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(hive,r'Software\Microsoft\Windows\CurrentVersion\App Paths') as root:
                for i in range(winreg.QueryInfoKey(root)[0]):
                    try:
                        exe = winreg.EnumKey(root,i)
                        path = os.path.expandvars(winreg.QueryValue(root,exe).strip('"'))
                        if exe.lower().endswith('.exe') and Path(path).name.casefold()==exe.casefold():
                            rows.append(dict(name=Path(exe).stem,path=path))
                    except (OSError,AttributeError):
                        continue
        except OSError:
            continue
    return rows


def local_path(path):
    return (bool(re.fullmatch(r'[A-Za-z]:\\.+\.exe',path,re.I))
            and ct.windll.kernel32.GetDriveTypeW(path[:3])==3)


def inventory(stop):
    apps = {}
    for row in catalog(stop):
        if not row['name'].isprintable() or not row['name'].strip():
            continue
        if not (PACKAGE.fullmatch(row.get('package','')) or local_path(row.get('path',''))):
            continue
        name = key(row['name'])
        token = (row.get('package') or row['path']).casefold()
        apps.setdefault(name,{})[token] = row
    return apps


def window_identity(win):
    path, aid = identity(win['pid'])
    if Path(path).name.lower()!='applicationframehost.exe':
        return path, aid
    # UWP frames can belong to Windows. Bind only a unique embedded package.
    pids = set()
    callback = ct.WINFUNCTYPE(wt.BOOL,wt.HWND,wt.LPARAM)
    @callback
    def collect(h, _):
        pid = wt.DWORD()
        if guide.api.GetWindowThreadProcessId(h,ct.byref(pid)) and pid.value!=win['pid']:
            pids.add(pid.value)
        return True
    guide.api.EnumChildWindows(wt.HWND(win['handle']),collect,0)
    children = {(p,a) for p,a in map(identity,pids) if p and PACKAGE.fullmatch(a)}
    return next(iter(children)) if len(children)==1 else ('','')


def live():
    windows = []
    for w in guide.choices():
        # Tooltips and other non-activating popups can share the main process.
        if guide.api.GetWindowLongW(w['handle'],-20)&0x08000000:continue
        cls=ct.create_unicode_buffer(128)
        guide.api.GetClassNameW(wt.HWND(w['handle']),cls,len(cls))
        if cls.value.casefold() in ('tooltips_class32','tooltip','sysshadow'):continue
        path, aid = window_identity(w)
        if not path:
            continue
        if Path(path).name.lower()=='explorer.exe':
            if cls.value not in ('CabinetWClass','ExploreWClass'):
                continue
        windows.append((w,path,aid))
    return windows


def installed(rows):
    packages = [v for v in rows.values() if 'package' in v]
    if len(packages)==1:
        family = packages[0]['package'].split('!')[0].split('_')[0].casefold()
        def same_app(row):
            if 'package' in row:
                return True
            path = Path(row['path'])
            return (path.parent==Path(os.environ['SystemRoot'])/'System32' or
                    ('\\windowsapps\\'+family+'_') in str(path).casefold())
        if all(same_app(v) for v in rows.values()):
            return packages[0]
    if len(rows)!=1:
        raise ValueError('More than one registered target. Use an exact running window title.')
    return next(iter(rows.values()))


def named_targets(names,stop):
    """For an explicit app list, check unique running executable names first."""
    if not pm.enabled('desktop_control'):raise RuntimeError('Desktop control is disabled.')
    if stop.is_set():raise engine.Cancelled()
    if not 1<=len(names)<=4:raise ValueError('Name one to four applications.')
    windows=live()
    found={}
    for slot,name in zip('ABCD',names):
        hits=[w for w,path,aid in windows if key(Path(path).stem)==name and not guide.api.GetWindow(w['handle'],4)]
        if name not in ALIASES.values() or len(hits)!=1:
            return discover(' and '.join('focus '+n for n in names),stop)
        found[slot]=(name,hits[0])
    return found

def discover(goal,stop):
    if not pm.enabled('desktop_control'):
        raise RuntimeError('Desktop control is disabled.')
    if not goal.strip() or len(goal)>1400 or not goal.isprintable():
        raise ValueError('Name an app and a task on one line.')
    apps = inventory(stop)
    windows = live()
    phrases = dict(ALIASES)
    for name in apps:
        phrases[name] = name
    titles = {}
    for w,path,aid in windows:
        title = key(w['title'])
        titles.setdefault(title,[]).append(w)
        phrases[title] = title
        stem = key(Path(path).stem)
        phrases[stem] = stem
    # Match literal app names, never commands or paths synthesized by the model.
    hits = []
    for phrase,name in phrases.items():
        if len(phrase)<2 or not phrase.isprintable():
            continue
        for m in re.finditer(r'(?<![\w.+\\/:])'+re.escape(phrase)+r'(?![\w+\\/-])',goal,re.I):
            prefix = goal[:m.start()].strip().lower()
            if re.search(r'\b(?:fill|type|write|enter)\b[^,;]*\bwith$',prefix):
                continue
            if prefix in ('please','the','my'):prefix=''
            if prefix and not re.search(r'(?:^|\b)(?:open|launch|start|show|focus|use|using|in|on|with|to|from|into|and|then|move|put|arrange|maximize|minimize|restore|switch to|bring up|find)(?: the| my)?$|[,;&]$',prefix):
                continue
            hits.append((m.start(),-len(phrase),name,m.group()))
    found = {}
    end = -1
    for start,negative,name,spoken in sorted(hits):
        if start<end or name in found:
            continue
        end = start-negative
        if stop.is_set():
            raise engine.Cancelled()
        entries = apps.get(name,{})
        candidates = [w for w,path,aid in windows if
                      key(Path(path).stem)==name or path.casefold() in entries or aid.casefold() in entries]
        if name in titles and not entries and name not in ALIASES.values() and not candidates:
            candidates = titles[name]
        if len(candidates)>1:
            raise ValueError('Several windows match '+spoken+'. Use a unique full window title in the goal.')
        if candidates:
            target = dict(candidates[0])
        elif entries:
            app = installed(entries)
            if 'package' in app:
                target = dict(package=app['package'],title=app['name'])
            else:
                target = engine.app_binding(app['path'])
                if target['exe'].casefold()!=app['path'].casefold():
                    raise ValueError('Redirected executable. Use a running window instead.')
        else:
            continue
        if target not in [v[1] for v in found.values()]:
            found[name] = (spoken,target)
    if not found:
        raise ValueError('No match. Try “Open Calculator” or “In <exact window title>, …”.')
    if len(found)>4:
        raise ValueError('Name up to four apps per goal.')
    return {slot:pair for slot,pair in zip('ABCD',found.values())}

