import os,sys,json,time,winsound
from pathlib import Path
import numpy as np
import sounddevice as sd
import onnx_asr

def device():
    config=Path(__file__).with_name("microphone.json")
    import os
    if "AIME_TEST_INPUT" in os.environ:data=json.loads(os.environ["AIME_TEST_INPUT"])
    elif config.exists():data=json.loads(config.read_text(encoding="utf8"))
    else:return None
    if not data["id"]:return None
    name=data["name"].casefold()
    devices=sd.query_devices()
    for host in ("Windows WASAPI","MME"):
        match=[i for i,d in enumerate(devices) if d["max_input_channels"] and
               sd.query_hostapis(d["hostapi"])["name"]==host and
               (d["name"].casefold()==name or (host=="MME" and name.startswith(d["name"].casefold())))]
        if len(match)==1:return match[0]
    raise RuntimeError("Microphone unavailable or ambiguous. Choose Microphone in AI.Me.")

import threading as _threading
_line=_threading.Lock()
def say(text):
    """One whole line at a time. Live drafts are written from a second thread."""
    with _line:
        sys.stdout.write(text+"\n")
        sys.stdout.flush()

class Drafts:
    """Transcribe while the user is still speaking. One decode at a time, on its own thread."""
    def __init__(self,rate):
        import threading
        self.rate,self.thread,self.last,self.shown=rate,None,(0,''),''
        self.done=threading.Event()

    def busy(self):
        return bool(self.thread and self.thread.is_alive())

    def start(self,frames):
        import threading
        if self.busy():return
        count,samples=len(frames),np.concatenate(frames)
        def work():
            try:text=transcribe(samples,self.rate).replace("\n"," ").strip()
            except Exception:return      # The final pass reports real problems.
            self.last=(count,text)
            if text and text!=self.shown and not self.done.is_set():
                self.shown=text
                say("~partial "+text)
        self.thread=threading.Thread(target=work,daemon=True)
        self.thread.start()

    def final(self,voiced):
        """Reuse a draft that already covers everything said, else None."""
        self.done.set()
        if self.thread:self.thread.join()
        return self.last[1] if self.last[0]>=voiced+4 else None

