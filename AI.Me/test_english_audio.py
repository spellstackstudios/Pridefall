from pathlib import Path
import numpy as np, wave,sys,os
os.environ['HF_HUB_OFFLINE']='1'
sys.path.insert(0,'AimeePhotoTest')
import parakeet_worker as p
from onnx_asr.models.nemo import NemoConformerTdt
NemoConformerTdt._features_size=property(lambda self:128)
p.model=p.onnx_asr.load_model("nemo-parakeet-tdt-0.6b-v3",path=str(p.Path("speech-model").resolve()),quantization="int8",providers=["CPUExecutionProvider"])
class Stream:
    def __init__(self,data):
        self.data=data
        self.i=0
    def read(self,n):
        y=self.data[self.i:self.i+n]
        self.i+=n
        return y[:,None],False
for voice in ['Savannah','Imogen','Wyatt']:
    with wave.open('Phase8/'+voice+'.wav') as f:
        x=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype('float32')/32768
        y=np.interp(np.arange(0,len(x),44100/48000),np.arange(len(x)),x)
    a=np.pad(y*.004,(24000,96000))
    a+=np.random.default_rng(25).normal(0,.000035,len(a))
    data=p.collect(Stream(a.astype('float32')),48000)
    assert data is not None
    text=p.transcribe(data,48000)
    print(voice,text,flush=True)
    assert 'assistant' in text.casefold() and 'today' in text.casefold()
import tempfile,subprocess,json
with tempfile.TemporaryDirectory() as folder:
    for prompt in ['Open YouTube.', 'Can you see my screen?', 'Point to the new button.']:
        path=Path(folder)/'voice.wav'
        subprocess.run(['powershell.exe','-NoProfile','-File','AimeePhotoTest/voice.ps1'],
            input=json.dumps(dict(name='Microsoft David Desktop',rate=0,text=prompt,wav=str(path))).encode(),
            creationflags=subprocess.CREATE_NO_WINDOW,check=True)
        with wave.open(str(path)) as f:
            spoken=p.transcribe(np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype('float32')/32768,f.getframerate())
            print('Command',spoken,flush=True)
        if 'YouTube' in prompt:
            from plugins import websites
            assert websites.youtube(spoken)
        if 'screen' in prompt:
            from plugins import screen_context
            assert screen_context.requested(spoken)
assert p.collect(Stream(np.zeros(48000*13,dtype='float32')),48000) is None
print('PASS quiet 48 kHz speech and silence')
