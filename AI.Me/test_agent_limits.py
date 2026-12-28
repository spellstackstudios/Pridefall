"""No desktop actions. Verify agent limits, scope and cancellation."""
from unittest.mock import patch
from plugins import autopilot as a, task_plan as p
from plugins import task_engine as e
from plugins import guide as g
win=dict(handle=3,pid=1,title='Example')
events=[]
def new():
    events.clear()
    return a.Agent('Check Example',{'A':win},'model',lambda k,v:events.append((k,v)),lambda *_:False)

with patch.object(e,'bound',return_value=win),patch.object(g.api,'IsIconic',return_value=False), \
     patch.object(e,'observe',return_value={'items':[]}),patch.object(g,'bridge') as bridge, \
     patch.object(e.Run,'perform',side_effect=AssertionError('Unexpected action')) as perform:
    for invalid in ['A close','A key Tab','B check Example','A launch','A check Example\nA check Example']:
        with patch.object(p,'draft',return_value=invalid):
            agent=new()
            agent.execute()
            assert events[-1][0]=='stopped' and agent.complete==0
    with patch.object(p,'draft',side_effect=ValueError('bad')) as draft:
        agent=new()
        agent.execute()
        assert draft.call_count==3 and events[-1][0]=='stopped'
    agent=new()
    def cancel(*args,**kwargs):
        agent.stop.set()
        return 'A maximize'
    with patch.object(p,'draft',side_effect=cancel):
        agent.execute()
        assert events[-1][0]=='stopped'
    bridge.assert_not_called()
    perform.assert_not_called()
agent=new()
for line in ['B click New','A fill Text = test','A click New\nA click New']:
    try:agent.allow_button(line)
    except ValueError:continue
    raise AssertionError(line)
row=dict(kind='Button',name='New',rid='abc',op='invoke',box='1,1,3,3')
agent.allow_button('A click New')
agent.button=a.awareness.fingerprint(row)
step=p.Step('A','click','New')
assert agent.needs_confirmation(step,dict(row,rid='other'))
assert not agent.needs_confirmation(step,row)
assert agent.needs_confirmation(step,row)
print('PASS scope, invalid plans, generation cancellation, click identity and one-use grant')
