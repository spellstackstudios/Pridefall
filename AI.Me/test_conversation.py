import sys,queue,time,tempfile,threading,tkinter as tk
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,'AimeePhotoTest')
import client,flight,conversation
from plugins import memory,providers
root=tk.Tk()
root.withdraw()
mic=Mock(root=root,mode='idle')
mic.features.live=False
mic.audio.token=None
desk=Mock(mic=mic)
desk.c.model.get.return_value='Ollama / '+providers.DEFAULT
def wait(fn):
    until=time.monotonic()+40
    while not fn():
        root.update()
        time.sleep(.02)
        assert time.monotonic()<until,f.caption.get()
def send(*msgs):
    for msg in msgs:f.voice.events.put(msg)
    f.voice_poll()
with tempfile.TemporaryDirectory() as td,patch('conversation.Conversation') as ctor,patch('flight.foreground',return_value=None):
    memory.DB=Path(td)/'temp.db'
    ctor.return_value.events=queue.Queue()
    f=flight.Flight(desk)
    f.w.withdraw()
    send('~ready')
    assert f.spoken.get() and 'Listening' in f.talk['text']
    send('~speech','=What is six times seven?','~ready')
    wait(lambda:not f.job)
    print(f.caption.get(),flush=True)
    assert mic.reply.called and any(v in mic.reply.call_args.args[0].lower() for v in ('42','forty-two','forty two'))
    mic.audio.token=object()
    mic.audio.stop.reset_mock()
    send('~speech')
    mic.audio.stop.assert_not_called()               # A sound alone never ends a reply.
    send('~partial Wait, what about Spain then?')
    mic.audio.stop.assert_called_once()
    mic.audio.token=None
    with patch.object(providers,'ask',return_value='Okay.') as ask:
        send('=I prefer short answers.','~ready')
        wait(lambda:not f.job)
        assert len(ask.call_args.args[3])==2
        assert 'short answers' in conversation.prompt('Hello')
        memory.configure(enabled='0')
        assert 'short answers' not in conversation.prompt('I prefer detailed answers.')
        assert len(memory.entries('notes'))==1
        f.target={'title':'test'}
        with patch('flight.describe',return_value='A window.') as vision:
            send('~speech','=What is on my screen?','~ready')
            wait(lambda:not f.job)
            vision.assert_called_once()
        send('~speech','=Tell me more.','~ready')
        old=f.job
        send('~speech')
        assert not old.is_set() or f.job is None
        send('~partial Actually tell me about otters')
        assert old.is_set() or f.job is None
        assert not desk.website.called
    memory.configure(enabled=1)
    def streamed(*args,partial=None):
        partial('First sentence. ')
        partial('Second sentence.')
        return 'First sentence. Second sentence.'
    with patch.object(providers,'ask',side_effect=streamed):
        mic.stream_reply.return_value=True
        mic.reply.reset_mock()
        send('~speech','=Tell me two things.','~ready')
        wait(lambda:not f.job)
        mic.stream_reply.assert_called_once()
        feed=mic.stream_reply.call_args.args[0]
        assert list(feed.phrases(lambda:True))==['First sentence.','Second sentence.']
        mic.reply.assert_not_called()
    # Live requests. A stand-in pilot keeps this test away from real windows.
    from plugins import pilot
    runs=[]
    class Fake:
        browser=None
        early=None
        def __init__(self,goal,model,stop,emit,approve,**kw):
            self.goal,self.stop,self.emit,self.approve=goal,stop,emit,approve
            self.early,self.rest=kw.get('early'),None
            self.pause,self.voice_paused,self.said,self.finish=threading.Event(),True,[],queue.Queue()
            runs.append(self)
        def steer(self,text):self.said.append(text);self.pause.clear()
        def hear_more(self,ready):self.heard=ready
        def finish_hearing(self,text):self.rest=text
        def resume(self):self.voice_paused=True;self.pause.clear()
        def run(self):
            while not self.stop.is_set():
                try:step=self.finish.get(timeout=.05)
                except queue.Empty:continue
                if step=='ask':self.allowed=self.approve({'title':'Mail'},'Click “Send”\nThis may be hard to undo.',self.stop)
                else:return step
            raise pilot.Cancelled('Stopped.')
    with patch.object(pilot,'Pilot',Fake),patch.object(pilot,'pilot_model',return_value='m'),patch.object(pilot,'warm'),patch('os.startfile',side_effect=AssertionError('opened a page')):
        mic.audio.token=object()
        f.last_reply='You could try saying open a YouTube tab.'
        send('~speech','=Open a YouTube tab.','~ready')
        assert not runs,'Acted on its own voice'
        mic.audio.token=None;f.echo_until=0
        send('~speech','=Open a YouTube tab.','~ready')
        send('~speech','~ready')                          # A noise pauses, then resumes.
        assert len(runs)==1 and not runs[0].stop.is_set() and not runs[0].pause.is_set()
        send('~speech');assert runs[0].pause.is_set(),'Keep still while the user talks'
        send('=Use the second one instead.','~ready')
        assert runs[0].said==['Use the second one instead'] and not runs[0].pause.is_set()
        send('~speech','=Hold on.','~ready');assert runs[0].pause.is_set()
        send('~speech','=Continue.','~ready');assert not runs[0].pause.is_set()
        for word,yes in (('No.',False),('Yes, go ahead.',True)):
            runs[0].finish.put('ask')
            wait(lambda:f.pending)
            send('~speech','='+word,'~ready')
            wait(lambda:hasattr(runs[0],'allowed'))
            assert runs[0].allowed is yes;del runs[0].allowed
        runs[0].finish.put('Opened YouTube.')
        wait(lambda:not f.pilot)
        assert 'Opened YouTube.' in f.caption.get() and mic.reply.call_args.args[0]=='Opened YouTube.'
        send('~speech','=Open YouTube in a new tab.','~ready')
        assert len(runs)==1,'Repeated the same page request'
        send('~speech','=Could you open Calculator and maximize it?','~ready')
        assert len(runs)==2 and runs[1].goal=='open Calculator and maximize it'
        send('~speech','=Stop.','~ready')
        f.listen()
        # Words appear while they are spoken. Work starts once a step is finished and confirmed.
        send('~ready','~speech','~partial Open Paint')
        assert f.caption.get()=='Open Paint' and len(runs)==2
        send('~partial Open Paint, then search')
        assert len(runs)==2
        send('~partial Open Paint, then search YouTube for')
        assert len(runs)==3 and runs[2].early==['Open Paint'] and not runs[2].pause.is_set()
        send('=Open Paint, then search YouTube for jazz.','~ready')
        assert runs[2].rest.startswith('Open Paint, then search YouTube for jazz') and len(runs)==3 and not runs[2].said
        send('~speech','=Not that one.','~ready');assert runs[2].said==['Not that one'],'Later words are corrections'
        f.last_action=('',-100);f.cancel_turn()
        send('~speech','~partial Open Paint, then search','~partial Open Paint, then search for','=Open Paint, then search for, never mind.','~ready')
        assert len(runs)==4 and runs[3].stop.is_set() and not f.pilot
        # Escape: once pauses, twice stops.
        f.last_action=('',-100);send('~speech','=Open Paint.','~ready')
        k=runs[4];keys=patch.object(flight.g.api,'GetAsyncKeyState',return_value=0)
        with keys as key:
            f.poll();key.return_value=0x8000;f.poll();f.poll()
            assert k.pause.is_set() and not k.stop.is_set() and 'Paused' in f.caption.get()
            key.return_value=0;f.poll();key.return_value=0x8000;f.poll()
            assert k.stop.is_set() and not f.voice
        # Settings by voice.
        f.listen();send('~speech','=Slow down the cursor.','~ready');assert f.pace=='slow',f.caption.get()
        send('~speech','=Make your text yellow.','~ready');assert str(f.reply_box['fg'])=='#ffe066'
        # Alerts speak up, and can carry on with a next step.
        f.target={'title':'Render','handle':1,'pid':2,'rect':[0,0,9,9]}
        with patch.object(flight.watcher,'Alert') as Alert,patch.object(pilot,'bring_front'):
            Alert.side_effect=lambda *a:Mock(done=a[3])
            send('~speech','=Tell me when the render is finished.','~ready')
            a=f.alerts[0];a.done(a,'true');wait(lambda:not f.alerts)
            assert 'the render is finished' in mic.reply.call_args.args[0]
            f.last_action=('',-100);send('~speech','=When the render is finished, open Paint.','~ready')
            a=f.alerts[0];a.done(a,'true');wait(lambda:len(runs)==6);assert runs[5].goal=='open Paint'
        send('~speech','=Stop.','~ready')
        assert runs[1].stop.is_set() and not f.pilot and not f.voice
        f.listen()
    with patch.object(f,'fly') as fly:
        send('~speech','=Please click Save.','~ready')
        fly.assert_called_once_with('click Save')
    f.listen()
    assert not f.voice
    f.listen()
    assert f.voice
    # The reviewed Tasks planner is still there when named.
    send('~speech','=Desktop task, open Calculator and maximize it','~ready')
    desk.open_tasks.assert_called_once_with('open Calculator and maximize it',desktop=True)
    assert f.active and f.voice and f.task_view is desk.tasks
    desk.tasks.review_panel=None
    desk.tasks.job=None
    desk.tasks.progress.get.return_value='Completed.'
    f.follow_task()
    assert f.voice and not f.task_view
    f.close()
    assert ctor.return_value.close.call_count==5
    print('PASS live requests, corrections, spoken approval, hands-free turns, interrupt, history, memory, vision, pause, close')
root.destroy()
