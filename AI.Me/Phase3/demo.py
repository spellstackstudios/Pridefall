"""Two independent, temporary Windows UI Automation targets."""
from pathlib import Path
import subprocess

if __name__ == '__main__':
    for offset in ('24','490'):
        subprocess.Popen(['powershell.exe','-NoProfile','-NonInteractive','-File',
                          str(Path(__file__).with_name('fixture.ps1')),offset],
                         creationflags=subprocess.CREATE_NO_WINDOW)
