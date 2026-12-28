import sys,queue,tempfile,json,tkinter as tk
from tkinter import ttk
from unittest.mock import patch,Mock
from pathlib import Path
sys.path.insert(0,'AimeePhotoTest')
import mic_picker as picker, neural_mic
root=tk.Tk()
root.withdraw()
mic=Mock(root=root,mode='idle',editing=False)
mic.features.live=False
mic.features.desk=None
errors=[]
def error(*args):
    errors.append(args)
    for w in root.winfo_children():w.destroy()
root.report_callback_exception=error
with tempfile.TemporaryDirectory() as td,patch.object(picker,'CONFIG',Path(td)/'test.json'),patch('conversation.Conversation') as worker,patch('neural_mic.preload'):
    worker.return_value.events=queue.Queue()
    def check(n=0):
        w=root.winfo_children()[0]
        w.withdraw()
        controls=w.winfo_children()
        device,model=[b for b in controls if isinstance(b,ttk.Combobox)]
        if device.current()<0:
            root.after(80,check)
            return
        buttons={b['text']:b for b in controls if isinstance(b,ttk.Button)}
        display=next(b for c in controls for b in c.winfo_children() if isinstance(b,tk.Text))
        assert len(model['values'])==7
        if n:
            assert 'sentence '+str(n-1) in display.get('1.0','end')
        if n==7:
            assert not picker.CONFIG.exists()
            buttons['Save'].invoke()
            return
        model.current(n)
        model.event_generate('<<ComboboxSelected>>')
        buttons={b['text']:b for b in controls if isinstance(b,ttk.Button)}
        buttons['Test dictation'].invoke()
        assert worker.call_args.args[0]==list(neural_mic.MODELS)[n]
        worker.return_value.events.put('=sentence '+str(n))
        root.after(125,check,n+1)
    root.after(80,check)
    root.after(15000,lambda:error('timeout'))
    picker.choose(mic)
    assert not errors,errors
    assert json.loads(picker.CONFIG.read_text())['model']=='whisper-small'
    assert worker.return_value.close.call_count==7
    print('PASS seven model selections, local transcripts, switching and save')
root.destroy()
