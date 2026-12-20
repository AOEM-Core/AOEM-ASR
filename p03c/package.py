"""Seal a selected, self-contained scene and device programs, without the experiment environment."""
from common import *
from player import Player,fingerprint
import shutil

def seal(dest,slot,stage,pool,aa):
    root=checked_dir(x/dest)
    lock=read(stage/'lock.json')
    assert lock['programs']==digest(pool/'programs.json')
    name=lock[slot]
    entry=read(pool/'programs.json')[name]
    base=x/'Base01'
    bridge=p3/'VK02'
    source={'player.py':src/'player.py','draw.dll':bridge/'draw.dll','msaa.dll':aa/'msaa.dll',
            'scene.bin':base/'scene.bin','controls.json':base/'controls.json',
            'vert.spv':pool/name/'vert.spv','frag.spv':bridge/'frag.spv','formula.vert':pool/name/'vert.vert'}
    for n,f in source.items():shutil.copyfile(f,root/n)
    m=read(root/'controls.json')
    data=(root/'scene.bin').read_bytes()
    vs=(root/'vert.spv').read_bytes()
    fs=(root/'frag.spv').read_bytes()
    assert sha(data)==m['scene_sha256']==lock['scene']
    assert sha(vs)==entry['spv']==lock['table'][name]['spv']
    store(root/'structure.json',dict(name=name,lock=digest(stage/'lock.json'),**entry))
    files={f.name:digest(f) for f in root.iterdir()}
    checks={}
    for i,lib in enumerate(('draw.dll','msaa.dll')):
        with Player(m,data,root/lib,vs,fs) as p:checks[str(i)]=fingerprint(p)
    store(root/'manifest.json',dict(format='ASR-03C-v1',files=files,checks=checks))
    print(dest,name,sum(f.stat().st_size for f in root.iterdir()),len(vs),len(fs),digest(root/'manifest.json'))
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    for slot,dest in zip(['top','search'],sys.argv[1:3],strict=True):
        seal(dest,slot,x/'Select01',x/'Pool01',x/'AA01')
