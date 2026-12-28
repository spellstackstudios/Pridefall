"""No live windows or network. Check routing, stops, identity and voice defaults."""
import sys,threading,tempfile
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,'AimeePhotoTest')
import client
from plugins import memory,zonos,workflow as wf
from voice_trials import PHRASES
for phrase in PHRASES:
    assert len(wf.parse(phrase))==3
assert wf.parse('Search YouTube for Simon and Garfunkel') is None
assert wf.parse('Open Calculator then maximize it') is None
assert wf.parse('Search Google for birds then send a message') is None
assert wf.parse('Do not search Google for birds then maximize Paint') is None
assert wf.parse('In Calculator, calculate 7 + 8, then switch back to Paint')[0].label=='7 + 8'
assert wf.parse('Search Google for blue whales. Then search for the same thing on Duck DuckGo.')[1].request==wf.web.Request('duckduckgo','blue whales')
actions=wf.parse('Search Google for A then search Bing for B')
for abort in (True,False):
    stop=threading.Event()
    def fake(*args):
        if abort:stop.set()
        return 'Submitted search. Could not verify.'
    seq=wf.Sequence(actions,'',stop,Mock(),Mock())
    with patch.object(wf.web,'navigate',side_effect=fake) as navigate:
        try:seq.run()
        except (RuntimeError,wf.engine.Cancelled):pass
        else:raise AssertionError('Continued after an incomplete step')
        assert navigate.call_count==1 and not seq.completed
seq=wf.Sequence(wf.parse(PHRASES[0]),'',threading.Event(),Mock(),lambda *a:False)
with patch.object(wf.discovery,'named_targets',return_value={'A':('Calculator',dict(title='Calculator',package='test'))}),patch.object(wf.web,'navigate') as nav:
    try:seq.run()
    except wf.engine.Cancelled:pass
    else:raise AssertionError('Ran after denial')
    nav.assert_not_called()
with tempfile.TemporaryDirectory() as td:
    memory.DB=Path(td)/'temp.db'
    sakura,witch=zonos.DEFAULTS
    assert client.speech_options()==(sakura,0)
    with patch.object(zonos,'voices',return_value={witch:Path('voice')}):
        assert client.speech_options()==(witch,0)
    memory.configure(voice=witch,rate=1)
    assert client.speech_options()==(witch,1)
    memory.configure(voice='')
    assert client.speech_options()==('',1)
print('PASS workflow parsing, cancellation, incomplete results, review denial and Sakura/Morgana settings')
