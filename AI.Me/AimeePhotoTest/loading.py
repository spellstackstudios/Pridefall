"""What is still loading at startup, how far along it is, and when Skydive may start."""
import json,time

LABELS=dict(speech='speech recognition',ollama='the language model',voice='the voice',apps='the screen reader')
USUAL=dict(speech=25.,ollama=15.,voice=20.,apps=6.)     # Seconds, until this PC has a record of its own.
NEEDED=('speech','ollama')      # These can lock Skydive again later, for example after another model is chosen.
LIMIT=150
FAILED=dict(speech='Speech recognition did not load. Skydive opens, but it cannot hear you. Try Test dictation.',
            ollama='The language model did not load. Check that Ollama is running, then press Refresh.',
            voice='The voice did not load. Replies are shown as text or use the Windows voice.',
            apps='The screen reader was slow to start. The first request may take longer.')

def usual(path):
    """How long each part took last time, for a bar that moves at the right speed."""
    try:last=json.loads(path.read_text(encoding='utf8'))
    except (OSError,ValueError):last={}
    times=dict(USUAL)
    for key in times:
        value=last.get(key) if isinstance(last,dict) else None
        if isinstance(value,(int,float)) and 0<value<LIMIT:times[key]=max(2.,value*1.15)
    return times

class Loading:
    """probes: one function per part that returns 'loading', 'ready' or 'failed'."""
    def __init__(self,probes,times=None,clock=time.monotonic):
        self.probes,self.times,self.clock=probes,times or USUAL,clock
        self.since={k:clock() for k in probes}
        self.state=dict.fromkeys(probes,'loading')
        self.first=True
        self.shown=0.

    def update(self):
        now=self.clock()
        for key,probe in self.probes.items():
            if not self.first and key not in NEEDED:continue
            state=probe()
            if state=='loading' and self.state[key]!='loading' and not self.first:
                self.since[key]=now
                self.shown=0.
            if state=='loading' and now-self.since[key]>LIMIT:state='failed'
            self.state[key]=state
        if self.first and not self.locked:self.first=False
        return self

    @property
    def waiting(self):
        return [k for k,s in self.state.items() if s=='loading']

    @property
    def locked(self):
        return bool(self.waiting)

    @property
    def fraction(self):
        """Weighted by the time each part usually takes. Never moves back, never says done too early."""
        if not self.locked:return 1.
        parts=self.probes if self.first else self.waiting
        done=total=0.
        for key in parts:
            t=self.times.get(key,10.)
            x=(self.clock()-self.since[key])/t
            done+=t*(1 if self.state[key]!='loading' else .9*x if x<1 else .97-.07/x)
            total+=t
        self.shown=max(self.shown,min(.98,done/total))
        return self.shown

    @property
    def text(self):
        if self.locked:
            names=[LABELS[k] for k in self.waiting]
            return 'Loading '+(', '.join(names[:-1])+' and '+names[-1] if len(names)>1 else names[0])+f'…  {self.fraction:.0%}'
        broken=[k for k in self.probes if self.state[k]=='failed']
        return FAILED[broken[0]] if broken else 'Everything is loaded. Skydive is ready.'

    @property
    def broken(self):
        return any(s=='failed' for s in self.state.values())
