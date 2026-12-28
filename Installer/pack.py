"""Collect the app into payload.zip. Private things stay out, and the build stops if any are found."""
import csv, io, json, os, posixpath, re, subprocess, sys, zipfile
from pathlib import Path
from urllib.parse import quote, unquote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
APP = ROOT / 'AI.Me'
# Only these. A new kind of file has to be added here on purpose.
FOLDERS = ['AimeePhotoTest', 'plugins', 'Phase2', 'Phase3', 'Phase4', 'Phase5', 'Phase6', 'Phase7', 'Phase8']
KINDS = {'.py', '.ps1', '.cmd', '.md', '.txt', '.wav', '.exe'}
# Settings, history and the portrait belong to one person. The rest is build output.
LEAVE = {'PROJECT_SCOPE.md', 'AimeePhotoTest/face.txt', 'AimeePhotoTest/popup-size.txt', 'Phase8/test.wav', 'speech.ready'}
SKIP = {'__pycache__', 'native', 'build', '.lite', '.aime-speech', 'speech-model', 'speech-models'}

files = {}


def take(path, data=None):
    name = path.relative_to(ROOT).as_posix()
    files[name] = path.read_bytes() if data is None else data


for p in sorted(APP.iterdir()):
    if p.is_file() and p.suffix in KINDS and p.name not in LEAVE:
        take(p)
for folder in FOLDERS:
    for p in sorted((APP / folder).rglob('*')):
        rel = p.relative_to(APP)
        if p.is_file() and p.suffix in KINDS and not SKIP & set(rel.parts) and rel.as_posix() not in LEAVE:
            take(p)

for name in ('Start.html', 'Library.html'):
    take(ROOT / 'Maistro' / name)
rows = list(csv.reader(io.StringIO((ROOT / 'Maistro/Repositories.csv').read_text(encoding='utf-8-sig'))))
where = rows[0].index('Folder')
for r in rows[1:]:
    r[where] = r[where].split('Pridefall\\', 1)[-1]
out = io.StringIO()
csv.writer(out).writerows(rows)
take(ROOT / 'Maistro/Repositories.csv', out.getvalue().encode('utf-8-sig'))
for name in ('Index.html', 'Evo.html', 'Local.html', 'Projects.html', 'Projects.csv'):
    take(ROOT / 'Jarvis' / name)
take(ROOT / 'Index.html')

# The notes of the original installation, worded for everybody. In a copy from GitHub they already are.
PUBLIC = {
    'Maistro/Start.html': [(r'Source reviewed in <code>E:\AI.Me-Lite\AI.Me-Lite</code>. ', '')],
    'AI.Me/PRIVACY.txt': [('Do not redistribute this working copy, especially the personal portrait.', 'Do not share your own installed folder. It can hold your memory, settings and portrait.')],
    'AI.Me/README.md': [(r'This is a private Windows build for the Python 3.12 installation on this PC. The original E:\AI.Me-Lite\AI.Me-Lite is unchanged. ', '')],
    'AI.Me/Phase2/README.md': [(r'Run the following in E:\Pridefall\AI.Me with', 'Run the following in the AI.Me folder with')],
}
for name, changes in PUBLIC.items():
    text = files[name].decode('utf8')
    for old, new in changes:
        text = text.replace(old, new)
    files[name] = text.encode('utf8')
log = files['AI.Me/CHANGELOG.md'].decode('utf8')
log = re.sub(r'(?m)^Rollback copy: .*(?:\r?\n)+', '', log)
files['AI.Me/CHANGELOG.md'] = re.sub(r' Rollback copy: `[^`]*`\.', '', log).encode('utf8')

# Links to things that are not in the package: videos lead to YouTube, projects to GitHub. Others become plain text.
library = {r[5]: r for r in json.loads((HERE / 'catalog.json').read_text(encoding='utf8'))['library']}


