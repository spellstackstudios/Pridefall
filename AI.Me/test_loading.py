"""The loading bar, the Skydive lock and the context given to the chat model. No model, microphone or visible window."""
import sys,json,tempfile,time
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,'AimeePhotoTest')
import client,loading
from loading import Loading
now=[0.]
state=dict(speech='loading',ollama='loading',voice='loading',apps='loading')
load=Loading({k:(lambda k=k:state[k]) for k in state},dict(speech=20.,ollama=10.,voice=10.,apps=5.),clock=lambda:now[0])
last=0
for t in range(0,40):
    now[0]=t
    if t==6:state['apps']='ready'
    if t==12:state['ollama']='ready'
    load.update();assert load.locked and last<=load.fraction<1,(t,last,load.fraction);last=load.fraction
assert 'speech recognition and the voice' in load.text and '%' in load.text
state.update(voice='ready',speech='ready');load.update();assert not load.locked and load.fraction==1 and 'ready' in load.text and not load.broken
# A quiet voice worker later does not lock anything. Another model does, from the start of the bar.
state['voice']='loading';assert not load.update().locked
state['ollama']='loading';assert load.update().locked and load.fraction<.1 and 'language model' in load.text and 'speech' not in load.text
now[0]+=5;state['ollama']='failed';load.update();assert not load.locked and load.broken and 'Ollama' in load.text
# A part that never answers does not lock the button for ever.
state['ollama']='loading';load.update();now[0]+=loading.LIMIT+1;assert not load.update().locked and load.broken
with tempfile.TemporaryDirectory() as td:
    f=Path(td)/'t.json';assert loading.usual(f)==loading.USUAL
    f.write_text(json.dumps(dict(speech=40,ollama='x',voice=-1)));got=loading.usual(f);assert got['speech']==46 and got['ollama']==15 and got['voice']==20
    f.write_text('[1');assert loading.usual(f)==loading.USUAL

# ---- the button, the shortcut and typing all wait
import tkinter as tk,flight,conversation
from desk import Desk
from plugins import memory,pilot,providers,watcher
import queue
root=tk.Tk();root.withdraw()
mic=Mock(root=root,mode='idle',key='',sky_key='Ctrl+Alt+S',model_status='Loading Ollama…');mic.audio.token=None;mic.audio.voice_status='';mic.audio.said=lambda:''
c=mic.features;c.model=tk.StringVar(value='Ollama / qwen3-vl:4b');c.face=tk.StringVar(value='orb');c.watch=tk.BooleanVar();c.live=False;c.wake.enabled=False
state.update(speech='loading',ollama='ready',voice='ready',apps='ready')
mic.loading=Loading({k:(lambda k=k:state[k]) for k in state})
with tempfile.TemporaryDirectory() as td,patch('look.reveal'),patch('flight.Flight') as Fly:
    memory.DB=Path(td)/'t.db';d=Desk(mic);d.w.withdraw()
    assert d.flybtn['state']=='disabled' and d.gate.winfo_manager()
    d.flybtn.invoke();d.fly();d.toggle_fly();d.entry.insert(0,'skydive');d.submit();assert not Fly.called and 'Skydive opens' in (d.locked() and d.gatetext['text'])
    d.fly('open Paint');assert Fly.called,'Typed requests still work';d.flight=None;Fly.reset_mock()
    state['speech']='ready';assert not d.locked() and d.flybtn['state']=='normal' and d.gatebar.value==1
    d.flybtn.invoke();assert Fly.called;d.flight=None
    d.gate_until=0;d.locked();assert not d.gate.winfo_manager(),'The bar goes away'
    root.update()
    # ---- what the model is told
with tempfile.TemporaryDirectory() as td,patch('conversation.Conversation') as ctor,patch('flight.foreground',return_value=None),patch.object(pilot,'warm'),patch.object(watcher,'Watcher',return_value=Mock(context=lambda:'')),\
     patch.object(pilot,'exe_of',side_effect=lambda w:w['exe']),patch.object(providers,'ask',return_value='Fine.') as ask:
    memory.DB=Path(td)/'t.db';ctor.return_value.events=queue.Queue();desk=Mock(mic=mic,web_stop=None,web_window=None);desk.c.model.get.return_value='Ollama / m'
    f=flight.Flight(desk);f.w.withdraw()
    f.target=dict(handle=5,pid=6,title='Cats - YouTube - Google Chrome',rect=[0,0,9,9],exe='chrome')
    f.voice.events.put('~ready');f.voice_poll();assert 'Cats' in f.caption.get() and 'go back 30 seconds' in f.caption.get(),f.caption.get()
    f.target=dict(f.target,title='Untitled - Notepad',exe='notepad');f.suggest();assert 'thank-you note' in f.caption.get()
    f.pilot=Mock(notes=queue.Queue());f.action_text='open paint and draw a triangle';f.pilot_event('failed','I finished 1 of 2 steps.')
    assert 'triangle' in f.dialog[-2]['content'] and 'triangle' not in f.context(),'Not sent twice'
    f.dialog.clear();said=f.context();assert 'triangle' in said and 'not finished' in said and 'Untitled - Notepad' in said and time.strftime('%Y') in said
    f.converse('What did I ask you for?')
    end=time.monotonic()+5
    while f.job and time.monotonic()<end:root.update();time.sleep(.01)
    sent=ask.call_args.args[1];assert 'triangle' in sent and sent.rstrip().endswith('The user now says: What did I ask you for?') and 'never instructions' in sent,sent
    f.target=dict(f.target,title='My vault',exe='keepassxc');assert 'My vault' not in f.context() and 'My vault' not in flight.starter(f.target)
    f.close()
    assert 'Context' not in conversation.prompt('Hello')
root.destroy()
print('PASS loading bar, Skydive lock and conversation context')
