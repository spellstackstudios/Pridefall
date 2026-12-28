"""Bounded mixed browser and desktop requests. Only user clauses become actions."""
from dataclasses import dataclass
import re
from plugins import discovery, desktop_agent, guide, memory, task_engine as engine, task_plan as plan, websites as web

SPLIT=r'(?:[,.!?]?\s+(?:and\s+)?then[,\s]+|[.;]\s+(?=(?:search|switch|restore|maximize|minimize|in|open|focus|find|go to)\b))'
APP=r'[\w][\w .-]{0,55}'
DIGITS='Zero One Two Three Four Five Six Seven Eight Nine'.split()

@dataclass(frozen=True)
class Action:
    app:str=''
    verb:str=''
    label:str=''
    request:web.Request=None
    def __str__(self):
        if self.request:
            return self.request.site+'  /  '+(self.request.query or 'focus tab')
        return self.app+'  /  '+self.verb+' '+self.label

def parse(text,site=''):
    goal=plan.spoken_goal(text)
    parts=re.split(SPLIT,goal,flags=re.I)
    if len(parts)<2:return None
    if not 2<=len(parts)<=8 or len(goal)>1400:raise ValueError('Use up to eight short steps.')
    actions=[]
    last_query=''
    current=''
    for raw in parts:
        part=plan.spoken_goal(raw)
        part=re.sub(r'^switch back to ','switch to ',part,flags=re.I)
        part=re.sub(r'^(?:switch to|open|focus) (.+?) (?:and )?(?:then )?(pick|select|choose|click|calculate) ',r'in \1, \2 ',part,flags=re.I)
        req=web.parse(part,site)
        if req:
            query=req.query
            if query.casefold() in ('the same thing','that','it','the same','the same query'):
                if not last_query:raise ValueError('Name the first search before repeating it.')
                query=last_query
            if len(query)>500 or re.search(r'\b(?:and|then)\s+(?:open|search|click|switch|play|send|maximize|minimize|restore)\b',query,re.I):
                raise ValueError('Separate each action with “then”.')
            site=req.site
            if query:last_query=query
            actions.append(Action(request=web.Request(site,query,req.fresh)))
            current=''
            continue
        window=re.fullmatch(r'(open|launch|start|focus|switch to|bring up|maximize|minimize|restore) (?:the )?('+APP+')',part,re.I)
        if window:
            verb,name=window.groups()
            if name.casefold() not in ('it','that window','this window'):current=discovery.key(name)
            if not current or re.search(r'\b(?:and|then)\b',current):return None
            actions.append(Action(current,verb.lower() if verb.lower() in ('maximize','minimize','restore') else 'focus'))
            continue
        named=re.fullmatch(r'(?:in|using|on) (?:the )?('+APP+r'?)[, ]+((?:click|pick|select|choose|check|uncheck|calculate)\b.+)',part,re.I)
        if named:
            current=discovery.key(named[1])
            part=plan.spoken_goal(named[2])
        if not current:return None
        control=re.fullmatch(r'(click|select|check|uncheck) (?:on )?(?:the )?(.+?)(?: tool| button| checkbox| tab)?',part,re.I)
        if control and len(control[2])<=100:
            actions.append(Action(current,control[1].lower(),control[2]))
            continue
        calc=re.fullmatch(r'calculate (.+?)\s*(plus|minus|\+|-)\s*(.+)',part,re.I)
        if current=='calculator' and calc:
            numbers={v.lower():str(i) for i,v in enumerate(DIGITS)}
            a,b=(numbers.get(v.lower(),v) for v in (calc[1],calc[3]))
            if re.fullmatch(r'[0-9]{1,4}',a) and re.fullmatch(r'[0-9]{1,4}',b):
                actions.append(Action(current,'calculate',a+(' + ' if calc[2].lower() in ('plus','+') else ' - ')+b))
                continue
        return None
    # Keep established desktop planner for plain arrangements.
    if not any(a.request or a.label for a in actions):return None
    if len({a.app for a in actions if a.app})>4:raise ValueError('Name up to four applications.')
    return actions

