"""Offline regression checks. Uses synthetic input and hidden Tk windows."""
import json, struct, tempfile, time, tkinter as tk, sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent/'AimeePhotoTest'))
import client as m, motion, face_overlay, mic_control, desk
from plugins import providers,local,humanoit

for f in [*Path('plugins').rglob('*.py'),*Path('AimeePhotoTest').glob('*.py')]:
    compile(f.read_bytes(),str(f),'exec')
assert humanoit.SOURCE.joinpath('LICENSE').is_file()
with tempfile.TemporaryDirectory() as folder:
    p=Path(folder)/'test.glb'
    for external in [False,True]:
        raw=json.dumps(dict(meshes=[dict(primitives=[dict(targets=[{}])])],skins=[{}],
                            images=[dict(uri='https://invalid.example/img')] if external else [])).encode()
        raw+=b' '*(-len(raw)%4)
        p.write_bytes(struct.pack('<4sIII4s',b'glTF',2,len(raw)+20,len(raw),b'JSON')+raw)
        try:
            info=humanoit.inspect(p)
            assert not external and info['morph_targets']==1
        except ValueError:assert external

with patch.object(local,'tags',return_value=['pretend']),patch.object(local,'request',return_value={'remote_host':'example'}):
    try:local.check(local.STANDARD,'pretend')
    except RuntimeError:pass
    else:raise AssertionError('remote accepted')
print('PASS syntax, remote guard, GLB metadata and external asset rejection')
root=tk.Tk()
root.withdraw()
fail=[]
root.report_callback_exception=lambda *a:fail.append(a)
audio=m.ReplyAudio()
mic=mic_control.Mic(root,audio)
with patch('tkinter.Toplevel.deiconify',lambda *a:None), patch.object(providers,'start',return_value=[providers.VISION]):
    show,hide=face_overlay.overlay(root,root.destroy,tk.StringVar(value='Mute'),lambda:None,on_exit=root.destroy,mic=mic)
    mic.pop.withdraw()
    mic.show=show
    replies=[]
    mic.reply=replies.append
    c=mic.features
    d=c.desk=desk.Desk(mic)
    mic.poll()
    def pump(ready):
        deadline=time.monotonic()+15
        while not ready() and time.monotonic()<deadline and not fail:
            root.update()
            time.sleep(.02)
        assert not fail,fail
        assert ready(),(mic.mode,replies)
    with patch.object(providers,'ask',return_value='first response'):
        d.entry.insert(0,'remember mango')
        d.submit()
        pump(lambda:len(replies)==1)
    assert c.history[0]['content']=='remember mango'
    c.face.set('orb')
    root.update()
    with patch.object(providers,'ask',return_value='mango') as ask:
        c.live=True
        mic.live_question('which fruit?')
        pump(lambda:len(replies)==2)
        c.end_live()
        assert ask.call_args.args[3][0]['content']=='remember mango'
    c.face.set('portrait')
    assert c.history[-1]['content']=='mango'
    asked=[]
    with patch.object(providers,'ask',side_effect=lambda *a:asked.append(1) or 'discard this'):
        d.entry.insert(0,'cancel')
        d.submit()
        d.stop()
        pump(lambda:asked)
        # The app's own loop may take the late answer before this one sees it. Either way it must be dropped.
        until=time.monotonic()+.4
        pump(lambda:time.monotonic()>until)
        assert len(replies)==2
    for x in range(6):c.commit(str(x),'ok')
    assert len(c.history)==8
    d.clear()
    assert not c.history and 'mango' not in d.log.get('1.0','end')
    root.update()
    assert not fail,fail
root.destroy()
print('PASS hidden overlay, typed chat, live turn, face switch, cancellation and clear')

