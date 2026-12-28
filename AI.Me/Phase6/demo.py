"""Launch a visible, isolated test target without a PowerShell console."""
import subprocess
from pathlib import Path

if __name__ == '__main__':
    subprocess.Popen(['powershell.exe','-NoProfile','-NonInteractive','-File',
                      str(Path(__file__).with_name('fixture.ps1')),'24'],
                     creationflags=subprocess.CREATE_NO_WINDOW)
