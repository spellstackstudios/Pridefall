"""Read only the glTF metadata for a local Humanoit export. No renderer or external URI loads."""
import json,struct
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[2] / 'Code/azakhary/humanoit'

def inspect(path):
    path=Path(path)
    with path.open('rb') as f:
        header=f.read(20)
        if len(header)!=20:
            raise ValueError('Truncated GLB header')
        magic,version,size,length,kind=struct.unpack('<4sIII4s',header)
        if (magic!=b'glTF' or version!=2 or size!=path.stat().st_size or kind!=b'JSON'
                or length>16*1024*1024 or length+20>size):
            raise ValueError('Expected a GLB 2.0 file with a valid JSON header')
        data=json.loads(f.read(length))
    if not isinstance(data,dict) or not data.get('meshes'):
        raise ValueError('No avatar meshes found')
    for key in ('images','buffers'):
        for item in data.get(key,[]):
            uri=item.get('uri','')
            if uri and not uri.startswith('data:'):
                raise ValueError('Use a self-contained export. External assets are disabled.')
    morphs=sum(len(p.get('targets',[])) for mesh in data['meshes'] for p in mesh['primitives'])
    return dict(meshes=len(data['meshes']),skins=len(data.get('skins',[])),
                clips=len(data.get('animations',[])),morph_targets=morphs)

def preview(parent):
    from tkinter import filedialog,messagebox
    name=filedialog.askopenfilename(parent=parent,title='Check Humanoit export',filetypes=[('Binary glTF','*.glb')])
    if not name:return
    try:
        info=inspect(name)
        text='\n'.join(k.replace('_',' ').capitalize()+'  '+str(v) for k,v in info.items())
        messagebox.showinfo('Humanoit  /  Export check',Path(name).name+'\n\n'+text+
            '\n\nMetadata only. This build uses the two Lite faces.',parent=parent)
    except (OSError,ValueError,KeyError,TypeError,AttributeError,RecursionError) as exc:
        messagebox.showerror('Cannot inspect avatar',str(exc)[:160],parent=parent)

