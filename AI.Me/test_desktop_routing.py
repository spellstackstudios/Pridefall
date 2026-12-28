"""Desktop entry points and resolver tests. No app is launched."""
from unittest.mock import patch
import sys, threading, tkinter as tk
sys.path.insert(0,'AimeePhotoTest')
from plugins import discovery as d, task_plan as plan, providers
import client as m,desk,mic_control,face_overlay
from tasks import Tasks

assert [str(s) for s in plan.named_window_steps('Open Calculator and maximize it',{'A':'Calculator'})]==['A focus','A maximize']
assert [str(s) for s in plan.named_window_steps('Maximize Paint and then minimize Calculator',{'A':'Paint','B':'Calculator'})]==['A maximize','B minimize']
assert plan.named_window_steps('Open Calculator and change something',{'A':'Calculator'}) is None

def window(n):
    return dict(handle=n,pid=n,title='Workspace '+str(n),rect=[0,0,200,200])
one,two=window(1),window(2)
catalog={'calculator':{'example_123456789abcd!app':dict(name='Calculator',package='Example_123456789abcd!App')}}
with patch.object(d,'inventory',return_value=catalog),patch.object(d,'live',return_value=[
        (one,r'C:\Apps\Panel.exe',''),(two,r'C:\Apps\Panel.exe','')]):
    def resolve(text):return d.discover(text,threading.Event())
    assert resolve('Open Calculator and focus Workspace 2')['B'][1]==two
    assert resolve('In Workspace 1, fill Notes with Calculator')=={'A':('Workspace 1',one)}
    for goal in ['Open Panel','Open NoSuchThing','Open C:\\Apps\\Panel.exe']:
        try:resolve(goal)
        except ValueError:continue
        raise AssertionError(goal)
root=tk.Tk()
root.withdraw()
try:
    mic=mic_control.Mic(root,m.ReplyAudio())
    with patch.object(providers,'start',return_value=[providers.VISION]),patch('tkinter.Toplevel.deiconify',lambda *a:None):
        show,hide=face_overlay.overlay(root,root.destroy,tk.StringVar(value='Mute'),lambda:None,on_exit=root.destroy,mic=mic)
        mic.show=show
        mic.reply=lambda a:None
        panel=mic.features.desk=desk.Desk(mic)
        with patch.object(Tasks,'desktop') as discover:
            panel.entry.insert(0,'Desktop task: open Calculator')
            panel.submit()
            assert panel.tasks.goal.get()=='open Calculator' and discover.call_count==1
            assert mic.guide_phrase('Desktop task, open Paint')
            assert panel.tasks.goal.get()=='open Paint' and discover.call_count==2
            assert mic.guide_phrase('New task, open Paint') and discover.call_count==2
            # Plain requests in Chat or by Mic run live. They never open the reviewed planner.
            with patch.object(panel,'fly') as fly,patch('os.startfile',side_effect=AssertionError('opened a page')):
                panel.entry.insert(0,'open chrome tab')
                panel.submit()
                fly.assert_called_once_with('open chrome tab')
                assert mic.guide_phrase('Um, open a Chrome tab and go to YouTube.')
                assert fly.call_args.args==('open a Chrome tab and go to YouTube',) and discover.call_count==2
    print('PASS typed and voice routing, multi-app, duplicate, literal text and path rejection')
finally:
    root.destroy()
