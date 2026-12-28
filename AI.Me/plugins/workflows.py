import json
from pathlib import Path
file=Path(__file__).resolve().parents[1]/"AimeePhotoTest"/"workflows.json"

def load():
    if not file.exists(): return {}
    return json.loads(file.read_text(encoding="utf8"))

def save(name,steps):
    data=load()
    if not name.strip() or not steps.strip(): raise ValueError("Enter a name and instructions")
    data[name.strip()]=steps.strip()
    tmp=file.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,indent=2),encoding="utf8")
    tmp.replace(file)
