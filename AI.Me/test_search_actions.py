from plugins import websites as web,task_engine as engine,task_plan as plan,guide
from pathlib import Path
import ctypes
ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
import time,threading,subprocess,tempfile
for phrase in ['Go to the YouTube tab it just opened and search Kendrick Lamar.',
               'Search Kendrick Lamar','Search YouTube for Kendrick Lamar',
               'Open YouTube and search for Kendrick Lamar',
               'Go to the tab you just opened and search Kendrick Lamar',
               'Search for Kendrick Lamar on YouTube']:
    assert web.parse(phrase,'youtube').url=='https://www.youtube.com/results?search_query=Kendrick+Lamar',phrase
assert not web.parse('Do not search for Kendrick Lamar','youtube')
assert not web.parse('Search here for Kendrick Lamar','youtube')
assert not web.parse('Search Kendrick Lamar')
assert web.parse('Search GitHub for C++ & C#','youtube').url=='https://github.com/search?q=C%2B%2B+%26+C%23'
for site in web.SITES:
    assert web.parse('search '+site+' for test').site==site
assert plan.direct_step('Please scroll down.')=='A key PageDown'
print('PASS explicit, compound, context, encoded query and 12 site routes',flush=True)
with tempfile.TemporaryDirectory() as td:
    path=Path(td)/'test.ps1'
    script=Path('Phase5/fixture.ps1').read_text().replace("'Notes'","'Search'").replace('$e.Width=200',"""if($i -eq 0){$e.Add_KeyDown({if($_.Key -eq 'Return'){$f.Title='Submitted '+$this.Text}})}
 $e.Width=200""")
    path.write_text(script)
    proc=subprocess.Popen(['powershell.exe','-NoProfile','-File',str(path),'440'],creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        time.sleep(1.8)
        win=next(w for w in guide.choices() if w['pid']==proc.pid)
        stop=threading.Event()
        try:engine.search_window(win,'No submission',stop,lambda *a:False)
        except engine.Cancelled:pass
        else:raise AssertionError('Search was not cancelled')
        print(engine.search_window(win,'Kendrick Lamar',stop,lambda *a:True))
        time.sleep(.3)
        assert guide.identity(win['handle'])['title']=='Submitted Kendrick Lamar'
        print('PASS confirmed app search and submit')
    finally:
        if proc.poll() is None:proc.terminate()
        proc.wait()
