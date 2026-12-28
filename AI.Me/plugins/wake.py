"""Idle wake listener. Threshold and refractory interval adapted from Wyoming."""
import json
import os
from pathlib import Path
import subprocess as sp
import time
from plugins import memory

COMMAND=['powershell.exe','-NoProfile','-NonInteractive','-File',str(Path(__file__).with_name('wake.ps1'))]
DEFAULT='Hey Maestro'


def normalize(text):
    value=' '.join(text.split())
    if not 2<=len(value)<=48 or len(value.split())>6 or not all(c.isalpha() or c==' ' for c in value):
        raise ValueError('Use one to six spoken words containing letters and spaces.')
    return value


def check(phrase,wav=None):
    data=dict(phrase=normalize(phrase),check=wav is None,wav=str(wav) if wav else None)
    result=sp.run(COMMAND,input=json.dumps(data).encode(),capture_output=True,timeout=15,
                  creationflags=sp.CREATE_NO_WINDOW)
    if result.returncode:
        raise RuntimeError('Windows speech could not load this phrase. Check the installed speech language.')
    return result.stdout.strip().decode()


class Wake:
    def __init__(self):
        self.proc=None
        self.after=0
        self.phrase=DEFAULT
        self.enabled=False
        self.error=''
        try:
            self.phrase=normalize(memory.setting('wake_phrase',DEFAULT))
            self.enabled=memory.setting('wake_enabled','0')=='1'
        except Exception:
            self.error='Could not load wake settings.'

    def apply(self,phrase,enabled):
        phrase=normalize(phrase)
        if enabled and check(phrase)!='VALID':
            raise ValueError('Wake word unsupported.')
        self.pause()
        self.enabled=False
        memory.configure(wake_phrase=phrase,wake_enabled=int(enabled))
        self.phrase=phrase
        self.enabled=enabled
        self.error=''

    def pause(self):
        if self.proc:
            proc,self.proc=self.proc,None
            if proc.poll() is None:
                proc.terminate()
            proc.stdout.close()
        self.after=time.monotonic()+1.2

    def tick(self,idle):
        if not self.enabled or self.error or not idle:
            self.pause()
            return False
        if time.monotonic()<self.after:
            return False
        try:
            if self.proc is None:
                self.proc=sp.Popen(COMMAND,stdin=sp.PIPE,stdout=sp.PIPE,stderr=sp.DEVNULL,
                                   creationflags=sp.CREATE_NO_WINDOW)
                self.proc.stdin.write(json.dumps(dict(phrase=self.phrase,parent=os.getpid())).encode())
                self.proc.stdin.close()
            elif self.proc.poll() is not None:
                hit=self.proc.returncode==0 and self.proc.stdout.read().strip()==b'WAKE'
                self.pause()
                if not hit:
                    raise RuntimeError('Wake listener stopped.')
                return True
        except Exception:
            self.pause()
            self.error='Wake unavailable. Check microphone access, then save again.'
        return False

