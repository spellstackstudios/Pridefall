"""Real resident models, prerecorded input only. No speaker or microphone."""
import sys,time,subprocess,os,tempfile,threading
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,'AimeePhotoTest')
if '--mock-input' in sys.argv:
    import parakeet_worker as p, numpy as np, wave
    p.model=p.load()
    p.device=lambda:None
    p.sd.query_devices=lambda *args:{'default_samplerate':44100}
    class Fake:
        input_overflow=False
        def __init__(self,callback,**kwargs):self.callback=callback
        def __enter__(self):
            with wave.open('Phase8/Savannah.wav') as f:
                x=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype('float32')/32768
            x=np.pad(x,(17640,88200))
            def feed():
                for i in range(0,len(x)-1764,1764):
                    self.callback(x[i:i+1764,None],1764,None,self)
                    time.sleep(.006)
            threading.Thread(target=feed,daemon=True).start()
        def __exit__(self,*a):pass
    p.sd.InputStream=Fake
    p.resident()
else:
    import neural_mic as n,client,conversation
    from types import SimpleNamespace
    client.args=SimpleNamespace(headless=False)
    failures=[]
    threading.excepthook=lambda event:failures.append(event.exc_value)
    run=subprocess.Popen
    def fake(cmd,**kw):
        assert cmd[-1]=='--resident'
        return run([cmd[0],'-u','-B','-X','utf8',__file__,'--mock-input'],**kw)
    try:
        with patch.object(n.sp,'Popen',fake),patch.object(n,'selected',return_value='parakeet'):
            n.preload()
            p=n.worker
            n.wait_ready(p)
            for i in range(2):
                start=time.perf_counter()
                stream=conversation.Conversation()
                try:
                    first=stream.events.get(timeout=10)
                    assert first=='~ready',first
                    print('Time to simulated input',round(time.perf_counter()-start,3),flush=True)
                    assert stream.proc is p
                    while True:
                        line=stream.events.get(timeout=8)
                        if line.startswith('='):
                            assert 'assistant' in line
                            break
                        assert not line.startswith('!'),line
                finally:stream.close()
                assert n.gate.acquire(timeout=4)
                n.gate.release()
            print('PASS reused recognizer and stopped both input streams',flush=True)
    finally:n.close()
    audio=client.ReplyAudio()
    try:
        voice,rate=client.speech_options()
        def inspect(wav,owner,token):
            assert Path(wav).stat().st_size>2000
            print('Voice ready',round(time.perf_counter()-start,3),flush=True)
        with patch.object(client.motion,'play',side_effect=inspect) as play,patch.object(client.motion,'stop'):
            with audio.synth_lock:worker=audio.ensure_voice(voice,rate)
            for txt in ('I found the tab.','I found the tab.'):
                start=time.perf_counter()
                audio.play(txt,'Windows')
                while audio.token and time.perf_counter()-start<30:time.sleep(.03)
                assert audio.synth is worker and worker.poll() is None
            assert play.call_count==2
            feed=client.SpeechFeed()
            start=time.perf_counter()
            feed.append('I found the tab. ')
            audio.play(feed,'Windows')
            while play.call_count<3 and time.perf_counter()-start<10:time.sleep(.03)
            assert play.call_count==3,'Speech must start before final sentence arrives.'
            feed.append('Ready to help.')
            feed.finish()
            while audio.token and time.perf_counter()-start<20:time.sleep(.03)
            assert play.call_count==4 and worker.poll() is None
            feed=client.SpeechFeed()
            feed.append('Testing a longer sentence so interruption can stop it. ')
            audio.play(feed,'Windows')
            time.sleep(.09)
            audio.stop()
            assert worker.poll() is None and not audio.token
            with audio.synth_lock:pass
            assert play.call_count==4,'Cancelled response played.'
            assert not failures,failures
            print('PASS reused selected voice without playback')
    finally:audio.cool()
