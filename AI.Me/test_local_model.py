from plugins import providers as p
from PIL import Image
import time,io,json
results=[]
for text in ['Answer with one word: What color is a clear daytime sky?', 'Name four planets. Just list the names.', 'Calculate 9 plus 13 and reply with just the number.', 'In one sentence, explain how to undo typing on Windows.', 'What is my code word?', 'What color is this solid square?']:
    b=None;history=[]
    if 'code word' in text:history=[dict(role='user',content='My code word is mango.'),dict(role='assistant',content='Understood.')]
    if 'square' in text:
        b=io.BytesIO()
        Image.new('RGB',(256,256),'red').save(b,'PNG')
        b.seek(0)
    t=time.perf_counter()
    reply=p.ask(p.VISION,text,b,history)
    results.append([text,round(time.perf_counter()-t,3),reply])
    print(results[-1],flush=True)
    with open('vision-test.json','w') as f:json.dump(results,f,indent=2)
