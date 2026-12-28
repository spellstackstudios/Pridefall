"""Hands-free integration via recorded-file grammar and synthetic dictation. Never opens a microphone."""
import json,subprocess,tempfile,time,sys,tkinter as tk,wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,'AimeePhotoTest')
import client,mic_control,face_overlay,desk,motion
from plugins import wake,zonos,memory,providers

client.args=SimpleNamespace(headless=False)
def audio_file(phrase):
    f=Path(td)/'test.wav'
    subprocess.run(client.SPEECH,input=json.dumps(dict(name='Microsoft Zira Desktop',rate=0,
                   text=phrase,wav=str(f))).encode(),check=True,creationflags=client.QUIET)
    return f

def pump(predicate,limit=75):
    end=time.monotonic()+limit
    while time.monotonic()<end and not errors and not predicate():
        root.update()
        time.sleep(.03)
    assert not errors,errors
    assert predicate()

with tempfile.TemporaryDirectory() as td:
    memory.DB=Path(td)/'test.db'
    assert not wake.Wake().enabled
    assert len(zonos.voices())==27
    assert wake.check('Hey Maestro',audio_file('Hey Maestro'))=='WAKE'
    for words in ['Hey mister','Open a window','Good morning']:
        assert wake.check('Hey Maestro',audio_file(words))=='QUIET'
    for phrase in ['','123','Hello;exit','this phrase has way too many words']:
        try:wake.normalize(phrase)
        except ValueError:continue
        raise AssertionError(phrase)
    wav=audio_file('Hello Atlas')
    root=tk.Tk()
    root.withdraw()
    errors=[]
    root.report_callback_exception=lambda *args:errors.append(args)
    audio=client.ReplyAudio()
    mic=mic_control.Mic(root,audio)
    with patch('tkinter.Toplevel.deiconify',lambda *a:None),patch.object(providers,'start',return_value=[providers.VISION]):
        show,hide=face_overlay.overlay(root,root.destroy,tk.StringVar(value='Mute'),lambda:None,on_exit=root.destroy,mic=mic)
        mic.show=show
        answers=[]
        mic.reply=answers.append
        c=mic.features
        panel=c.desk=desk.Desk(mic)
        mic.poll()
        panel.preferences()
        ui=panel.settings
        ui.w.withdraw()
        pump(lambda:ui.picker.current()>=0)
        name=next(v for v in ui.picker['values'] if 'Savannah' in v)
        ui.picker.set(name)
        ui.rate.set(2)
        ui.save_voice()
        assert client.speech_options()==(name,2)
        clips=[]
        def inspect(path,owner,token):
            assert len(motion.analyse(path))>10
            with wave.open(str(path),'rb') as f:
                assert f.getframerate()==44100
                clips.append(f.getnframes())
        with patch.object(motion,'play',side_effect=inspect):
            ui.preview()
            pump(lambda:not audio.token)
            audio.play('This is a test of our offline voice system.','Windows')
            pump(lambda:not audio.token)
        assert len(clips)==2
        print('PASS neural picker, preview and saved playback at 44.1 kHz',flush=True)
        ui.phrase.set('Hello Atlas')
        ui.enable_wake.set(True)
        ui.save_wake()
        assert wake.Wake().enabled and wake.Wake().phrase=='Hello Atlas'
        # Supply a WAV in place of actual microphone input. Never launch the idle mic in this test.
        c.wake.proc=subprocess.Popen(wake.COMMAND,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                     creationflags=client.QUIET)
        c.wake.proc.stdin.write(json.dumps(dict(phrase=c.wake.phrase,wav=str(wav))).encode())
        c.wake.proc.stdin.close()
        c.wake.proc.wait(timeout=15)
        c.wake.after=0
        with patch('plugins.wake.sp.Popen',side_effect=AssertionError('Unexpected microphone start')), \
             patch('neural_mic.dictate',return_value='=How are you?') as dictate, \
             patch('mic_control.winsound.MessageBeep'),patch.object(providers,'ask',return_value='Ready') as ask:
            pump(lambda:len(answers)==1,5)
            assert not c.live and not c.single and mic.mode=='idle'
            assert dictate.call_count==ask.call_count==1
            assert not c.wake.tick(True)
            ui.disable_wake()
            assert not wake.Wake().enabled
        root.destroy()
        print('PASS custom wake, negatives, one-turn handoff, cooldown and disable')
