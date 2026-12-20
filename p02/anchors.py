"""Optional P01 fixed-light endpoint anchors. No P02 test colors are consumed."""
import sys
from pathlib import Path
import numpy as np
from factor import fill,read,store,layers,digest,project

def make(source,asset,rig,out):
    out.mkdir(exist_ok=False)
    meta=read(asset/'asset.json')
    assert read(source/'plan.json')['source_sha256']==meta['source_sha256']
    p=np.load(rig/'rig.npy',mmap_mode='r')
    tri=np.load(asset/'tri.npy')[meta['closed_count']:].reshape(-1,3)
    anchor=np.zeros((6,meta['vertices'],4),'<f4')
    hashes={}
    for i,letter in enumerate('maiouf'):
        name=letter+'_base'
        path=source/(name+'.exr')
        row=read(source/(name+'.json'))
        assert row['lighting']=='base' and row['yaw']==0 and row['max_delta_mm']<.0001
        assert digest(path)==row['exr_sha256'] and row['pose'].endswith(' '+letter)
        rgb,visible=project(path,p[i,:,:3],samples=256)
        valid=fill(rgb,visible,tri)
        rgb[~valid]=[.029,.005,.006]
        anchor[i,:,:3]=rgb;anchor[i,:,3]=visible
        hashes[name]=digest(path)
    np.save(out/'anchors.npy',anchor)
    store(out/'anchors.json',dict(sha256=digest(out/'anchors.npy'),source=hashes,
        ids=digest(asset/'ids.npy'),rig=digest(rig/'rig.json')))
if __name__=='__main__':make(*map(Path,sys.argv[1:]))
