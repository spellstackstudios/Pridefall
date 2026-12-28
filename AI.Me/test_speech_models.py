import os,sys,subprocess,wave,time
os.environ['HF_HUB_OFFLINE']='1'
if len(sys.argv)==1:
    failed=[]
    for key in ('whisper-tiny','whisper-base','whisper-small','canary-180m-flash','parakeet-tdt-0.6b-v2','parakeet'):
        if subprocess.call([sys.executable,'-X','utf8','-B',__file__,key],env=dict(os.environ,AIME_ASR=key)):
            failed.append(key)
    assert not failed,failed
else:
    sys.path.insert(0,'AimeePhotoTest')
    import parakeet_worker as p
    p.model=p.load()
    with wave.open('Phase8/Savannah.wav') as f:
        x=p.np.frombuffer(f.readframes(f.getnframes()),dtype='<i2').astype('float32')/32768
        t=time.monotonic()
        text=p.transcribe(x,f.getframerate())
        print(p.key,round(time.monotonic()-t,2),text,flush=True)
        assert 'assistant' in text.lower() and 'today' in text.lower()
