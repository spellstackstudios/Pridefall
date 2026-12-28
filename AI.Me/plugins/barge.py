"""Local wake phrase recognizer limited to the current playback."""
import subprocess
from pathlib import Path
class Listener:
    proc=None
    token=None
    def stop(self):
        if self.proc and self.proc.poll() is None: self.proc.terminate()
        self.proc=None
    def tick(self,token,phrase="Hey Maestro"):
        if self.token is not token:
            self.stop()
            self.token=token
            if token is not None:
                self.proc=subprocess.Popen(["powershell.exe","-NoProfile","-NonInteractive","-File",
                    str(Path(__file__).with_name("interrupt.ps1")),"-Phrase",phrase],creationflags=subprocess.CREATE_NO_WINDOW,
                    stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        if self.proc and self.proc.poll() is not None:
            out=self.proc.stdout.read()
            self.proc=None
            if b"INTERRUPT" in out: return True
            raise RuntimeError("Voice interrupt unavailable. Check microphone access.")
        return False
