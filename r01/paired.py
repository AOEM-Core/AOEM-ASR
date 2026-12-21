"""Compare two offline render dumps against Cycles with identical masks."""
import json,sys
from pathlib import Path
import numpy as np
import OpenEXR
from PIL import Image

def pair(a,b,refs):
    rows=[]
    for i in range(5):
        out={}
        def read(path,ext):
            arr=np.fromfile(path/f'{i}.{ext}',dtype='<f4').reshape(1080,1920,4)
            if not np.isfinite(arr).all():raise ValueError('nonfinite frame')
            return arr
        target=np.asarray(Image.open(refs/f'{i}.png').convert('RGB'))/255.
        fg=np.max(abs(target-target[0,0]),axis=2)>.06
        for p in (a,b):fg|=read(p,'rgba')[:,:,3]>.5
        out['pixels']=int(fg.sum())
        exr=OpenEXR.File(str(refs/f'{i}.exr')).channels()
        truth=next(v.pixels[:,:,:3] for v in exr.values() if v.pixels.ndim==3)
        for path,key in [(a,'baseline'),(b,'candidate')]:
            img=read(path,'rgba')[:,:,:3].clip(0,1)
            s=np.where(img<.0031308,12.92*img,1.055*img**(1/2.4)-.055)
            linear=read(path,'linear')[:,:,:3]
            out[key]=dict(linear=float(np.abs(linear-truth)[fg].mean()),
                          display=float(np.abs(s-target)[fg].mean()))
        rows.append(out)
    return rows

if __name__=='__main__':
    print(json.dumps(pair(*map(Path,sys.argv[1:4])),indent=2))
