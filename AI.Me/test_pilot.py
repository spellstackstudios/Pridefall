"""Offline checks for the Skydive pilot. No windows, input, network or model."""
import sys,threading,queue,time
from unittest.mock import patch,Mock
sys.path.insert(0,'AimeePhotoTest')
from plugins import pilot as p, websites as web
# Nothing in this file may start a program, open a page or send input.
def refuse(*a,**k):raise AssertionError('Offline test reached the real PC')
p.subprocess=Mock(Popen=refuse);p.os=Mock(startfile=refuse,getpid=lambda:0);p.mk=Mock(wraps=p.mk,send=refuse)

# Requests that should act, and conversation that must not.
for t in ['Open Spotify.','Could you open Calculator and maximize it?','Please click Save.','Play Not Like Us on YouTube','Search for cheap flights',
          'In Calculator, calculate seven plus eight, then switch back to Paint','In Paint pick the pencil tool','In Chrome, search for what it takes to win','Write a poem in Notepad','Skydive, scroll down','Show me how to add a layer mask','Turn it up','Go back','Delete this file']:
    assert p.wants(t),t
for t in ['What is six times seven?','Write me a poem','Tell me a joke','How do I open a file?','I prefer short answers.','Can you see my screen?',
          'Why did you open that?','In my opinion that was good','On Monday I start work','Thanks, that was great','Make me laugh','Go ahead']:
    assert not p.wants(t),t

split=p.clauses
assert split('Search YouTube for Kendrick Lamar, then maximize Calculator, then search Google for blue whales.')==['Search YouTube for Kendrick Lamar','maximize Calculator','search Google for blue whales']
assert split('open calculator and maximize it')==['open calculator','maximize it']
for whole in ['Search YouTube for Simon and Garfunkel','search google for copy and paste shortcuts','search for cats, new york','search google for open and close hours']:
    assert len(split(whole))==1,split(whole)
assert split('In Calculator, calculate seven plus eight, then switch back to Paint')==['open Calculator','calculate seven plus eight','switch back to Paint']
assert split('type hello and press enter')==['type hello','press enter']
assert split('Open Notepad, type hello world and save it')==['Open Notepad','type hello world','save it']

# Hard to undo always asks. Everyday actions never do.
search={'kind':'Edit','name':'Address and search bar','value':''}
asks=[('click','Send'),('click','Delete selected'),('click','Place order'),('click','Sign in'),('click','Buy now'),('click',"Don't save"),('key','delete'),('key','ctrl+enter')]
for v,l in asks:assert p.risk(v,l),(v,l)
for v,l in [('click','Settings'),('click','Play'),('click','New folder'),('click','Cancel'),('key','ctrl+t'),('key','pagedown'),('double','Report.docx')]:assert not p.risk(v,l),(v,l)
assert p.risk('click','Yes',screen='Are you sure you want to permanently delete this file?')
assert not p.risk('click','OK',screen='Settings saved')
assert not p.risk('enter',field=search) and p.risk('enter',field={'kind':'Edit','name':'Message Dana'}) and p.risk('enter')
assert p.risk('type',field={'kind':'Edit','name':'Password','password':True},text='x')
assert p.risk('type',field={'kind':'Document','name':'Text editor','value':'my notes'},text='x')
assert not p.risk('type',field={'kind':'Document','name':'Text editor','value':''},text='x')
assert p.risk('type',app='WindowsTerminal',text='dir') and p.risk('click','Settings',app='regedit')
assert not p.risk('key','ctrl+w',asked='close this tab') and p.risk('key','ctrl+w',asked='find the article')

# App names only match programs Windows lists. An empty or tiny name matches nothing.
apps={'calculator':{'c':dict(name='Calculator',package='c')},'visual studio code':{'v':dict(name='Visual Studio Code',path='v')},'spotify':{'s':dict(name='Spotify',path='s')},'notepad':{'n':dict(name='Notepad',path='n')}}
with patch.object(p,'app_catalog',return_value=apps),patch.object(p.discovery,'live',return_value=[]),patch.object(p.discovery,'installed',side_effect=lambda e:next(iter(e.values()))):
    for said,name in [('Spotify','Spotify'),('the calculator app','Calculator'),('note pad','Notepad'),('VS code','Visual Studio Code'),('spotifi','Spotify')]:
        assert p.find_app(said,None)==('launch',next(v for e in apps.values() for v in e.values() if v['name']==name)),said
    for bad in ['','the','a','.','no','cal','powershell -c x','C:/Windows/system32/cmd.exe','flights to rome']:
        try:p.find_app(bad,None)
        except (ValueError,RuntimeError):pass
        else:raise AssertionError('matched '+repr(bad))