def collect(stream,rate,playing=None,drafts=None):
    """40 ms blocks, 400 ms of lead-in, and a pause allowance for English dictation."""
    from collections import deque
    lead=deque(maxlen=10)
    noise=deque(maxlen=50)
    recent=deque(maxlen=6)
    tail=deque(maxlen=50)   # The last two seconds of levels, to learn how loud the room is now.
    frames=[]
    quiet=0
    lost=0
    voiced=drafted=0
    threshold=.00045
    for n in range(25*60):
        block,overflow=stream.read(rate//25)
        lost+=int(overflow)
        if lost>=3:
            raise RuntimeError("Audio dropped out. Close other recording apps and retry.")
        x=block[:,0].copy()
        x-=x.mean()
        level=float(np.std(x))
        if not frames:
            lead.append(x)
            noise.append(level)
            if len(noise)>=6:
                floor=float(np.percentile(noise,20))
                threshold=max(.00011,min(.006,floor*2.6))
            # Require stronger sustained input over speaker bleed.
            trigger=max(.012,threshold*2) if playing is not None and playing.is_set() else threshold
            recent.append(level>trigger)
            if sum(recent)>=3:
                frames.extend(lead)
                if playing is not None:say("~speech")
        else:
            frames.append(x)
            hush=threshold*.68
            if playing is not None:
                # A video or fan that started since the room was measured must not keep the sentence open.
                tail.append(level)
                if len(tail)>=20:hush=max(hush,min(.012,1.5*float(np.percentile(tail,15))))
            quiet=quiet+1 if level<hush else 0
            if drafts:
                if not quiet:voiced=len(frames)
                # About once a second while talking, and once as soon as a pause begins.
                pause=quiet>=5 and drafts.last[0]<voiced+4 and drafted<voiced+4
                if not drafts.busy() and (pause or not quiet and 20<=len(frames)-drafted and len(frames)<500):
                    drafted=len(frames)
                    drafts.start(frames)
            if quiet>=(16 if playing is not None else 38):break
            if playing is not None and len(frames)>=25*25:break     # Never listen to one turn for more than 25 seconds.
        if playing is None and n%10==9:
            say("~"+("Speech detected" if frames else "Speak now")+" · level "+str(min(100,round(level*1800))))
        if not frames and n>=300:return None
    if drafts:drafts.voiced=voiced
    return np.concatenate(frames) if frames else None


def conversation(controls=None):
    import threading,os,queue
    playing,stopped=controls or (threading.Event(),threading.Event())
    def control():
        for line in sys.stdin:
            if line.strip()=="playing":playing.set()
            else:playing.clear()
        os._exit(0)  # The companion went away.
    if controls is None:threading.Thread(target=control,daemon=True).start()
    index=device()
    rate=int(sd.query_devices(index,"input")["default_samplerate"])
    # Keep input buffered while the previous utterance is decoded.
    blocks=queue.Queue(maxsize=125)
    def receive(data,count,timing,status):
        try:blocks.put_nowait((data.copy(),bool(status.input_overflow)))
        except queue.Full:pass
    class Buffer:
        def read(self,n):
            for _ in range(40):
                if stopped.is_set():raise InterruptedError()
                try:return blocks.get(timeout=.1)
                except queue.Empty:pass
            raise RuntimeError("Microphone timed out.")
    stream=Buffer()
    with sd.InputStream(device=index,samplerate=rate,channels=1,dtype="float32",
                        blocksize=rate//25,callback=receive):
        while not stopped.is_set():
            say("~ready")
            drafts=Drafts(rate)
            samples=collect(stream,rate,playing,drafts)
            if samples is None:continue
            say("~decoding")
            text=drafts.final(drafts.voiced)
            say("="+(transcribe(samples,rate) if text is None else text).replace("\n"," "))


def record():
    index=device()
    rate=int(sd.query_devices(index,"input")["default_samplerate"])
    # Keep the notification out of the speech detector's input buffer.
    winsound.MessageBeep(winsound.MB_ICONASTERISK)
    time.sleep(.23)
    with sd.InputStream(device=index,samplerate=rate,channels=1,dtype="float32",blocksize=rate//25) as stream:
        print("~Listening now",flush=True)
        samples=collect(stream,rate)
    if samples is None:return ""
    print("~Transcribing locally…",flush=True)
    return transcribe(samples,rate)


def transcribe(samples,rate):
    # Use Parakeet's band-limited rate converter. Direct subsampling aliases
    # 8–24 kHz energy into consonants on 48 kHz Windows inputs.
    x=np.asarray(samples,dtype=np.float32)
    if not x.size:return ""
    x=x-x.mean()
    peak=float(np.max(abs(x)))
    if peak<1e-6:return ""
    x*=min(40.,.85/peak)
    if rate in (88200,96000,192000):
        x=x[:len(x)//2*2].reshape(-1,2).mean(axis=1)
        rate//=2
        if rate==96000:
            x=x[:len(x)//2*2].reshape(-1,2).mean(axis=1)
            rate//=2
    opts={"language":"en"} if key.startswith(("whisper","canary")) else {}
    if key.startswith("whisper") and len(x)>rate*29:
        return " ".join(model.recognize(part,sample_rate=rate,**opts)
                        for part in np.array_split(x,int(np.ceil(len(x)/(rate*29)))))
    return model.recognize(x,sample_rate=rate,**opts)

key=os.environ.get("AIME_ASR","parakeet")
def load():
    root=Path(__file__).resolve().parents[1]
    if key=="parakeet":
        folder=root/"speech-model"
        # The cached v3 export lacks config.json. Scope the feature override to this worker.
        from onnx_asr.models.nemo import NemoConformerTdt
        NemoConformerTdt._features_size=property(lambda self:128)
        kind="nemo-parakeet-tdt-0.6b-v3"
    else:
        folder=root/"speech-models"/key
        kind="whisper" if key.startswith("whisper") else ("nemo-conformer-aed" if key.startswith("canary") else "nemo-parakeet-tdt-0.6b-v2")
        if not (folder/"source.json").exists():raise RuntimeError("Local model files missing for "+key)
    return onnx_asr.load_model(kind,path=str(folder),quantization="int8",providers=["CPUExecutionProvider"])

def resident():
    """Load once. Opening an input requires a separate explicit command."""
    import threading,queue
    commands=queue.Queue()
    def read():
        current=None
        for line in sys.stdin:
            command=line.strip()
            if command=='stream':
                current=(threading.Event(),threading.Event())
                commands.put((command,current))
            elif command in ('playing','idle','pause'):
                if current:
                    if command=='pause':current[1].set()
                    elif command=='playing':current[0].set()
                    else:current[0].clear()
            else:commands.put((command,None))
        os._exit(0)
    threading.Thread(target=read,daemon=True).start()
    print('~loaded',flush=True)
    while True:
        command,controls=commands.get()
        try:
            if command=='stream':
                if not controls[1].is_set():conversation(controls)
            elif command=='listen':print('='+record().replace('\n',' '),flush=True)
            elif command=='ping':print('~loaded',flush=True)
        except InterruptedError:pass
        except Exception as exc:print('!'+str(exc).replace('\n',' '),flush=True)
        finally:
            if controls:say('~closed')

if __name__=="__main__":
    try:
        model=load()
    except Exception as exc:
        print("!"+str(exc),flush=True)
        raise
    if "--resident" in sys.argv:resident()
    if "--conversation" in sys.argv:
        try:conversation()
        except Exception as exc:print("!"+str(exc),flush=True)
        sys.exit()
    for cmd in sys.stdin:
        try:
            if cmd.strip()=="listen":print("="+record().replace("\n"," "),flush=True)
            elif cmd.strip()=="check":
                index=device()
                rate=int(sd.query_devices(index,"input")["default_samplerate"])
                with sd.InputStream(device=index,samplerate=rate,channels=1,dtype="float32") as stream:
                    block,overflow=stream.read(rate//4)
                    print("Device",index,rate,len(block),overflow,flush=True)
            elif cmd.strip()=="sample":
                import io,subprocess,base64,wave
                script="""Add-Type -AssemblyName System.Speech
$v=New-Object System.Speech.Synthesis.SpeechSynthesizer
$b=New-Object System.IO.MemoryStream
$v.SetOutputToWaveStream($b)
$v.Speak('Can you see my screen and tell me which button I should click?')
$v.SetOutputToNull()
[Convert]::ToBase64String($b.ToArray())"""
                data=subprocess.check_output(["powershell.exe","-NoProfile","-Command",script],creationflags=subprocess.CREATE_NO_WINDOW)
                with wave.open(io.BytesIO(base64.b64decode(data))) as wav:
                    audio=np.frombuffer(wav.readframes(wav.getnframes()),dtype="<i2").astype("float32")/32768
                    start=time.monotonic()
                    print(transcribe(audio,wav.getframerate()),round(time.monotonic()-start,2),flush=True)
        except Exception as exc: print("!"+str(exc).replace("\n"," "),flush=True)

