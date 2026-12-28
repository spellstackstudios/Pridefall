import os,sys,threading,subprocess,wave,time
from pathlib import Path
import numpy as np
os.environ['HF_HUB_OFFLINE']='1'
sys.path.insert(0,'AimeePhotoTest')
import parakeet_worker as p

if '--child' in sys.argv:
    from onnx_asr.models.nemo import NemoConformerTdt
    NemoConformerTdt._features_size=property(lambda self:128)
    p.model=p.onnx_asr.load_model('nemo-parakeet-tdt-0.6b-v3',path=str(Path('speech-model').resolve()),quantization='int8',providers=['CPUExecutionProvider'])
    p.device=lambda:None
    p.sd.query_devices=lambda *args:{'default_samplerate':44100}
    class Stream:
        input_overflow=False
        def __init__(self,callback,**kwargs):self.write=callback
        def __enter__(self):
            threading.Thread(target=self.send,daemon=True).start()
        def __exit__(self,*a):pass
        def send(self):
            with wave.open('Phase8/Savannah.wav') as f:
                x=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype('float32')/32768
            for _ in range(2):
                for block in np.array_split(np.pad(x,(22050,88200+(-len(x)-22050)%1764)),(len(x)+110250+1763)//1764):
                    self.write(block[:,None],len(block),None,self)
                    time.sleep(.035)
    p.sd.InputStream=Stream
    p.conversation()
else:
    proc=subprocess.Popen([sys.executable,'-B','-u',__file__,'--child'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    try:
        proc.stdin.write(b'playing\n')
        proc.stdin.flush()
        count=0
        for msg in proc.stdout:
            print(msg,flush=True)
            if msg.startswith(b'~speech'):
                proc.stdin.write(b'idle\n')
                proc.stdin.flush()
            if msg.startswith(b'='):
                assert b'assistant' in msg
                count+=1
                if count==2:break
        assert count==2
        proc.stdin.close()
        assert proc.wait(timeout=6)==0
    finally:
        if proc.poll() is None:proc.kill()
