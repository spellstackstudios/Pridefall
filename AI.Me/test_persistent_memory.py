from pathlib import Path
import tempfile,sys,subprocess
from plugins import memory,websites
if len(sys.argv)>1:
    memory.DB=Path(sys.argv[1])
    assert websites.current(object())=='youtube'
    assert websites.parse('Search Kendrick Lamar',websites.current(None)).site=='youtube'
    assert 'Nightjar' in memory.with_notes('What was my project name?')
    print('PASS restart and old context')
    sys.exit()
with tempfile.TemporaryDirectory() as td:
    memory.DB=Path(td)/'test.db'
    memory.remember('I like short answers.')
    memory.log('Chat','My project name is Nightjar.','Got it.')
    memory.log('Browser','Open YouTube','Requested','youtube')
    memory.log('Browser','Open Google','Could not open')
    with memory.connect() as db:db.execute('UPDATE activity SET updated=1')
    subprocess.run([sys.executable,'-B',__file__,str(memory.DB)],check=True)
    memory.configure(enabled=0)
    memory.log('Chat','secret test','hello')
    assert not websites.current(None) and len(memory.history())==3
    assert memory.with_notes('project name')=='project name'
    memory.configure(enabled=1)
    assert websites.current(None)=='youtube'
    memory.log('Control','Fill Body with hidden text','Done')
    assert not memory.history('hidden text')
    memory.log('Chat','My password is hidden','hidden')
    assert not memory.history('hidden')
    for n in range(103):memory.log('Task',str(n),'Started')
    assert len(memory.history())==100 and len(memory.history(before=memory.history()[-1]['id']))==8
    sys.path.insert(0,'AimeePhotoTest')
    from types import SimpleNamespace
    from unittest.mock import patch
    import tkinter as tk,preferences,client
    root=tk.Tk()
    root.withdraw()
    with patch.object(client,'installed_voices',return_value=[]):
        pane=preferences.Preferences(SimpleNamespace(w=root,c=SimpleNamespace(),mic=SimpleNamespace(audio=client.ReplyAudio(),mode='idle')))
        pane.filter.insert(0,'YouTube')
        pane.load_history()
        assert len(pane.rows)==1
        pane.events.selection_set(0)
        pane.drop_event()
        assert websites.current(None)==''
        memory.forget('all')
        assert not memory.history() and not memory.entries('notes')
    root.destroy()
    print('PASS memory pause, redaction, history pagination, search, forget and clear')