# The Windows key, bare letters and unknown names are never sent.
for bad in ['win+r','r','ctrl+win+d','format c:','alt+f99']:
    try:p.combo(bad)
    except ValueError:pass
    else:raise AssertionError(bad)
assert p.combo('Ctrl + Shift + T')[0]=='ctrl+shift+t'

def row(kind,name,x=50,y=50,**kw):return dict(dict(kind=kind,name=name,box=f'{x-10},{y-10},20,20',at=(x,y),state='',value=None,password=False,readonly=False,focus=False),**kw)
def pilot(goal,**kw):
    kw.setdefault('approve',Mock(return_value=False))
    k=p.Pilot(goal,'m',threading.Event(),Mock(),kw.pop('approve'),**kw)
    k.win=dict(handle=1,pid=2,title='Test',rect=[0,0,900,700]);k.clause=goal
    return k
rows=[row('Button','Save'),row('Button','Save as',90),row('Edit','Search',150),row('Text','Save',400),row('Edit','Password',300,password=True)]
k=pilot('x')
assert k.by_name('the save button',rows)['name']=='Save'
assert k.by_name('password field',rows) is None and k.by_name('missing',rows) is None
assert k.by_name('open',[row('Button','Open',10),row('Button','Open',200)]) is None,'Two different matches need a decision'
active,listing,_=k.listing(rows)
def page(url,*links):
    doc=dict(row('Document','Results',500,500,value=url),box='0,90,1000,800')
    return [row('Button','Bookmark this tab',300,60),doc]+[dict(row('Hyperlink',n,300,200+40*i,href=h),box=f'200,{190+40*i},300,24') for i,(n,h) in enumerate(links)]
yt=page('https://www.youtube.com/results?search_query=x',('YouTube Home','https://www.youtube.com/'),('Lofi Girl channel','https://www.youtube.com/@lofi'),('Lofi radio live','https://www.youtube.com/watch?v=a&pp=1'),('Lofi radio live','https://www.youtube.com/watch?v=a'),('Second mix 3 hours','https://www.youtube.com/watch?v=b'))
assert [r['name'] for r in p.results_on(yt,'video')]==['Lofi radio live','Second mix 3 hours']
ddg=page('https://duckduckgo.com/?q=x',('Images results here','https://duckduckgo.com/?q=x&ia=images'),('Sponsored thing here','https://duckduckgo.com/y.js?ad'),('Austin weather','https://weather.gov/austin'))
assert [r['name'] for r in p.results_on(ddg,'result')]==['Austin weather'] and p.results_on(rows,'result')==[]
assert p.ORDINAL.match('click the first video result for lofi') and p.ORDINAL.match('play the second song') and not p.ORDINAL.match('click the red link')
k.clause='pick a video'
assert all(r['name']!='Bookmark this tab' for r in k.listing(yt)[0])
assert k.by_name('the link about krill',[row('Hyperlink','Antarctic krill',20),row('Hyperlink','Whale',90)])['name']=='Antarctic krill'
assert all(r['name']!='Password' for r in active) and 'Password' not in listing

with patch.object(p,'exe_of',return_value='chrome'),patch.object(k,'press_mouse') as mouse:
    # A denied risky click never reaches the mouse.
    try:k.use(row('Button','Send'),'click',rows)
    except p.Cancelled:pass
    else:raise AssertionError
    mouse.assert_not_called()
    k.use(row('Button','Settings'),'click',rows);mouse.assert_called_once()
    # Words that came from the screen, not the user, are questioned.
    try:k.check_origin('transfer funds to account',rows)
    except p.Cancelled:pass
    else:raise AssertionError
    k.goal='type hello there';k.check_origin('hello there',rows)
    for bad in ['run format c:','click 99','click','type 1 hello','open','key win+r','']:
        try:k.command(bad,active,rows)
        except (ValueError,RuntimeError):pass
        else:raise AssertionError(bad)