def relink(page):
    base = posixpath.dirname(page)

    def target(link):
        """The link to use instead, the same one when it works as it is, or None."""
        if re.match(r'[a-z]+:|#', link, re.I):
            return link
        path = posixpath.normpath(posixpath.join(base, unquote(link.split('#')[0].split('?')[0])))
        if path in files:
            return link
        video = re.match(r'Videos/([\w-]{11})(?:/|$)', path)
        if video:
            return 'https://www.youtube.com/watch?v=' + video.group(1)
        parts = path.split('/')
        r = library.get('/'.join(parts[:3]))
        if not r or r[8]:
            return None
        rest = '/'.join(parts[3:])
        return f"https://github.com/{r[0]}/{'tree' if not rest or link.endswith('/') else 'blob'}/{r[6]}" + ('/' + quote(rest) if rest else '')

    def html(m):
        before, link, after, label = m.groups()
        url = target(link)
        return m.group() if url == link else f'<a{before}href="{url}"{after}>{label}</a>' if url else f'<span>{label}</span>'

    def markdown(m):
        label, link = m.groups()
        url = target(link)
        return m.group() if url == link else f'[{label}]({url})' if url else label
    text = files[page].decode('utf8')
    if page.endswith('.html'):
        text = re.sub(r'<a\b([^>]*?)href="([^"]*)"([^>]*)>(.*?)</a>', html, text, flags=re.S)
    else:
        text = re.sub(r'(?<!!)\[([^\]\n]+)\]\(([^)\s]+)\)', markdown, text)
    files[page] = text.encode('utf8')


for name in [n for n in files if n.endswith(('.html', '.md'))]:
    relink(name)

# The version and the repository. GitHub Actions sets both. By hand: version.txt and the git remote of this folder.
version = os.environ.get('MAISTRO_VERSION') or (HERE / 'version.txt').read_text().strip()
version = version.lstrip('vV')
repo = os.environ.get('MAISTRO_REPOSITORY', '')
if not repo and (HERE / 'repository.txt').exists():
    repo = (HERE / 'repository.txt').read_text().strip()
if not repo:
    try:
        url = subprocess.run(['git', '-C', str(ROOT), 'remote', 'get-url', 'origin'], capture_output=True, text=True).stdout.strip()
        m = re.search(r'github\.com[/:]([\w.-]+/[\w.-]+?)(?:\.git)?$', url)
        repo = m.group(1) if m else ''
    except OSError:
        pass
if not re.fullmatch(r'\d+\.\d+(\.\d+)?', version) or not re.fullmatch(r'([\w.-]+/[\w.-]+)?', repo):
    sys.exit(f'Unusable version {version!r} or repository {repo!r}')
files['AI.Me/version.txt'] = version.encode()
full = '.'.join((version.split('.') + ['0', '0'])[:4])
(HERE / 'Build.g.cs').write_text(f'''// Written by pack.py.
[assembly: System.Reflection.AssemblyVersion("{full}")]
[assembly: System.Reflection.AssemblyFileVersion("{full}")]
static class Build {{ public const string Version = "{version}", Repository = "{repo}"; }}
''')

private = re.compile('|'.join(filter(None, [r'[\w.+-]+@(?:gmail|outlook|hotmail|yahoo|icloud)\.\w+', r'c:[\\/]+users[\\/]+(?!public|\.\.)\w+', re.escape(os.environ.get('COMPUTERNAME', ''))])).encode(), re.I)
bad = [(n, m.group()) for n, d in files.items() for m in [private.search(d)] if m]
bad += [(n, 'private file') for n in files if re.search(r'sqlite|portrait\.dat|microphone\.json|popup-(?:position|size)|maistro-voice|routines|workflows\.json|\.log$', n)]
need = ['AI.Me/Start.cmd', 'AI.Me/AimeePhotoTest/standalone.py', 'AI.Me/plugins/pilot.py', 'AI.Me/Phase8/zonos3-cli.exe', 'AI.Me/Phase8/zonos3-resident.exe', 'AI.Me/Phase8/Savannah.wav', 'AI.Me/check_voice.py', 'AI.Me/check_speech.py']
bad += [(n, 'missing') for n in need if n not in files]
bad += [(n, 'wording for the original PC') for n, d in files.items() if n.endswith(('.md', '.txt', '.html')) and re.search(rb'(?i)do not redistribute|rollback copy|[a-z]:\\(?:pridefall|ai\.me-lite)', d)]
if bad:
    sys.exit('Not packed:\n' + '\n'.join(f'  {n}: {m}' for n, m in bad))
with zipfile.ZipFile(HERE / 'payload.zip', 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for n, d in sorted(files.items()):
        z.writestr(zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0)), d, zipfile.ZIP_DEFLATED)
print('version', version, '| updates from', repo or '(not linked)', '|', len(files), 'files,', round(sum(map(len, files.values())) / 1e6, 1), 'MB, packed', round((HERE / 'payload.zip').stat().st_size / 1e6, 1), 'MB')
