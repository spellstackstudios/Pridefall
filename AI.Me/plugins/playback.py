"""Playing, pausing and jumping in the video or song that is on, through Windows media sessions.

Nothing here clicks or types. A request is sent once, then the player is asked where it is.
"""
import re, time

N=dict(a=1,an=1,one=1,two=2,three=3,four=4,five=5,six=6,seven=7,eight=8,nine=9,ten=10,eleven=11,twelve=12,thirteen=13,fourteen=14,fifteen=15,sixteen=16,seventeen=17,eighteen=18,nineteen=19,twenty=20,thirty=30,forty=40,fifty=50,sixty=60,ninety=90)
W='|'.join(sorted(N,key=len,reverse=True))
NUM=rf'(?:\d+(?:\.\d+)?|(?:twenty|thirty|forty|fifty)[- ](?:one|two|three|four|five|six|seven|eight|nine)|half an?|{W})'
UNIT=r'(?:hours?|hrs?|minutes?|mins?|seconds?|secs?)'
CLOCK=r'\d{1,2}:\d{2}(?::\d{2})?'
SPAN=rf'(?:{CLOCK}|{NUM}[ -]?{UNIT}(?:(?:,? and |,? ){NUM}[ -]?{UNIT})*(?: and a half)?)'
THIS = r'(?:the |this |that |my )?(?:video|movie|song|episode|show|clip|film|track|podcast)'
ABS = re.compile(rf'(?:(?:go|skip|jump|seek|fast forward|take me|scrub)(?: (?:it|{THIS}))?|(?:start|play) (?:it|{THIS})|(?:move|put) {THIS}|put it)(?: ahead| forward| back)?'
                 rf' ?(?:to|at|from|into)? ?(?:the )?({SPAN})(?: (?:mark|point|in|into(?: (?:it|{THIS}))?|of {THIS}))?(?: (?:in|on|of) {THIS})?$', re.I)
BACK = re.compile(rf'(?:(?:go|skip|jump|move|scrub|take (?:it|me)) back(?:wards?)?|rewind|back up|back)(?: (?:it|{THIS}))?(?: (?:by|about))? ?({SPAN})(?: (?:in|on) {THIS})?$', re.I)
FORWARD = re.compile(rf'(?:(?:go|skip|jump|move|scrub) (?:ahead|forward)|fast[- ]?forward|skip|forward)(?: (?:it|{THIS}))?(?: (?:by|about))? ?({SPAN})(?: (?:in|on|of) {THIS})?$', re.I)
START = re.compile(rf'(?:(?:start|play) (?:it|{THIS}) (?:over|again|from the (?:start|beginning))|restart {THIS}|(?:go|skip|jump) (?:back )?to the (?:start|beginning) of {THIS})', re.I)
SOUND = r'(?:music|song|video|track|movie|show|episode|podcast|clip|film)'
STATE = re.compile(rf'(play|resume|unpause|pause|stop)(?: (?:it|(?:(?:the|this|that|my) )?{SOUND}))?', re.I)


def number(s):
    s = s.strip()
    if s.startswith('half'):
        return .5
    return float(s) if re.fullmatch(r'[\d.]+', s) else sum(N[p] for p in re.split(r'[- ]', s))


def seconds(s):
    if ':' in s:
        total = 0
        for part in s.split(':'):
            total = total * 60 + int(part)
        return total
    total, unit = 0, 1
    for n, u in re.findall(rf'({NUM})[ -]?({UNIT})', s):
        unit = dict(h=3600, m=60, s=1)[u[0]]
        total += number(n) * unit
    return round(total + (unit / 2 if s.endswith('and a half') else 0))


def jump(clause):
    """('to', seconds), ('by', seconds) or None."""
    low = ' '.join(clause.casefold().split()).strip(' .!?')
    if START.fullmatch(low):
        return 'to', 0
    m = BACK.fullmatch(low)
    if m:
        return 'by', -seconds(m[1])
    m = FORWARD.fullmatch(low)
    if m:
        return 'by', seconds(m[1])
    m = ABS.fullmatch(low)
    if m and re.search(r'\b(?:to|at|from|into|in|mark|point)\b', low):
        return 'to', seconds(m[1])
    return None


def state(clause):
    """'play' or 'pause' for what is on now. "Stop" and "play" need a thing, "pause" does not."""
    m = STATE.fullmatch(' '.join(clause.casefold().split()).strip(' .!?'))
    if not m or m[1].casefold() == 'stop' and not re.search(SOUND, m[0], re.I):
        return ''
    return 'pause' if m[1].casefold() in ('pause', 'stop') else 'play'


def wanted(clause):
    return bool(jump(clause) or state(clause))


def clock_only(clause):
    """"Go to 10:30" could be a calendar. It only means a video when one is in front."""
    return bool(re.search(r'\d:\d\d', clause)) and not re.search(SOUND, clause, re.I)


