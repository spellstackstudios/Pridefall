import time, wave, winsound
import look
from pathlib import Path
import numpy as np
from PIL import Image,ImageTk
track = None

def analyse(path):
    with wave.open(str(path)) as wav:
        rate=wav.getframerate()
        assert wav.getsampwidth()==2
        x=np.frombuffer(wav.readframes(wav.getnframes()),dtype="<i2").astype(float)
        x=x.reshape(-1,wav.getnchannels()).mean(axis=1)
    step=rate//30
    blocks=np.pad(x,(0,step-len(x)%step)).reshape(-1,step)
    rms=np.sqrt(np.mean(blocks**2,axis=1))
    level=np.convolve(rms,[.08,.22,.4,.22,.08],"same")/max(1,np.percentile(rms,94))
    spec=np.abs(np.fft.rfft(blocks*np.hanning(step)))
    centroid=spec@np.fft.rfftfreq(step,1/rate)/(spec.sum(axis=1)+1)
    result=[]
    for i,(v,hz) in enumerate(zip(level,centroid)):
        mouth=int(np.digitize(v,[.075,.25,.56,.92]))
        if v>.16 and hz<480: mouth=5
        if v>.08 and hz>3000: mouth=6
        if v<.045 and i and level[i-1]>.085: mouth=7
        mood=2 if max(level[max(0,i-4):i+2])>1.05 else (1 if i%108 in range(34,76) else 0)
        blink=(i+36)%104
        if blink<5: mood=4 if 1<=blink<=3 else 3
        if result:
            prev=result[-1][1]
            if mouth in (5,6) and (i==0 or abs(centroid[i-1]-hz)>480):
                mouth=1
            if mouth<=4 and prev<=4:
                mouth=max(prev-1,min(prev+1,mouth))
        result.append((mood,mouth))
    return result

def stop():
    global track
    track=None
    winsound.PlaySound(None,0)

def play(path,owner,token):
    global track
    poses=analyse(path)
    with owner.lock:
        if owner.token is not token: return
        winsound.PlaySound(str(path),winsound.SND_FILENAME|winsound.SND_ASYNC)
        track=(time.monotonic(),poses)
    while owner.token is token and track and time.monotonic()-track[0]<len(poses)/30+.16:
        time.sleep(.015)
    if owner.token is token: stop()

def digital(img):
    """Mint phosphor display, with softer texture over the eyes and lips."""
    from PIL import ImageFilter
    gray=img.convert("L")
    def level(src):
        return np.asarray(src,dtype=np.float32)/255
    y,x=np.indices((img.height,img.width))
    lum=level(gray)
    bloom=level(gray.filter(ImageFilter.GaussianBlur(3)))
    detail=lum-level(gray.filter(ImageFilter.GaussianBlur(1.1)))
    v=np.clip(.90*lum+.10*bloom+detail*.65,0,1)
    face=np.exp(-((x-107)/55)**4-((y-112)/57)**4)
    dots=((x+2*((y//4)%2))%4==0)&(y%4==0)
    strength=(1-.66*face)
    v*=1-strength*(.21*(y%4==2)+.08)
    v+=strength*dots*(.16+.25*bloom)
    v=np.clip(v,0,1)
    colors=np.array([[2,12,19],[4,64,63],[12,157,121],[92,236,177],[194,255,230]])
    result=Image.fromarray(np.stack([np.interp(v,[0,.22,.49,.77,1],c)
                                    for c in colors.T],axis=-1).astype("uint8"))
    result.putalpha(img.getchannel("A"))
    return result

import math,zlib
pref=Path(__file__).with_name("face.txt")
# The portrait is personal and is not part of the installer. Without it the sphere is used.
PORTRAIT=Path(__file__).with_name("portrait.dat").is_file()
def preference():
    if not PORTRAIT:return "orb"
    try: return "orb" if pref.read_text().strip()=="orb" else "portrait"
    except OSError: return "portrait"
def select(key):
    pref.write_text(key)

def animate(root,canvas,talking):
    portrait=canvas
    orb_start=time.monotonic()
    def sphere():
        orb_time = (time.monotonic() - orb_start) * 1.2
        speaking = talking()
        portrait.delete("all")
        ink = "#79edbd" if look.now['theme']=='Midnight mint' else look.color(look.MINT)
        size, n = int(portrait.cget("height"))-4, 32
        step = size / n
        left = max(0, (portrait.winfo_width() - size) / 2)
        lx, ly = math.cos(orb_time * .7), math.sin(orb_time * .5)
        amp = 1.0 if speaking else .35
        for y in range(n):
            for x in range(n):
                dx, dy = (x - n / 2 + .5) / (n / 2), (y - n / 2 + .5) / (n / 2)
                r = math.hypot(dx * .88, dy * 1.02)
                if r > 1: continue
                z = math.sqrt(1 - r * r)
                sh = max(0, .15 + .55 * (dx * lx + dy * ly) + .7 * z) * (.55 + .45 * amp) + .12 * math.sin(x * 1.7 + y * 1.3 + orb_time * 3) * amp
                rad = step * .5 * min(1, max(0, sh))
                if rad > .3:
                    cx, cy = left + (x + .5) * step, (y + .5) * step
                    portrait.create_oval(cx - rad, cy - rad, cx + rad, cy + rad, fill=ink, outline="")

    source={}
    def frame(pose):
        if not source:
            raw=zlib.decompress(Path(__file__).with_name("portrait.dat").read_bytes())
            a=np.frombuffer(raw,dtype=np.uint8).reshape(4,7,214,214,4)
            source["frames"]=a
        i,j=pose
        k={0:0,1:1,2:0,3:2,4:3}[i]
        j=j%7
        a=source["frames"]
        return digital(Image.fromarray(a[k,j]^a[0,0] if k or j else a[0,0]))
    imgs={}
    item=None
    size=0
    def tick():
        nonlocal size,item
        if canvas.face.get()=="orb" or not PORTRAIT:
            item=None
            # With animations off, the sphere only moves while it speaks.
            still=(canvas.cget('height'),canvas.winfo_width(),look.now['theme'])
            if look.now['motion'] or talking() or getattr(canvas,'still',None)!=still:
                sphere()
                canvas.still=None if look.now['motion'] or talking() else still
            root.after(40 if talking() else 85,tick)
            return
        if item is None:
            canvas.delete("all")
            item=canvas.create_image(150,107)
            size=0
        t=time.monotonic()
        active=track
        i=int((t-active[0])*30) if active else -1
        pose=active[1][i] if active and 0<=i<len(active[1]) else (0,0)
        side=int(canvas.cget("height"))
        if size!=side:
            size=side
            imgs.clear()
            canvas.coords(item,int(canvas.cget("width"))//2,size//2)
        if pose not in imgs:
            img=frame(pose).resize((size,size),Image.Resampling.LANCZOS)
            img.putalpha(img.getchannel("A").point(lambda a:255 if a>=128 else 0))
            imgs[pose]=ImageTk.PhotoImage(img)
        canvas.itemconfigure(item,image=imgs[pose])
        root.after(25 if active else 60,tick)
    tick()





