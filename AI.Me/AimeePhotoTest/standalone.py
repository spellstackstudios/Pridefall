"""Pridefall local companion entry point."""
import argparse, json, tkinter as tk, sys, time, queue
started=time.monotonic()
import client as m
import neural_mic
from face_overlay import overlay

def main():
    import ctypes as ct
    # Keep Tk markers in the same physical pixels as UI Automation.
    try: ct.windll.user32.SetProcessDpiAwarenessContext(ct.c_void_p(-4))
    except AttributeError: pass
    from launch_session import Session
    try:
        session=Session()
    except OSError as exc:
        ct.windll.user32.MessageBoxW(None,str(exc),'AI.Me launch',0x30)
        return
    # The previous build used a timed delay. Keep our session handle until
    # shutdown, including private Ollama cleanup, has finished.
    try:
        run_session(session,warm=True)
    finally:
        from plugins import local
        try:local.stop()
        finally:session.close()


def run_session(session,warm=False):
    m.args=argparse.Namespace(headless=False)
    root=tk.Tk()
    root.withdraw()
    import look
    try:look.load()
    except Exception:pass      # An unreadable settings file must not stop the app.
    # Preload weights only. No microphone is opened by the warm-up.
    if warm:neural_mic.preload()
    audio=m.ReplyAudio()
    enabled="--text" not in sys.argv
    try:
        prefs=json.loads(m.PREF.read_text(encoding="utf8"))
    except (OSError,ValueError):
        prefs={}
    voice=prefs.get("voice","af_heart")
    muted=voice=="Mute"
    if muted: voice=prefs.get("previous","af_heart")
    if voice not in m.VOICES or voice=="Mute": voice="Windows"
    label=tk.StringVar(value="Unmute" if muted else "Mute")
    def toggle():
        nonlocal muted
        muted=not muted
        label.set("Unmute" if muted else "Mute")
        if muted: audio.stop()
    from mic_control import Mic
    mic=Mic(root,audio)
    closing=False
    def quit_now():
        nonlocal closing
        if closing:return
        closing=True
        try:
            mic.shutdown_keys()
            desk=mic.features.desk
            if desk and desk.flight:desk.flight.stop()
            if desk and desk.tasks:desk.tasks.stop()
            if desk and desk.guide:desk.guide.cancel()
            mic.features.wake.pause()
            mic.features.listener.stop()
            mic.features.view.stop()
            if mic.mode=='listen':m.stop()
            neural_mic.close()
            audio.stop()
            audio.cool()
        finally:
            root.destroy()
    show,hide=overlay(root,quit_now,label,toggle,lambda:audio.token is not None,
                      portrait_on=enabled,on_exit=quit_now,mic=mic)
    def reply(text):
        if mic.mode!="idle":
            mic.pending=text
            return
        if not muted: audio.play(text,voice)
        show("reply",text)
    def stream_reply(feed):
        if muted or mic.mode!="idle":return False
        audio.play(feed,voice)
        return True
    mic.stream_reply=stream_reply
    sky="--skydive" in sys.argv
    def poll():
        nonlocal sky
        if session.requested():
            quit_now()
            return
        root.after(100,poll)
        if getattr(session,'skydive',lambda:False)():
            sky=True
            mic.features.desk.open()        # Shows the loading bar while there is something to wait for.
        if sky and not mic.features.desk.locked():
            sky=False
            mic.features.desk.fly()
    mic.start(show,reply)
    from desk import Desk
    mic.features.desk=Desk(mic)
    if warm:
        if not muted:audio.warm()
        from plugins import providers
        import threading
        from loading import Loading,usual
        from plugins import pilot
        pilot.warm()
        def speech():
            if neural_mic.selected()=='windows':return 'ready'
            state=neural_mic.status()
            return 'ready' if state=='Speech ready' else 'loading' if state.startswith('Loading') else 'failed'
        def said():
            if muted or audio.voice_status in ('Voice ready','Windows voice'):return 'ready'
            return 'failed' if audio.voice_status=='Voice unavailable' else 'loading'
        mic.loading=Loading(dict(speech=speech,voice=said,apps=lambda:pilot.warmed,
            ollama=lambda:{'Ollama ready':'ready','Ollama not ready':'failed'}.get(mic.model_status,'loading')),usual(m.ROOT/'startup-times.json'))
        mic.model_status='Loading Ollama…'
        timings={}
        def measure():
            # Only elapsed startup times. No text, audio, or identifying settings.
            elapsed=round(time.monotonic()-started,2)
            changed=False
            for name,ready in (('window',mic.features.desk.w.winfo_ismapped()),
                               ('speech',neural_mic.status()=='Speech ready' or neural_mic.worker is None),
                               ('voice',muted or audio.voice_status in ('Voice ready','Windows voice')),
                               ('ollama',mic.model_status=='Ollama ready'),
                               ('apps',pilot.warmed=='ready')):
                if ready and name not in timings:
                    timings[name]=elapsed
                    changed=True
            if changed:
                try:(m.ROOT/'startup-times.json').write_text(json.dumps(timings,indent=2))
                except OSError:pass
            if len(timings)<5 and elapsed<180:root.after(250,measure)
        root.after(100,measure)
        def prepare(*_):
            model=mic.features.model.get()[9:]
            if not model:return
            if not (mic.model_status=='Ollama ready' and getattr(mic,'preparing','')==model):
                mic.model_status='Loading Ollama…'
            mic.preparing=model
            def load():
                # Ollama itself may still be starting with Windows.
                for tries in range(8):
                    ok=providers.warm(model)
                    if ok or mic.preparing!=model:break
                    time.sleep(3)
                if mic.preparing==model:
                    mic.model_status='Ollama ready' if ok else 'Ollama not ready'
            threading.Thread(target=load,daemon=True).start()
        mic.load_model=prepare
        def refresh():
            prepare()
            root.after(20*60*1000,refresh)
        mic.features.model.trace_add('write',prepare)
        root.after(800,refresh)
    if "--orb" not in sys.argv: mic.features.desk.open()
    show("reply","AI.Me  /  Maistro  ·  Right-click for voice, face and local settings.")
    if "--live-view" in sys.argv:
        mic.features.watch.set(True)
        mic.features.toggle_view()
    root.after(50,poll)
    try:root.mainloop()
    finally:
        if not closing:mic.shutdown_keys()

if __name__=="__main__": main()







