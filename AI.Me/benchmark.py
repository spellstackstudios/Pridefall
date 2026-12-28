from plugins import local as lo
import time,json,statistics
print(lo.private(),flush=True)
rows=[]
for model in ['qwen3.5:0.8b','qwen3-vl:4b','qwen3.5:9b']:
    port=lo.STANDARD if model=='qwen3-vl:4b' else lo.PRIVATE
    try:
        meta=lo.check(port,model)
        print(model,meta.get('capabilities'),flush=True)
        for prompt in ['Answer with one word: What color is a clear daytime sky?', 'Name four planets. Just list the names.', 'Calculate 9 plus 13 and reply with just the number.', 'In one sentence, explain how to undo typing on Windows.']:
            start=time.perf_counter()
            ans=lo.request(port,'/api/chat',dict(model=model,messages=[dict(role='user',content=prompt)],think=False,stream=False,options=dict(num_ctx=4096,num_predict=60,temperature=0)),180)
            row=[model,round(time.perf_counter()-start,3),ans['message']['content'][:200]]
            print(row,flush=True)
            rows.append(row)
            with open('benchmark.json','w') as f:json.dump(rows,f,indent=2)
    except Exception as exc:print(repr(exc),flush=True)
lo.stop()