def listing(ask):
    reply = ask(dict(action='list'))
    if reply.get('error'):
        raise RuntimeError(reply['error'])
    return reply.get('sessions') or []


def in_front(ask, title):
    return any(len(s['title']) > 2 and s['title'].casefold() in title.casefold() for s in listing(ask))


_last = []      # The player that was last paused or started from here.


def spoken(total):
    total = max(0, round(total))
    h, m, s = total // 3600, total % 3600 // 60, total % 60
    parts = [f'{n} {word}' + ('' if n == 1 else 's') for n, word in ((h, 'hour'), (m, 'minute'), (s, 'second')) if n]
    return ' '.join(parts) or 'the beginning'


def now(s):
    """Where the player is at this moment. Players report a position only now and then."""
    at = s['position'] + (s['age'] * (s['rate'] or 1) if s['status'] == 'Playing' else 0)
    return min(at, s['end']) if s['end'] > 0 else at


def choose(sessions, title='', browser=''):
    """The player the user means: the one in the window in front, else the only one there is."""
    front = title.casefold()
    named = [s for s in sessions if len(s['title']) > 2 and s['title'].casefold() in front]
    if len(named) == 1:
        return named[0]
    if browser and re.search(r' - youtube\b', front) and not named and any(browser in s['app'].casefold() for s in sessions):
        raise RuntimeError('The video in front has not started, and something else is playing. Press play on it first.')
    playing = [s for s in named or sessions if s['status'] == 'Playing']
    if len(playing) == 1:
        return playing[0]
    if len(sessions) == 1:
        return sessions[0]
    raise RuntimeError('More than one thing is playing. Click the window you mean and ask again.' if sessions else 'Nothing is playing right now.')


def same(ask, chosen):
    """A fresh reading of the chosen player, or None."""
    rows = [s for s in listing(ask) if (s['app'], s['title']) == (chosen['app'], chosen['title'])]
    return rows[0] if len(rows) == 1 else None


def send(ask, chosen, action, **more):
    reply = ask(dict(more, action=action, app=chosen['app'], title=chosen['title']))
    if reply.get('error'):
        raise RuntimeError(reply['error'])
    return reply.get('ok')


def settle(ask, chosen, good, rest, most=1.8):
    end = time.monotonic() + most
    while True:
        rest(.15)
        fresh = same(ask, chosen)
        if fresh and good(fresh):
            return fresh, True
        if time.monotonic() > end:
            return fresh, False


def set_state(ask, want, title, browser, rest):
    """A sentence, or None when no player reports to Windows."""
    sessions = listing(ask)
    if not sessions:
        return None
    playing = [s for s in sessions if s['status'] == 'Playing']
    front = [s for s in sessions if len(s['title']) > 2 and s['title'].casefold() in title.casefold()]
    if want == 'pause':
        # Whatever is making the sound, even when it is not in front.
        s = next((s for s in front if s in playing), None) or (playing[0] if len(playing) == 1 else None) or next((s for s in playing if s.get('current')), None)
        if not playing:
            s = (front or sessions)[0]
    else:
        s = (front[0] if len(front) == 1 else None) or next((s for s in sessions if [s['app'], s['title']] == _last), None) or \
            (sessions[0] if len(sessions) == 1 else None) or next((s for s in sessions if s.get('current')), None)
    if s is None:
        raise RuntimeError('More than one thing can play. Click the window you mean and ask again.')
    _last[:] = [s['app'], s['title']]
    goal = 'Playing' if want == 'play' else 'Paused'
    if s['status'] == goal:
        return 'it was already ' + goal.casefold()
    send(ask, s, want)
    _, done = settle(ask, s, lambda f: f['status'] == goal, rest)
    if not done:
        raise RuntimeError('I asked the player to ' + want + ', but it did not.')
    return goal.casefold() + (' ' + s['title'][:60] if want == 'play' and s['title'] else '')


def move(ask, how, amount, title, browser, rest):
    """Jump once, then say where the player really is."""
    s = choose(listing(ask), title, browser)
    if not s['seekable'] or s['end'] <= 1:
        raise RuntimeError('This player does not let me jump. It may be live.')
    if how == 'to' and amount > s['end']:
        raise RuntimeError('It is only ' + spoken(s['end']) + ' long.')
    target = max(0, min(s['end'] - 1, amount if how == 'to' else now(s) + amount))
    before = now(s)
    if send(ask, s, 'seek', to=target) is False:
        raise RuntimeError('The player would not jump. It is still at ' + spoken(before) + '.')
    near = max(.8, min(3.5, abs(target - before) / 2))
    fresh, done = settle(ask, s, lambda f: abs(now(f) - target) <= near, rest)
    if not done:
        raise RuntimeError('I asked the player to go to ' + spoken(target) + (', but it still shows ' + spoken(now(fresh)) if fresh else ', but could not check it') + '.')
    return 'you are at ' + spoken(target)
