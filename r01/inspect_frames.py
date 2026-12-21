"""Encode offline diagnostic attachments and compare corresponding regions."""
from pathlib import Path
import sys,json,numpy as np,OpenEXR
from PIL import Image
out,ref=map(Path,sys.argv[1:3])
stats=[]
for k in range(5):
    def read(ext):
        a=np.fromfile(out/f'{k}.{ext}',dtype='f').reshape(1080,1920,4)
        assert np.isfinite(a).all()
        return a
    a=read('rgba')
    linear=read('linear')
    c=np.clip(a[:,:,:3],0,1)
    s=np.where(c<.0031308,12.92*c,1.055*c**(1/2.4)-.055)
    rgb=np.rint(s*255).astype('uint8')
    Image.fromarray(rgb).save(out/f'view{k}.png')
    truth=OpenEXR.File(str(ref/f'{k}.exr')).channels()
    target=next(v.pixels[:,:,:3] for v in truth.values() if v.pixels.ndim==3)
    display=np.asarray(Image.open(ref/f'{k}.png').convert('RGB'))/255
    mask=(a[:,:,3]>.5)|(abs(display-display[0,0]).max(2)>.06)
    row={}
    for name,region in [('union',mask),('hair',np.s_[:290,550:1370]),('eyes',np.s_[434:504,810:1110]),('skin',np.s_[510:610,835:1090])][:4 if k==0 else 1]:
        row[name]=[float(abs(linear[:,:,:3]-target)[region].mean()),float(abs(s-display)[region].mean())]
    print(k,row)
    stats.append(row)
(out/'metrics.json').write_text(json.dumps(stats,indent=2)+'\n')