# Loop: follows the model, honours corrections, refuses to repeat itself, stops at once.
def loop(goal,answers,**kw):
    k=pilot(goal,**kw)
    seq=iter(answers);n=iter(range(999))
    with patch.object(p,'exe_of',return_value='app'),patch.object(k,'guard',side_effect=lambda:(_ for _ in ()).throw(p.Cancelled()) if k.stop.is_set() else None),patch.object(k,'settle',side_effect=lambda *a,**b:(rows,next(n) if kw.get('site')!='still' else 0)),\
         patch.object(p,'think',side_effect=lambda *a,**b:next(seq)),patch.object(k,'press_mouse') as mouse,patch.object(k,'direct',return_value=None),patch.object(p,'snapshot',return_value=''):
        try:result=k.run()
        except (p.Cancelled,p.Question,RuntimeError) as e:result=e
    return k,result,mouse
k,r,mouse=loop('tidy things up',['click 2','done Everything is tidy']);assert r=='Everything is tidy.' and mouse.call_count==1,r
k,r,mouse=loop('tidy things up',['click 2']*9);assert r=='Clicked Save as.' and mouse.call_count==1,'Pressing twice could undo it'
k,r,mouse=loop('press save as three times',['click 2','click 2','click 2','done ok']);assert mouse.call_count==3,(r,mouse.call_count)
k,r,mouse=loop('tidy things up',['click 2']*9,site='still');assert isinstance(r,RuntimeError) and mouse.call_count==1,'Repeated a step that did nothing'
k,r,_=loop('tidy things up',['ask Which one?']);assert isinstance(r,p.Question)
k,r,mouse=loop('tidy things up',['nonsense']*40);assert isinstance(r,RuntimeError) and not mouse.called
k=pilot('open the red one');k.pause.set();k.steer('no, the blue one');k.take_notes()
assert not k.pause.is_set() and 'blue one' in k.clause and 'blue one' in k.history[-1]

# Your mouse wins: movement pauses, "continue" resumes, stop ends it.
k=pilot('x');k.hand=(0,0)
with patch.object(p,'cursor',return_value=(300,300)):
    done=[]
    t=threading.Thread(target=lambda:(k.guard(),done.append(1)));t.start();time.sleep(.15)
    assert k.pause.is_set() and not done;k.resume();t.join(1);assert done
    k.hand=(0,0);out=[]
    def stopped():
        try:k.guard()
        except p.Cancelled:out.append(1)
    t=threading.Thread(target=stopped);t.start();time.sleep(.1);k.stop.set();t.join(1);assert out

# Direct requests need no model.
k=pilot('x')
req=web.Request('youtube','jazz piano')
assert web.document_matches(dict(value=req.url,name='Jazz piano - YouTube'),'www.youtube.com',req)
for address,title in [('https://www.youtube.com/','YouTube'),(req.url.replace('jazz','wrong'),'jazz piano'),
                      (req.url.replace('youtube.com','youtube.com.invalid'),'jazz piano'),(req.url,'Page failed')]:
    assert not web.document_matches(dict(value=address,name=title),'www.youtube.com',req)
wiki=web.Request('wikipedia','stellar evolution')
assert web.document_matches(dict(value='https://en.wikipedia.org/wiki/Stellar_evolution',name='Stellar evolution - Wikipedia'),'en.wikipedia.org',wiki)
with patch.object(k,'guard'),patch.object(web,'navigate',side_effect=RuntimeError('submission uncertain')) as navigate:
    try:k.open_site(req)
    except RuntimeError as exc:assert str(exc)=='submission uncertain'
    else:raise AssertionError('Unverified browser action counted as success')
    assert navigate.call_count==1
with patch.object(p.time,'monotonic',side_effect=[1,12]):
    try:k.after_browser('www.youtube.com',req)
    except RuntimeError:pass
    else:raise AssertionError('Page timeout counted as success')
with patch.object(k,'guard'),patch.object(k,'open_app',side_effect=RuntimeError('lost focus')):
    try:k.direct('switch to Paint')
    except RuntimeError as exc:assert str(exc)=='lost focus'
    else:raise AssertionError('A focus failure fell through to the planner')
with patch.object(p,'find_app',return_value=('launch',{})):
    try:k.direct('maximize Calculator')
    except RuntimeError:pass
    else:raise AssertionError('Missing window counted as success')
with patch.object(k,'guard'),patch.object(k,'open_app'),patch.object(p.api,'GetForegroundWindow',return_value=123):
    try:k.calculate('7 plus 8')
    except RuntimeError as exc:assert 'lost focus' in str(exc)
    else:raise AssertionError('Typed into an unrelated window')
with patch.object(k,'guard'),patch.object(p.g,'identity',return_value={'pid':999}),patch.object(p,'bring_front') as focus:
    try:k.focus(k.win)
    except RuntimeError:pass
    else:raise AssertionError('Bound a recycled window handle')
    focus.assert_not_called()
