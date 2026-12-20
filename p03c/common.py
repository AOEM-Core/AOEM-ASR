"""Private work products go under the studio scratch root, never beside the source."""
from pathlib import Path
import sys,hashlib,numpy as np,json,os
src=Path(__file__).resolve().parent
repo=src.parent
sys.path.insert(0,str(repo/'p03'))
from resident import Mouth,read,digest,material,Draw
from factor import store,layers
from calibrate import spec,footprint,camera,nonnegative,lobes
from validate import examine
studio=Path(os.environ.get('ASR_STUDIO_ROOT',repo.parent/'Studio-3D'))
aoem=Path(os.environ['AOEM_ROOT']) if 'AOEM_ROOT' in os.environ else Path((repo/'local/aoem-root.txt').read_text(encoding='utf-8-sig').strip())
area=studio/'Scratch/YA-001/v009/ASR'
p2=area/'P02'
p3=area/'P03'
x=p3/'Compiler'
def checked_dir(path):
    path.mkdir(parents=True,exist_ok=False)
    return path
def sha(b):return hashlib.sha256(b).hexdigest()
def mesh():
    return Mouth(p2,p3/'Oral06',p3/'Fit02')
def config(m):
    return dict(routes=m.routes,curves=m.curves,betas=m.beta.tolist(),N=m.vertices,ranges=m.ranges,
                face=m.face_ranges,lut=m.lutoff,base=m.base,index_size=m.tri.nbytes)
def prepare(out):
    m=mesh()
    logs=[{},{}]
    lut=np.stack([material(studio,aoem,w,log) for w,log in zip([m.w,m.extra['mix']],logs)])
    assert logs[0]['prepare']['device_uuid']==logs[1]['prepare']['device_uuid']
    np.save(out/'table.npy',lut)
    store(out/'dispatch.json',logs)
    return m,lut,logs
def asset(m,lut,logs):
    pieces=dict(face66=m.verts,base=m.attr,anchors=m.anchors,table=lut,header=np.empty(4,'f'),gloss=m.extra['coeff'],
                key=m.extra['key'],wet=m.extra['wet'],oral66=m.mouth,interior=m.extra['interior'],diagonals=m.diag,
                views=m.extra['views'],indices=m.tri)
    data=m.pack(lut)
    sizes={k:v.nbytes for k,v in pieces.items()}
    assert sum(sizes.values())==len(data)
    controls=config(m)
    stats={}
    for label in ['face66','oral66']:
        b=pieces[label].reshape(66,-1,4).view('<u4')
        # Bitwise equality, including the packed normal. Same index across expressions.
        const=np.all(b==b[0:1],axis=(0,2)).sum()
        same=np.all(b[1:]==b[:1],axis=2).sum()
        stats[label]=dict(vertices=b.shape[1],invariant=int(const),equal_to_rest=int(same),repeat_bytes=int(same)*16)
    controls.update(uuid=logs[0]['prepare']['device_uuid'],sizes=sizes,repetition=stats,
                    scene_sha256=sha(data),upload=len(data))
    return data,controls
if __name__=='__main__':
    out=checked_dir(x/sys.argv[1])
    m,table,logs=prepare(out)
    data,controls=asset(m,table,logs)
    (out/'scene.bin').write_bytes(data)
    store(out/'controls.json',controls)
    print(controls['sizes'],controls['repetition'])
