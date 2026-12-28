"""Run a real local Ollama request through the application, without mic, playback or visible windows."""
import sys,time,tkinter as tk
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent/'AimeePhotoTest'))
import standalone,desk,client,mic_control
result=[]
def run(d):
    m=d.mic
    root=m.root
    def wait():
        if m.mode=='idle':
            if d.c.history:
                result.append(d.c.history[-1]['content'])
            print('Result',result,'Models',d.picker['values'],flush=True)
            root.destroy()
        else:root.after(100,wait)
    def ask():
        if not d.picker['values']:
            root.after(300,ask)
            return
        d.entry.insert(0,'What is 17 + 15? Reply with the number only.')
        d.submit()
        root.after(100,wait)
    root.after(100,ask)
    root.after(100000,root.destroy)
def silent_start(self,show,reply):
    self.show,self.reply=show,reply
    self.root.after(45,self.poll)
with patch.object(desk.Desk,'open',run),patch.object(client.ReplyAudio,'play',lambda *a:None),patch.object(mic_control.Mic,'start',silent_start),patch('tkinter.Toplevel.deiconify',lambda *a:None),patch('launch_session.Session') as isolated:
    isolated.return_value.requested.return_value=False
    standalone.main()
assert result and '32' in result[0]
