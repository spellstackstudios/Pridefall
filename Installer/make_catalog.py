"""Write catalog.json: everything the installer can download, with exact versions, sizes and checksums.

Needs internet. Run it only to change versions, then run Build.cmd.
"""
import csv, json, sys, urllib.request, urllib.parse, concurrent.futures as cf
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
HF = 'https://huggingface.co/'


def get(url, headers=None):
    for left in (2, 1, 0):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=dict({'User-Agent': 'installer-catalog'}, **(headers or {}))), timeout=40) as r:
                return r.read()
        except OSError:
            if not left:
                raise


def hub(repo, commit):
    """Every file of one published version: path, link, size, checksum (sha256, or a git blob id)."""
    data = json.loads(get(f'{HF}api/models/{repo}/revision/{commit}?blobs=true'))
    assert data['sha'] == commit, repo
    lic = (data.get('cardData') or {}).get('license_name') or (data.get('cardData') or {}).get('license') or ''
    files = {s['rfilename']: [f'{HF}{repo}/resolve/{commit}/' + urllib.parse.quote(s['rfilename']), s['size'],
                              (s.get('lfs') or {}).get('sha256') or s['blobId']] for s in data['siblings']}
    return files, lic


def licence(repo):
    d = json.loads(get(f'{HF}api/models/{repo}'))
    card = d.get('cardData') or {}
    lic = card.get('license_name') or card.get('license') or ''
    return lic if isinstance(lic, str) else ', '.join(lic)


def ollama(tag):
    name, version = tag.split(':')
    m = json.loads(get(f'https://registry.ollama.ai/v2/library/{name}/manifests/{version}',
                       {'Accept': 'application/vnd.docker.distribution.manifest.v2+json'}))
    return sum(x['size'] for x in m['layers']) + m['config']['size']


def wheel(spec):
    name, version = spec.split('==')
    data = json.loads(get(f'https://pypi.org/pypi/{name}/{version}/json'))
    ok = [f for f in data['urls'] if f['packagetype'] == 'bdist_wheel' and
          (f['filename'].endswith('any.whl') or f['filename'].endswith('win_amd64.whl') and
           ('cp312-cp312-' in f['filename'] or '-abi3-' in f['filename'] or 'py3-none-win' in f['filename']))]
    assert ok, spec
    return spec + ''.join(' --hash=sha256:' + f['digests']['sha256'] for f in ok), max(f['size'] for f in ok)


LITE = 'numpy==2.5.5 pillow==12.3.0'.split()
SPEECH = '''anyio==4.16.0 certifi==2026.11.20 cffi==2.1.1 click==8.5.1 colorama==0.4.6 filelock==4.7.0 flatbuffers==26.12.11
fsspec==2026.9.0 h11==0.16.0 hf_xet==1.8.2 httpcore==1.0.9 httpx==0.29.0 huggingface_hub==1.33.0 idna==3.22 numpy==2.5.5
onnx_asr==0.13.0 onnxruntime==1.32.0 packaging==26.4 protobuf==7.37.1 pycparser==3.12 pyyaml==6.0.5 sounddevice==0.5.6
tqdm==4.70.2 typing_extensions==4.16.0'''.split()

items = []


def add(id, group, name, blurb, kind, bytes=0, core=False, need=(), **more):
    if more.get('files'):
        bytes = sum(f[2] for f in more['files'])
    items.append(dict(id=id, group=group, name=name, blurb=blurb, kind=kind, bytes=bytes, core=core, need=list(need), **more))