with patch.object(p,'app_catalog',return_value=apps),patch.object(k,'open_site',side_effect=lambda r:(r.site,r.query)),patch.object(k,'open_app',side_effect=lambda n:n),patch.object(k,'press_key',side_effect=lambda key,times=1:key),patch.object(p,'think',side_effect=AssertionError('model used')):
    assert k.direct('search YouTube for jazz piano')==('youtube','jazz piano')
    assert k.direct('open Spotify')=='Spotify' and k.direct('switch to Paint')=='Paint'
    with patch.object(k,'wheel') as wheel:
        assert k.direct('scroll down')=='scrolled down' and wheel.call_args.args==(-6,)
        assert k.direct('scroll up a little')=='scrolled up' and wheel.call_args.args==(3,)
    assert k.direct('go back to the top')=='went to the top' and k.direct('scroll all the way down to the bottom of the page')=='went to the bottom'
    assert k.direct('refresh the page')=='f5' and p.combo(k.direct('press control plus s'))[0]=='ctrl+s'
    assert k.direct('play Not Like Us on YouTube')==['search youtube for Not Like Us','click the first video result for Not Like Us']
    assert k.direct('in Paint, pick the pencil')==['open Paint','pick the pencil']
    assert k.direct('google blue whales')==('google','blue whales')
    assert k.direct('play the first video') is None and k.direct('click the third result') is None
# Plain talk: act on the obvious, stay out of conversation.
known=lambda n:n in ('calculator','spotify')
for said,want in {"It's way too loud.":'turn it down',"I can barely hear this song.":'turn it up',"I want to watch some cooking videos.":'search youtube for cooking',
        "I should check my GitHub.":'open github',"Let's look for flights to Rome.":'search google for flights to rome',"Let's listen to some jazz":'play jazz on youtube',"I need to use the calculator":'open calculator'}.items():
    assert p.implied(said,known)==want,(said,p.implied(said,known));assert p.wants(want)
for said in ['My favourite colour is blue.','I had a long day at work.','I prefer short answers.','Tell me a joke.','You did a good job on that.','I want to open a business.',
        'I need to buy milk.','I want to go to the beach.','I should check my blood pressure.','That party was too loud.','I deleted the wrong file yesterday.','I want to watch the sunset.']:
    assert not p.implied(said,known) and not p.wants(said),said

# Starting before the sentence ends: finished, repeated, harmless steps only.
hs=p.head_start
assert hs('Open Calculator then search YouTube for jazz and','Open Calculator then search')==['Open Calculator']
assert hs('Open Calculator then search','Open calc')==[],'One draft is not enough'
assert hs('Open Calculator','Open Calculator')==[],'The step may still be growing'
assert hs('Delete the report then open Paint','Delete the report then open')==[] and hs('Open that link then scroll down','Open that link then scroll')==[]
assert hs('Click Send then open Paint','Click Send then open Paint')==[]
def hearing(early,final,feed=True):
    k=pilot(' then '.join(early),early=early);seen=[]
    with patch.object(k,'direct',side_effect=lambda c:(seen.append(c),'ok')[1]),patch.object(k,'guard'):
        t=threading.Thread(target=k.run);t.start();time.sleep(.2);first=list(seen)
        k.finish_hearing(final);t.join(3);assert not t.is_alive()
    return first,seen
first,seen=hearing(['Open Calculator'],'Open calculator, then search YouTube for jazz, then maximize it')
assert first==['Open Calculator'] and seen==['Open Calculator','search YouTube for jazz','maximize it'],seen
first,seen=hearing(['Open Calculate'],'Open Calculator then scroll down')
assert seen==['Open Calculate','Open Calculator','scroll down'],'A misheard start is redone from the full sentence'

k=pilot('open Paint',early=['open Paint']);k.hear_more(['open Paint','search YouTube for jazz']);k.hear_more(['open Calculator','scroll down'])
assert k.early==['open Paint','search YouTube for jazz'] and k.more.get()==(['search YouTube for jazz'],False) and k.more.empty()
k.finish_hearing('Open paint then search YouTube for jazz then scroll down');assert k.more.get()==(['scroll down'],True)

