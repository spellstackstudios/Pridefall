"""Speak one sentence into a WAV file with the first Zonos voice. Used by the control panel. Plays nothing itself."""
import subprocess,sys
from plugins import zonos
voices=zonos.voices()
if not voices:raise SystemExit('The Zonos voice files are not complete.')
name=next((v for v in zonos.DEFAULTS if v in voices),next(iter(voices)))
def launch(command,text):
    done=subprocess.run(command,input=text.encode('utf8'),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW,timeout=170)
    if done.returncode:raise SystemExit('The voice program stopped with code %d.'%done.returncode)
zonos.synthesize(launch,name,0,'Hello, I am Maistro. Your voice is installed and working.',sys.argv[1])
print(name)
