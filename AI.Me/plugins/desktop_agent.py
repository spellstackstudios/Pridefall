"""Discover, open and bind only Windows targets in a reviewed desktop goal."""
from pathlib import Path
import os
import re
import subprocess
import time

from plugins import autopilot, discovery as d, guide, task_engine as engine, task_plan as plan


def start_app(target,stop):
    if not engine.pm.enabled('desktop_control') or stop.is_set():
        raise engine.Cancelled()
    existing = {(w['handle'],w['pid']) for w in guide.choices()}
    package = target.get('package')
    if package:
        if not d.PACKAGE.fullmatch(package) or not any(
            app.get('package')==package for app in d.catalog(stop)):
            raise RuntimeError('App registration changed. Discover again.')
        command = [str(Path(os.environ['SystemRoot'])/'explorer.exe'),'shell:AppsFolder\\'+package]
    else:
        if engine.app_binding(target['exe']) != target:
            raise RuntimeError('Executable changed. Discover again.')
        command = [target['exe']]
    if stop.is_set() or not engine.pm.enabled('desktop_control'):
        raise engine.Cancelled()
    proc = subprocess.Popen(command,cwd=str(Path(command[0]).parent),shell=False)
    last = None
    until = time.monotonic()+18
    while time.monotonic()<until:
        if stop.wait(.3):
            raise engine.Cancelled()
        matches = []
        for win,path,aid in d.live():
            if (win['handle'],win['pid']) in existing:
                continue
            if package:
                if aid.casefold()!=package.casefold():
                    continue
            elif path.casefold()!=target['exe'].casefold():
                continue
            matches.append(win)
        if len(matches)==1 and matches[0]==last:
            return last
        last = matches[0] if len(matches)==1 else None
    raise RuntimeError('Opened '+target['title']+' but no unique new app window was verified. No retry.')


class Desktop(autopilot.Agent):
    def __init__(self,goal,selection,model,emit,approve):
        self.names = {k:v[0] for k,v in selection.items()}
        super().__init__(goal,{k:v[1] for k,v in selection.items()},model,emit,approve)
        self.opened = set()
        self.expected = {k:d.window_identity(win) for k,win in self.wins.items() if 'handle' in win}

    def check_identity(self,k):
        win = engine.bound(self.wins[k])
        if not self.expected[k][0] or d.window_identity(win)!=self.expected[k]:
            raise RuntimeError('Application identity changed. Discover again.')
        return win

    def perform(self,step):
        self.check_identity(step.slot)
        return super().perform(step)

    def allow_button(self,line):
        if line.strip():
            raise ValueError('Desktop mode asks before each click.')

    def summary(self):
        lines = []
        for k,w in self.wins.items():
            if 'handle' in w:
                path,_ = self.expected[k]
                detail = f"Use {w['title']} (PID {w['pid']})\n{path}"
            else:
                detail = 'Open '+(w.get('package') or w['exe'])
            lines.append(f'{k}  /  {self.names[k]}\n{detail}')
        return '\n\n'.join(lines)

    def reveal(self,slot):
        self.guard()
        win = self.check_identity(slot)
        h = win['handle']
        if guide.api.IsIconic(h):
            guide.api.ShowWindowAsync(h,9)
            for _ in range(24):
                if self.stop.wait(.08):
                    raise engine.Cancelled()
                if not guide.api.IsIconic(h):
                    break
        if guide.api.GetForegroundWindow()!=h:
            guide.api.SetForegroundWindow(h)
            if self.stop.wait(.22):
                raise engine.Cancelled()
        self.wins[slot] = engine.bound(win)

    def initial(self):
        for k,win in self.wins.items():
            self.guard()
            if 'handle' in win:
                self.check_identity(k)
        for k,win in self.wins.items():
            self.guard()
            if 'handle' not in win:
                self.emit('status','Opening '+self.names[k]+'…')
                self.wins[k] = start_app(win,self.stop)
                self.expected[k] = d.window_identity(self.wins[k])
                self.opened.add(k)
            self.reveal(k)
            self.emit('log',k+'  /  '+('Opened ' if k in self.opened else 'Found ')+self.names[k])
        direct=plan.named_window_steps(self.goal,self.names)
        if direct:
            self.steps=direct
            self.publish()
            return
        # An open-only goal needs no generated control actions.
        remaining = self.goal
        for name in sorted(self.names.values(),key=len,reverse=True):
            remaining = re.sub(re.escape(name),' ',remaining,flags=re.I)
        if not re.sub(r'\b(open|launch|start|show|focus|use|please|the|and|then|my|app)\b|[\s,.!&;]+','',remaining,flags=re.I):
            self.steps = [plan.Step(k,'focus') for k in self.names]
            self.publish()
            return
        super().initial()

    def ready(self,step):
        if step.verb in plan.CONTROLS:
            self.reveal(step.slot)
        return super().ready(step)