def main():
    pool = cf.ThreadPoolExecutor(8)
    speech = {}
    for key in ('parakeet-tdt-0.6b-v2', 'canary-180m-flash', 'whisper-tiny', 'whisper-base', 'whisper-small'):
        speech[key] = json.loads((ROOT / 'AI.Me/speech-models' / key / 'source.json').read_text())
    v3 = 'istupakov/parakeet-tdt-0.6b-v3-onnx', '2b137ccbd5ba5421c1e1391a227af0ab94a9beb5'      # The version AI.Me was built with.
    google = {'gnm-v4': 'e79c193317', 'gnm-expression-mapper-v4': '90363294a9'}
    for r in google:
        google[r] = next(c['id'] for c in json.loads(get(f'{HF}api/models/google/{r}/commits/main')) if c['id'].startswith(google[r]))
    jobs = {k: pool.submit(hub, v['repo'], v['commit']) for k, v in speech.items()}
    jobs['v3'] = pool.submit(hub, *v3)
    jobs.update({r: pool.submit(hub, 'google/' + r, c) for r, c in google.items()})
    tags = {t: pool.submit(ollama, t) for t in ('qwen3-vl:4b', 'qwen3.5:0.8b', 'qwen3.5:9b', 'gemma4:12b')}
    lite, extra = list(pool.map(wheel, LITE)), list(pool.map(wheel, SPEECH))
    models = json.loads((ROOT / 'Sources/models.json').read_text())
    repos = sorted({'/'.join(m[0].split('/')[:2]) for m in models})
    terms = dict(zip(repos, pool.map(licence, repos)))

    # ------------------------------------------------ the app
    g = 'Maistro and AI.Me'
    add('app', g, 'AI.Me and Maistro', 'The assistant itself: chat, the Maistro sphere, Skydive, tasks, memory, wake word and all plugins. Included in this file, nothing to download.',
        'payload', core=True, prefix='AI.Me/')
    add('maistro', g, 'Maistro guide and library pages', 'The Maistro plan, the searchable guide to 332 related projects and the local assistant guides. Included in this file.',
        'payload', core=True, prefix='', need=[])
    add('vcredist', g, 'Microsoft C++ runtime', 'Needed by speech and voice. Windows asks for permission once.', 'program', 25635768, True,
        files=[['Downloads/VC_redist.x64.exe', 'https://download.visualstudio.microsoft.com/download/pr/ced55bd0-7b56-4221-832d-ba87f2f40e8c/CC0FF0EB1DC3F5188AE6300FAEF32BF5BEEBA4BDD6E8E445A9184072096B713B/VC_redist.x64.exe',
                25635768, 'cc0ff0eb1dc3f5188ae6300faef32bf5beeba4bdd6e8e445a9184072096b713b']],
        run='/install /passive /norestart', admin=True, page='https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist', licence='Microsoft')
    add('python', g, 'Python 3.12, private copy', 'Runs AI.Me. Kept in the Maistro folder. It does not touch any Python you already have.', 'python', core=True,
        files=[['Downloads/python-3.12.tar.gz', 'https://github.com/astral-sh/python-build-standalone/releases/download/20261215/cpython-3.12.16%2B20261215-x86_64-pc-windows-msvc-install_only_stripped.tar.gz',
                22404750, '51ce1061f62891598a63d3adefd55d4e6381ac82f2d2dbc7fe352511789831da']],
        page='https://github.com/astral-sh/python-build-standalone', licence='PSF')
    add('packages', g, 'App and speech packages', 'NumPy, Pillow, ONNX Runtime and the microphone library, from the Python package index.', 'packages',
        sum(x[1] for x in lite + extra), True, ['app', 'vcredist', 'python'],
        lite=[x[0] for x in lite], speech=[x[0] for x in extra], page='https://pypi.org/')

    add('maistro-live', 'Maistro and AI.Me', 'Maistro Live', 'Builds in Unreal and Unity projects from what you ask for. By Spellstack Studios. Opens with Start everything and updates itself.', 'files', core=True, loose=True,
        files=[['Downloads/Maistro Live/Maistro.exe', 'https://github.com/spellstackstudios/maistro-live/releases/download/v1.75.00/Maistro.exe', 93173248,
                'e4ce3cb15d801e55d57e0689b7684f3f0c3091aa14928824a422666d04a4dd48']], page='https://github.com/spellstackstudios/maistro-live', licence='')

    # ------------------------------------------------ speech
    g = 'Speech recognition'

    def ear(id, name, blurb, key, files, dir, core=False, write=None):
        found, lic = jobs[key].result()
        repo, commit = v3 if key == 'v3' else (speech[key]['repo'], speech[key]['commit'])
        add(id, g, name, blurb, 'files', core=core, need=['app', 'packages'], files=[[dir + '/' + f] + found[f] for f in files],
            write=write or {dir + '/source.json': json.dumps(dict(repo=repo, commit=commit, files=files))}, page=HF + repo, licence=lic)
    ear('parakeet3', 'Parakeet v3', 'The recogniser Maistro and Skydive use. 25 European languages.', 'v3',
        ['vocab.txt', 'decoder_joint-model.int8.onnx', 'encoder-model.int8.onnx'], 'AI.Me/speech-model', True, {'AI.Me/speech.ready': 'enabled'})
    for id, name, blurb, key in [
            ('parakeet2', 'Parakeet v2', 'English only. Try it if v3 mishears you.', 'parakeet-tdt-0.6b-v2'),
            ('canary', 'Canary 180M', 'Small and quick.', 'canary-180m-flash'),
            ('whisper-tiny', 'Whisper tiny', 'The smallest. Least accurate.', 'whisper-tiny'),
            ('whisper-base', 'Whisper base', 'Small, a little more accurate than tiny.', 'whisper-base'),
            ('whisper-small', 'Whisper small', 'The most accurate Whisper here, and the slowest.', 'whisper-small')]:
        ear(id, name, blurb + ' Choose it in AI.Me under the microphone menu.', key, speech[key]['files'], 'AI.Me/speech-models/' + key)

    # ------------------------------------------------ files recorded in Sources/models.json
    def pick(repo, want=lambda f: True):
        return [['Models/' + n, link, size, sha] for n, link, size, sha in models
                if n.startswith(repo + '/') and want(n[len(repo) + 1:])]

    g = 'Voices'
    z = 'Zyphra/ZONOS3-Mini'
    speak = lambda f: f in ('README.md', 'gguf/backbone-ptq.gguf', 'gguf/zac-keep2.gguf') or f.startswith('gguf/voices/')
    voices = pick(z, speak)
    assert len([f for f in voices if f[0].endswith('.embedding.npy')]) >= 27
    add('zonos', g, 'Zonos voices', 'The natural voices Maistro speaks with, 27 presets. Without them it uses the Windows voice.', 'files', core=True,
        need=['app', 'vcredist'], files=voices, page=HF + z, licence=terms[z])
    add('zonos-full', g, 'Zonos, everything else', 'Voice cloning, voice editing and training files. AI.Me does not use them.', 'files',
        files=pick(z, lambda f: not speak(f)), page=HF + z, licence=terms[z])

    # ------------------------------------------------ language models
    g = 'Language models'
    add('ollama', g, 'Ollama', 'Runs the language models on this PC. Installs for your account and starts with Windows.', 'program', core=True,
        files=[['Downloads/OllamaSetup.exe', 'https://github.com/ollama/ollama/releases/download/v0.40.26/OllamaSetup.exe', 2109369192,
                'c9863bd8abebee1edc956b10513ee80e553e8a9e23c23b3b2ba342e9d4ffcd66']],
        run='/VERYSILENT /SUPPRESSMSGBOXES /NORESTART', page='https://ollama.com/', licence='MIT')
    for id, tag, name, blurb, core in [
            ('qwen3-vl-4b', 'qwen3-vl:4b', 'Qwen3-VL 4B', 'The model Maistro thinks and sees with. Fits an 8 GB graphics card.', True),
            ('qwen35-08b', 'qwen3.5:0.8b', 'Qwen 3.5 0.8B', 'Very fast and very small. Check what it tells you.', False),
            ('qwen35-9b', 'qwen3.5:9b', 'Qwen 3.5 9B', 'Better answers, slower. Choose it under Model in AI.Me.', False),
            ('gemma4-12b', 'gemma4:12b', 'Gemma 4 12B', 'The largest model AI.Me offers. Slow on 8 GB graphics cards.', False)]:
        add(id, g, name, blurb, 'ollama', tags[tag].result(), core, ['ollama'], tag=tag, own=not core,
            page='https://ollama.com/library/' + tag.replace(':', ':'))
    c = 'davidondrej/Qwen4-35B-A3B-Cloudroom-GGUF'
    for bits, more in ((2, 'The smallest version.'), (3, 'A little more accurate.'), (4, 'The usual choice.'), (8, 'Closest to the original.')):
        add(f'cloudroom-{bits}bit', g, f'Cloudroom Qwen4 35B, {bits}-bit', more + ' An uncensored model. Files only: AI.Me does not load it, and it needs a PC with far more memory than 16 GB.',
            'files', files=pick(c, lambda f, b=bits: not f.endswith('bit.gguf') or f.endswith(f'-{b}bit.gguf')), page=HF + c, licence=terms[c])

    # ------------------------------------------------ image, video and 3D
    g = 'Image, video and 3D models'
    for id, repo, name, blurb in [
            ('h3', 'MiniMaxAI/MiniMax-H3-Image', 'MiniMax H3 Image', 'Image generation. Files only, for ComfyUI or the project’s own code. Far too large for an 8 GB graphics card.'),
            ('h3-vae', 'ostris/ostris_h3_image_vae', 'H3 image VAE', 'A helper for H3 in ComfyUI. Files only.'),
            ('pan2', 'IFM/PAN2', 'PAN2', 'World and video model. Files only, for the project’s own code.'),
            ('panorama', 'nomadoor/flux-2-klein-9B-360-erp-outpaint-lora', '360° panorama LoRA', 'An add-on for FLUX.2 klein 9B, which you need separately. Files only, for ComfyUI.')]:
        add(id, g, name, blurb, 'files', files=pick(repo), page=HF + repo, licence=terms[repo])
    for id, r, name, blurb in [('gnm', 'gnm-v4', 'Google GNM head model', '3D head shapes for research on talking faces. Files only.'),
                               ('gnm-map', 'gnm-expression-mapper-v4', 'GNM expression mapper', 'Turns GNM faces into headset expressions. Files only.')]:
        found, lic = jobs[r].result()
        add(id, g, name, blurb, 'files', files=[[f'Models/google/{r}/{f}'] + v for f, v in found.items()], page=f'{HF}google/{r}', licence=lic)

    # ------------------------------------------------ other assistants: downloaded, never started
    g = 'Other assistants'
    b = 'https://github.com/titechprabhasolutions/'
    for id, name, blurb, path, link, size, sha, page, lic in [
            ('roamies', 'Roamies 0.1.65', 'Installer of another desktop companion.', 'Roamies_0.1.65_x64-setup.exe',
             'https://github.com/KenKaiii/Roamies/releases/download/v0.1.65/Roamies_0.1.65_x64-setup.exe', 53578653,
             '53eb998e57cd8114fe705822c3285e8210d352365fd6966803bd17e442e60ca8', 'https://github.com/KenKaiii/Roamies', ''),
            ('brahma-setup', 'Brahma Evo installer', 'Windows assistant with phone support.', 'Brahma/BrahmaEvo_Setup.exe', b + 'Brahma-Ai-Evo/releases/download/v1.0.1/BrahmaEvo_Setup.exe', 41640756,
             '3c4f5bc3e19890da44d6bc89dcb06c22089c809163f02b15a34bf85fd4de7186', b + 'Brahma-Ai-Evo', 'personal use only'),
            ('brahma-app', 'Brahma Evo app files', 'The same assistant without an installer.', 'Brahma/BrahmaEvo_App.zip', b + 'Brahma-Ai-Evo/releases/download/v1.0.1/BrahmaEvo_App.zip', 468529404,
             '9166b6292cc987b7860fa6d8b5183b5534eabb5b6186abdbeca22917ca62d98e', b + 'Brahma-Ai-Evo', 'personal use only'),
            ('brahma-phone', 'Brahma Evo for Android', 'The phone app.', 'Brahma/BrahmaEvo_Mobile.apk', b + 'Brahma-Ai-Evo/releases/download/mobile-v1.0.3/BrahmaEvo_Mobile.apk', 83469778,
             '5c82bf4f3fc6f488fdaca55ac92b9b186ce54508bc8213d93dde767b88fb4714', b + 'Brahma-Ai-Evo', 'personal use only'),
            ('brahma-robot', 'Brahma robot model', 'A 3D robot, GLB file.', 'Brahma/robot.glb', b + 'Brahma-sol/releases/download/v2.4.1/robot.glb', 26079052,
             '8ed2d9550756b9b8e20391c3b0f41a9e1c0c81e24ca8b069cc04a14c363accfe', b + 'Brahma-sol', 'GPL-3.0')]:
        add(id, g, name, blurb + ' Downloaded only, never started for you.', 'files', files=[['Jarvis/Installers/' + path, link, size, sha]], page=page, licence=lic)

    # ------------------------------------------------ source library
    sizes = json.loads((HERE / 'repo-sizes.json').read_text())
    gone = {'DeskDive/DeskDive'}      # Removed from GitHub, checked 2026-12-27.
    library = []
    for r in csv.DictReader((ROOT / 'Maistro/Repositories.csv').open(encoding='utf-8-sig')):
        folder = Path(r['Folder']).relative_to(r['Folder'][:3] + 'Pridefall').as_posix()
        commit = r['Commit']
        assert len(commit) in (40, 64) and r['Source'] == f"https://github.com/{r['Repository']}/tree/{commit}", r['Repository']
        library.append([r['Repository'], r['Area'], r['Role'] == 'Shortlist', r['Documented purpose'][:300], r['License signal'], folder, commit, sizes[r['Repository']], r['Repository'] in gone])
    ids = [i['id'] for i in items]
    assert len(set(ids)) == len(ids) and all(n in ids for i in items for n in i['need'])
    for i in items:
        for f in i.get('files', []):
            assert len(f[3]) in (40, 64) and f[2] >= 0 and f[1].startswith('https://') and '..' not in f[0], f
    (HERE / 'catalog.json').write_text(json.dumps(dict(items=items, library=library), ensure_ascii=False, separators=(',', ':')), encoding='utf8')
    for i in items:
        print(f"{i['bytes'] / 1e9:8.2f} GB {'core ' if i['core'] else '     '}{i['id']:18}{len(i.get('files', [])):4} files  {i.get('licence', '')}")
    every = {f[0]: f[2] for i in items for f in i.get('files', [])}
    print('core', round(sum(i['bytes'] for i in items if i['core']) / 1e9, 2), 'GB; all', round((sum(every.values()) + sum(i['bytes'] for i in items if not i.get('files'))) / 1e9, 1), 'GB; library', len(library), round(sum(r[7] for r in library) / 1e9, 1), 'GB')
    recorded = {'Models/' + m[0] for m in models}
    print('recorded model files left out:', len(recorded - set(every)))


main()
