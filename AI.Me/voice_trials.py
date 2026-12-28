"""Local audio fixtures. Physical mode only captures short speaker tests in memory."""
import sys,json,os,subprocess,tempfile,time,threading,wave,re
from pathlib import Path

PHRASES=[
    "Search YouTube for Kendrick Lamar, then maximize Calculator, then search Google for blue whales.",
    "Switch to Paint and pick the pencil tool, then search Wikipedia for stellar evolution, then restore Calculator.",
    "In Calculator, calculate seven plus eight, then search Bing for nebula pictures, then switch back to Paint.",
    "Search Google for blue whales, then search for the same thing on Duck Duck Go, then maximize Paint.",
    "Restore Paint, then switch to Calculator, then search YouTube for jazz piano.",
]
def normalize(text):
    s=re.sub(r'[^a-z0-9+]+',' ',text.lower()).strip()
    for old,new in [('you tube','youtube'),('duck duck go','duckduckgo'),('duckduck go','duckduckgo'),('duck duckgo','duckduckgo'),
                    ('7','seven'),('8','eight'),('+',' plus ')]:
        s=s.replace(old,new)
    return ' '.join(s.split())

def run(physical,ids):
    os.environ['HF_HUB_OFFLINE']='1'
    sys.path.insert(0,'AimeePhotoTest')
    import parakeet_worker as p,numpy as np
    p.model=p.load()
    for n,i in enumerate(ids):
        if n and os.environ.get('AIME_TRIAL_GATE') and sys.stdin.readline().strip()!='next':
            return
        prompt=PHRASES[i]
        with tempfile.TemporaryDirectory() as temp:
            wav=str(Path(temp)/'phrase.wav')
            name='Microsoft '+('David' if i%2==0 else 'Zira')+' Desktop'
            subprocess.run(['powershell.exe','-NoProfile','-File','AimeePhotoTest/voice.ps1'],
                input=json.dumps(dict(name=name,rate=0,text=prompt,wav=wav)).encode(),
                creationflags=subprocess.CREATE_NO_WINDOW,check=True)
            with wave.open(wav) as f:
                rate=f.getframerate()
                x=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype('float32')/32768
            duration=len(x)/rate
            if physical:
                index=p.device()
                assert index is not None and 'snowball' in p.sd.query_devices(index)['name'].lower()
                rate=int(p.sd.query_devices(index)['default_samplerate'])
                print('Speaker to mic trial',i,flush=True)
                x=p.sd.rec(int((duration+2.7)*rate),samplerate=rate,channels=1,device=index,dtype='float32')
                time.sleep(.65)
                p.winsound.PlaySound(wav,p.winsound.SND_FILENAME)
                p.sd.wait()
                x=x[:,0]
            else:
                x=np.pad(x,(rate//2,rate*2))
            class Blocks:
                pos=0
                def read(self,n):
                    start=self.pos
                    self.pos+=n
                    return np.pad(x[start:self.pos],(0,max(0,min(n,self.pos-len(x)))))[:,None],False
            samples=p.collect(Blocks(),rate,threading.Event())
            start=time.monotonic()
            text=p.transcribe(samples,rate) if samples is not None else ''
            ok=normalize(text)==normalize(prompt)
            print(json.dumps(dict(trial=i,audio=round(duration,2),decode=round(time.monotonic()-start,3),
                text=text if ok or not physical else '[no exact match]',ok=ok)),flush=True)

if __name__=='__main__':
    if sys.argv[1:2]==['--routing']:
        for arg in sys.argv[2:]:
            print(json.dumps(dict(trial=int(arg),text=PHRASES[int(arg)],ok=True,source='text only')))
        raise SystemExit()
    if sys.argv[1:2] not in (['--speaker-mic'],['--wav']):raise SystemExit('Choose --wav or --speaker-mic')
    run(sys.argv[1]=='--speaker-mic',[int(a) for a in sys.argv[2:]] or range(len(PHRASES)))