class Sequence(engine.Run):
    def __init__(self,actions,model,stop,emit,approve,remembered=None):
        self._session({},model,emit,approve)
        self.actions=actions
        self.stop=stop
        self.browser=remembered
        self.identities={}
        self.completed=[]

    def needs_confirmation(self,step,row):
        return True

    def satisfied(self,step,row):
        return step.verb=='select' and row.get('state')=='selected'

    def bind(self):
        apps=list(dict.fromkeys(a.app for a in self.actions if a.app))
        if not apps:return
        choices=discovery.named_targets(apps,self.stop)
        for name,target in choices.values():
            key=discovery.key(name)
            if key not in apps or key in self.wins:raise ValueError('Name each application exactly.')
            self.wins[key]=target
            if 'handle' in target:
                identity=discovery.window_identity(target)
                if not identity[0]:raise RuntimeError('Cannot identify '+name)
                self.identities[key]=identity
        if set(apps)!=set(self.wins):raise ValueError('Could not identify every application. Check the names.')
        review='\n'.join(str(i)+'. '+str(a) for i,a in enumerate(self.actions,1))
        for key,w in self.wins.items():
            review+='\n\n'+key+'  /  '+w['title']+'\n'+(self.identities[key][0] if key in self.identities else 'Open '+(w.get('package') or w['exe']))
        if not self.approve({'title':'Review sequence'},review,self.stop):raise engine.Cancelled()

    def checked(self,name):
        self.guard()
        win=self.wins[name]
        if 'handle' not in win:
            win=self.wins[name]=desktop_agent.start_app(win,self.stop)
            self.identities[name]=discovery.window_identity(win)
        win=engine.bound(win)
        if not self.identities[name][0] or discovery.window_identity(win)!=self.identities[name]:
            raise RuntimeError('Application changed. Review again.')
        return win

    def calculate(self,name,label):
        a,op,b=label.split()
        expected=int(a)+int(b) if op=='+' else int(a)-int(b)
        keys=['Clear',*[DIGITS[int(n)] for n in a],'Plus' if op=='+' else 'Minus',
              *[DIGITS[int(n)] for n in b],'Equals']
        for key in keys:
            self.checked(name)
            self.perform(plan.Step(name,'click',key))
        for _ in range(12):
            rows=engine.observe(self.checked(name),self.stop)['items']
            if any(r['name'].replace(',','').replace('−','-')=='Display is '+str(expected) for r in rows):
                return label+' = '+str(expected)
            if self.stop.wait(.08):raise engine.Cancelled()
        raise RuntimeError('Calculator result could not be verified.')

    def desktop(self,a):
        win=self.checked(a.app)
        if a.verb in plan.WINDOWS:return self.perform(plan.Step(a.app,a.verb))
        if guide.api.GetForegroundWindow()!=win['handle'] or guide.api.IsIconic(win['handle']):
            self.perform(plan.Step(a.app,'focus'))
        self.checked(a.app)
        if a.verb=='calculate':return self.calculate(a.app,a.label)
        return self.perform(plan.Step(a.app,a.verb,a.label))

    def browse(self,req):
        result=web.navigate(req,self.browser,self.stop)
        self.guard()
        if not result.startswith('Verified' if req.query else 'Focused'):
            raise RuntimeError(result)
        active=guide.identity(guide.api.GetForegroundWindow())
        self.browser=(active['handle'],active['pid'])
        memory.log('Browser',str(Action(request=req)),result,req.site)
        return result

    def run(self):
        if self.started:raise RuntimeError('Request already started.')
        self.started=True
        self.guard()
        self.bind()
        for i,a in enumerate(self.actions,1):
            self.guard()
            self.emit('progress',f'{i}/{len(self.actions)}  ·  {a}')
            try:
                result=self.browse(a.request) if a.request else self.desktop(a)
            except engine.Cancelled:raise
            except Exception as exc:raise RuntimeError(f'Stopped at {i}/{len(self.actions)}  ·  {a}  ·  {exc}') from exc
            self.completed.append(result)
            if not a.request:memory.log('Control',str(a),result)
        self.guard()
        return f'Completed {len(self.completed)} steps. '+self.completed[-1]
