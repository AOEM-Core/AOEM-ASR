"""Post-hoc comparison only. No changes to the sealed player."""
import sys,os,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p05b'))
from study import load,motion,layers,regions,np,p3

def check():
    asset=Path(os.environ['ASR_CACHE'])/'EyeSeal03'
    src=p3/'EyeBlind02'
    pixels=np.empty((1080,1920,4),'f')
    rows=[]
    with load(asset) as f:
        base=f.rules[:]
        assert base[5]==4
        for i in range(27):
            a,_=layers(src/f'b{i}.exr')
            target=a['Combined'][:,:,:3]
            masks=regions(a)
            row={'i':i}
            for key,mode in [('auto',9),('wrap',7),('mouth_wrap',9),('optical_eye',9)]:
                f.rules=base[:]
                if key=='mouth_wrap':f.rules[5]=7
                if key=='optical_eye':f.rules[7]=1
                f.draw(f.controls(motion(i),mode),pixels)
                assert np.isfinite(pixels).all()
                err=abs(pixels[:,:,:3]-target).mean(2)
                row[key]={k:float(err[masks[k]].mean()) for k in ('eyes','globe','lips','mouth','skin') if masks[k].any()}
            rows.append(row)
    for k in ('eyes','globe','lips','mouth','skin'):
        print(k,[np.mean([r[p][k] for r in rows if k in r[p]]) for p in list(rows[0])[1:]])
    Path(sys.argv[1]).write_text(json.dumps(rows,indent=2)+'\n',newline='\n')

if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    check()
