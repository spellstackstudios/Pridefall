"""Speak five sequences to Parakeet locally. Inspect Pilot's plans without any UI input."""
import json,subprocess,threading
from unittest.mock import Mock,patch
from plugins import pilot,websites
from voice_trials import normalize,PHRASES

def check():
    child=subprocess.run(['.aime-speech/Scripts/python.exe','-B','-u','-X','utf8','voice_trials.py','--wav'],
        check=True,stdout=subprocess.PIPE,encoding='utf8',creationflags=subprocess.CREATE_NO_WINDOW,timeout=200)
    rows=[json.loads(s) for s in child.stdout.splitlines() if s.startswith('{')]
    assert [r['trial'] for r in rows]==list(range(len(PHRASES)))
    expected=[[('youtube','kendrick lamar'),('google','blue whales')],[('wikipedia','stellar evolution')],
              [('bing','nebula pictures')],[('google','blue whales'),('duckduckgo','blue whales')],[('youtube','jazz piano')]]
    for i,row in enumerate(rows):
        assert row['ok'],row
        goal=row['text']
        assert pilot.wants(goal)
        with patch.object(pilot,'cursor',return_value=(0,0)):
            task=pilot.Pilot(goal,'',threading.Event(),Mock(),Mock())
        sent=[]
        def record(clause):
            req=websites.parse(clause,task.site)
            if req:
                sent.append((req.site,normalize(req.query)))
                task.site=req.site
            return clause
        with patch.object(task,'direct',side_effect=record) as calls,patch.object(task,'rest'),patch.object(task,'guard'):
            result=task.run()
        assert calls.call_count==[3,4,4,3,3][i],result
        assert sent==expected[i],(sent,row)
        print('PASS',i,row['decode'],[c.args[0] for c in calls.call_args_list],flush=True)
if __name__=='__main__':check()
