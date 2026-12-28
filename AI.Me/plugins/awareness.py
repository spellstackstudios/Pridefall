"""Phase 4. Local frame changes, guidance and reviewed reactive tasks."""
import threading
import time

from PIL import Image, ImageChops
import plugin_manager as pm
from plugins import guide as g, task_engine as engine, window_image


class FrameGate:
    """Port of Freefall FrameGate.swift. Keep the last reported baseline."""
    def __init__(self):
        self.last = None
        self.size = None

    def feed(self, frame):
        grid = frame.resize((256, 160), Image.Resampling.NEAREST).convert('L')
        w, h = frame.size
        if self.last is None or self.size != frame.size:
            self.last, self.size = grid, frame.size
            return (0, 0, w, h)
        diff = ImageChops.difference(grid, self.last).point([0]*7 + [255]*249)
        box = diff.getbbox()
        if box:
            self.last = grid
            x, y, r, b = box
            return x*w//256, y*h//160, (r*w+255)//256, (b*h+159)//160

    def sample(self, win):
        g.valid(win)
        x, y, r, b = win['rect']
        if not pm.enabled('screen_vision') or g.api.IsIconic(win['handle']):
            raise RuntimeError('Restore the window and enable Screen Vision.')
        if not 0 < (r-x)*(b-y) <= 24000000:
            raise RuntimeError('Resize this window before watching.')
        frame = window_image.capture(win, region=False)
        g.valid(win)
        return self.feed(frame) if frame else None


def fingerprint(row):
    return tuple(row.get(k) for k in ('rid','id','kind','name','box','op','state'))


def describe(rows):
    return {(r['rid'], r['kind'], r['name']): r['state'] or r['op'] for r in rows}


def changes(before, after):
    updates = []
    for key, value in after.items():
        if before.get(key) != value:
            updates.append((key[2] or key[1])[:45] + ' · ' + value)
    for key in before.keys() - after.keys():
        updates.append((key[2] or key[1])[:45] + ' removed')
    return '   /   '.join(updates[:5])


def watch(win, goal, model, stop, emit):
    """Read-only. Only visible accessibility labels are eligible for guidance."""
    gate = FrameGate()
    prior = labels = last_point = previous_rect = None
    target = None
    refresh = pulse = 0
    count = 0
    while not stop.is_set():
        now = engine.bound(win)
        box = gate.sample(now)
        if box or now['rect'] != previous_rect or time.monotonic() >= refresh:
            previous_rect = now['rect']
            rows = [r for r in engine.observe(now, stop)['items'] if g.visible(now, r)]
            if stop.is_set():
                return
            count += 1
            current = describe(rows)
            changed = []
            if prior is None:
                emit('log', 'Watching A  /  ' + str(len(rows)) + ' visible controls')
            elif current != prior:
                emit('log', changes(prior, current))
                changed = [r for r in rows if prior.get((r['rid'],r['kind'],r['name'])) != (r['state'] or r['op'])]
            prior = current
            signature = [(r['kind'], r['name']) for r in rows]
            if signature != labels:
                labels = signature
                target = None
                if last_point:
                    emit('point', None)
                    last_point = None
                if goal and rows:
                    emit('status', 'Watching A  /  locating ' + goal[:70])
                    try:
                        target = g.locate(model, goal, rows)
                    except RuntimeError as err:
                        emit('log', str(err)[:150])
                    if stop.is_set():
                        return
                    # Inference may be slow. Re-observe before painting a marker.
                    refresh = 0
                    continue
            row = rows[target] if target is not None else None
            point = fingerprint(row) if row else None
            if point != last_point or (row and time.monotonic() >= pulse):
                emit('point', (now, row, 'Find') if row else None)
                last_point = point
                pulse = time.monotonic() + 4
            if not goal and len(changed) == 1:
                emit('point', (now, changed[0], 'Changed'))
            detail = ('Pointing to ' + row['name'][:55] if row else
                      'Looking for a match' if goal else f'{len(rows)} visible controls')
            if box:
                detail += f'  ·  changed area {box[2]-box[0]} × {box[3]-box[1]}'
            emit('status', f'Watching A  /  {count} scans  /  ' + detail)
            refresh = time.monotonic() + 2
        stop.wait(.4)


class Auto(engine.Run):
    """Resolve each approved step against current UI. Never retry an input."""
    def resolve(self, win, step):
        gate = FrameGate()
        deadline = time.monotonic() + 25
        refresh = 0
        while True:
            self.guard()
            if time.monotonic() >= deadline:
                raise RuntimeError('Timed out waiting for ' + step.label)
            if gate.sample(win) or time.monotonic() >= refresh:
                snap = engine.observe(win, self.stop)
                row = engine.match(snap['items'], step)
                if row and g.visible(win, row):
                    if step.verb == 'wait':
                        return snap, row
                    self.guard()
                    ready = threading.Event()
                    self.emit('preview', (win, row, step.verb, ready))
                    if not ready.wait(3):
                        raise RuntimeError('Visual preview unavailable.')
                    if self.stop.wait(.75):
                        raise engine.Cancelled()
                    self.guard()
                    fresh = engine.observe(win, self.stop)
                    updated = engine.match(fresh['items'], step)
                    if (not updated or not g.visible(win, updated)
                            or fingerprint(updated) != fingerprint(row)):
                        raise RuntimeError('Control changed during preview. Review again.')
                    return fresh, updated
                self.emit('status', 'Waiting for ' + step.label + ' in ' + step.slot + '…')
                refresh = time.monotonic() + 2
            if self.stop.wait(.35):
                raise engine.Cancelled()

    def satisfied(self, step, row):
        return (step.verb, row['state']) in {
            ('select', 'selected'), ('expand', 'Expanded'), ('collapse', 'Collapsed')
        }