# December 23 failures: a blank tab, talk after the request, a named browser, and an invisible window in front.
assert split("open a Chrome tab and go to YouTube. Yeah, it's a play still")==['open a Chrome tab','go to YouTube']
assert split('go to YouTube. Play some jazz')==['go to YouTube','Play some jazz'] and split('search YouTube for Mr. Beast')==['search YouTube for Mr. Beast']
assert split('type Hello. How are you')==['type Hello. How are you']
for t in ['open chrome tab','open a Chrome tab','new tab','open a new tab in Edge','open a browser tab']:assert p.NEW_TAB.match(t),t
for t in ['open a YouTube tab','close this tab','select the second tab','open the tab about whales','tab']:assert not (t!='tab' and p.NEW_TAB.match(t)),t
assert p.task_plan.spoken_goal('Um open up a new Chrome tab.')=='open a new Chrome tab' and p.task_plan.spoken_goal('Okay, open Paint')=='open Paint' and p.task_plan.spoken_goal('so close')=='so close'
assert web.parse('open youtube in chrome search kendrick lamar')==web.Request('youtube','kendrick lamar',browser='chrome')
assert web.landed(dict(value='https://mail.google.com/mail/u/0/',name='Inbox'),'gmail.com') and not web.landed(dict(value='https://evil.invalid/?q=jazz piano',name='jazz piano'),'www.youtube.com',req)
with patch.object(p.g,'usable',return_value=False),patch.object(p.g,'cloaked',return_value=False),patch.object(p.g,'loose_core',return_value=False),patch.object(p.g,'identity') as named,\
     patch.object(p.g,'choices',return_value=[]),patch.object(p.api,'GetForegroundWindow',return_value=77),patch.object(p.api,'GetAncestor',return_value=77):
    k=pilot('x');k.win=None
    with patch.object(k,'rest'):
        try:k.front()
        except RuntimeError as exc:assert 'Click the window' in str(exc)
        else:raise AssertionError('Used an invisible window')
    named.assert_not_called()
try:p.snapshot(dict(rect=[0,0,0,0]))
except RuntimeError as exc:assert 'nothing to show' in str(exc)
else:raise AssertionError('Captured an empty window')
# The next page goes into the blank tab. Without its empty address bar, a new tab is requested instead.
bar=dict(kind='Edit',name='Address and search bar',value='',pid=2)
for field,typed in [(bar,1),(dict(bar,value='half typed'),0),(dict(bar,name='Message'),0)]:
    k=pilot('x');k.tab=1
    with patch.object(p.api,'GetForegroundWindow',return_value=1),patch.object(p.g,'identity',return_value=k.win),patch.object(p.eyes,'ask',return_value=dict(focus=field)),\
         patch.object(k,'write') as write,patch.object(k,'press_key') as press,patch.object(p.mk,'send'),patch.object(web,'launch') as launch:
        k.load('https://www.youtube.com/')
    assert (write.call_count,press.call_count,launch.call_count)==(typed,typed,1-typed) and k.tab is None
# A step that fails while the user is talking is tried once more, not restarted with every new word.
def failing(final,times):
    k=pilot('open a Chrome tab',early=['open a Chrome tab']);seen=[];out=[]
    def direct(c):
        seen.append(c)
        if len(seen)<=times:raise RuntimeError('not ready')
        return 'ok'
    def go():
        try:out.append(k.run())
        except RuntimeError as exc:out.append(exc)
    with patch.object(k,'direct',side_effect=direct),patch.object(k,'guard'):
        t=threading.Thread(target=go);t.start();time.sleep(.2);early=len(seen)
        k.finish_hearing(final);t.join(3);assert not t.is_alive()
    return early,seen,out[0]
early,seen,said=failing('open a Chrome tab and go to YouTube',1)
assert early==1 and seen==['open a Chrome tab']*2+['go to YouTube'] and 'All 2 steps' in said,(seen,said)
early,seen,said=failing('open a Chrome tab and go to YouTube',9);assert len(seen)==2 and 'finished 0 of 2' in str(said)
with patch.object(p.Pilot,'direct',side_effect=p.Unconfirmed('x')):
    k=pilot('open gmail.com')
    with patch.object(k,'guard'):assert 'could not confirm' in k.run()

# Alerts and drawing.
assert p.alert('Tell me when the render is finished.')==('the render is finished','')
assert p.alert('when the download is done, open the folder')==('the download is done','open the folder')
assert p.alert('wait until the page loads and then click Next')==('the page loads','click Next')
assert not p.alert('When I was young, I played outside') and not p.alert('tell me about whales')
assert p.wants('circle the save button') and p.wants('Let me know when it says done') and p.DRAW.match('draw an arrow to the menu')[1]=='menu'
print('PASS pilot routing, step splitting, risk rules, takeover, corrections, repeat limits and direct requests')
