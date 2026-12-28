"""Write a clean copy for GitHub to ..\\GitHub\\Maistro. Run Build.cmd first.

Takes exactly the files that were packed, so private settings, memory and the portrait cannot slip in.
Files of an earlier export that are gone now are removed. Anything else in the folder, such as .git, is left alone.
"""
import subprocess
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / 'GitHub' / 'Maistro'
LIST = OUT / '.export-list'

files = {}
with zipfile.ZipFile(HERE / 'payload.zip') as z:
    for n in z.namelist():
        if n != 'AI.Me/version.txt':
            files[n] = z.read(n)
for n in ('Engine.cs', 'Updates.cs', 'Window.cs', 'ui.xaml', 'app.manifest', 'Build.cmd', 'pack.py', 'make_catalog.py', 'export.py',
          'catalog.json', 'repo-sizes.json', 'version.txt', 'README.github.md', 'THIRD-PARTY.md', 'release.yml'):
    files['Installer/' + n] = (HERE / n).read_bytes()
files['README.md'] = files.pop('Installer/README.github.md')
files['THIRD-PARTY.md'] = files.pop('Installer/THIRD-PARTY.md')
files['.github/workflows/release.yml'] = files.pop('Installer/release.yml')
files['.gitattributes'] = b'# Keep every file byte for byte.\n* -text\n'
files['.gitignore'] = b"""# Build output
Installer/Maistro-Setup.exe*
Installer/payload.zip
Installer/Build.g.cs
Installer/repository.txt
__pycache__/
.export-list
# Personal data and downloads, in case the app is run from here
AI.Me/.lite/
AI.Me/.aime-speech/
AI.Me/speech-model/
AI.Me/speech-models/
AI.Me/speech.ready
AI.Me/version.txt
AI.Me/*.json
AI.Me/AimeePhotoTest/*.json
AI.Me/AimeePhotoTest/*.dat
AI.Me/AimeePhotoTest/face.txt
AI.Me/AimeePhotoTest/popup-size.txt
AI.Me/Phase3/routines.json
AI.Me/Phase7/*.sqlite3*
AI.Me/Phase8/build/
AI.Me/Phase8/native/
AI.Me/Phase8/*.log
AI.Me/Phase8/test.wav
AI.Me/AimeePhotoTest/mic-shortcut.txt
*.tmp
/*.exe
ScreenCaptures/
Sources/
Videos/
Backups/
Code/
Downloads/
Jarvis/Installers/
Models/
Projects/
Runtime/
maistro-setup.log
"""
before = set(LIST.read_text(encoding='utf8').splitlines()) if LIST.exists() else set()
for n in before - set(files):
    (OUT / n).unlink(missing_ok=True)
for n, data in files.items():
    p = OUT / n
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
LIST.write_text('\n'.join(sorted(files)), encoding='utf8')
if (OUT / '.git').exists():
    mail = subprocess.run(['git', '-C', str(OUT), 'config', 'user.email'], capture_output=True, text=True).stdout.strip()
    if not mail.endswith('@users.noreply.github.com'):
        print('WARNING: commits here would publish a personal e-mail address. Set user.email for this folder to your GitHub noreply address first.')
print(len(files), 'files,', round(sum(map(len, files.values())) / 1e6, 1), 'MB in', OUT)
