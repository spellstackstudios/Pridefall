from pathlib import Path
import hashlib,json,subprocess,concurrent.futures
def fetch(name):
    whisper=name.startswith("whisper")
    repo="onnx-community/"+name if whisper else "istupakov/"+name+"-onnx"
    path=Path('speech-models')/name
    path.mkdir(parents=True,exist_ok=True)
    curl=['curl.exe','-fsSL','--retry','3','--connect-timeout','15']
    data=json.loads(subprocess.check_output(curl+['https://huggingface.co/api/models/'+repo+'?blobs=true']))
    files=['config.json','vocab.json','added_tokens.json','onnx/encoder_model_int8.onnx','onnx/decoder_model_merged_int8.onnx'] if whisper else ['config.json','vocab.txt','decoder'+('_joint' if name.startswith('parakeet') else '')+'-model.int8.onnx','encoder-model.int8.onnx']
    for f in files:
        meta=next(i for i in data['siblings'] if i['rfilename']==f)
        out=path/f
        out.parent.mkdir(exist_ok=True)
        def good(p):
            if not p.exists() or p.stat().st_size!=meta['size']:return False
            if 'lfs' not in meta:return hashlib.sha1(b'blob '+str(meta['size']).encode()+b'\0'+p.read_bytes()).hexdigest()==meta['blobId']
            with p.open('rb') as fd:return hashlib.file_digest(fd,'sha256').hexdigest()==meta['lfs']['sha256']
        if not good(out):
            part=out.with_suffix('.partial')
            subprocess.run(curl+['https://huggingface.co/'+repo+'/resolve/'+data['sha']+'/'+f,'-o',str(part)],check=True)
            assert good(part),f
            part.replace(out)
    (path/'source.json').write_text(json.dumps(dict(repo=repo,commit=data['sha'],files=files)))
    print('Verified',name,flush=True)
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    jobs=[pool.submit(fetch,k) for k in ('whisper-tiny','whisper-base','whisper-small','canary-180m-flash','parakeet-tdt-0.6b-v2')]
    for job in jobs:
        if job.exception():print(repr(job.exception()))
