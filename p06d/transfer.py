"""Offline same-family transfer. Synthetic inputs only. Requires the pinned local reference."""
from ggx import extract, ROOT
import json,sys,time
from pathlib import Path
import numpy as np

def run(out):
    out.mkdir()
    ref=extract(out)
    _,sample=ref
    parent=json.loads((ROOT/'reports/P06D-gpu.json').read_text())['pick']
    shape=parent['power'],parent['degree']
    tasks=[]
    for i,r in enumerate([.32,.44,.62,.76,.91,None]):
        rng=np.random.default_rng(23071+i)
        axis=i%2
        X=rng.random((2,1600),dtype='f')
        a=(.3+.65*X[1-axis])**4 if r is None else np.float32(r**4)
        y=sample(X[axis],a).astype('d')
        # 64 training, 512 development in four blocks. Seal every decision before scoring.
        train=slice(0,64)
        dev=slice(64,576)
        test=slice(576,None)
        pool=[(p,d,j) for p in [1.,.5,-1.,-.5] for d in range(1,10) for j in range(2)]
        rng.shuffle(pool)
        plans={'cold':[], 'rebind':[(*shape,j) for j in range(2)], 'wrong':[(*shape,1-axis)]}
        selected=[]
        for name,first in plans.items():
            order=first+[k for k in pool if k not in first]
            assert len(set(order))==len(order)==72
            best=None
            start=time.perf_counter()
            for count,(p,d,j) in enumerate(order,1):
                x=X[j].astype('d')
                coeff=np.polynomial.polynomial.polyfit(x[train],y[train]**p,d)
                z=np.polynomial.polynomial.polyval(x[dev],coeff)
                if np.all(z>0):
                    score=float(np.max(abs(z**(1/p)/y[dev]-1).reshape(4,-1).mean(1)))
                    if best is None or score<best[0]:best=(score,p,d,j,coeff)
                if count in (4,12,36,72):
                    selected.append((name,count,best,1000*(time.perf_counter()-start)))
        rows=[]
        for name,count,best,ms in selected:
            if best is None:
                rows.append(dict(arm=name,budget=count,ms=ms,status='no_candidate'))
                continue
            score,p,d,j,coeff=best
            z=np.polynomial.polynomial.polyval(X[j,test].astype('d'),coeff)
            err=float(abs(z**(1/p)/y[test]-1).mean()) if np.all(z>0) else None
            rows.append(dict(arm=name,budget=count,ms=ms,dev=score,relative_mae=err,
                             program=[p,d,j],accepted=score<1e-4))
        tasks.append(dict(roughness=r,axis=axis,rows=rows))
    for budget in [4,12,36,72]:
        for arm in plans:
            group=[r for t in tasks[:-1] for r in t['rows'] if r['budget']==budget and r['arm']==arm]
            print(budget,arm,sum(r.get('accepted',False) for r in group),
                  sum(r.get('relative_mae') is not None and r['relative_mae']<1e-4 for r in group))
    print('dynamic',sum(r.get('accepted',False) for r in tasks[-1]['rows']))
    (out/'transfer.json').write_text(json.dumps(tasks,indent=2,allow_nan=False)+'\n',newline='\n')

if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    run(Path(sys.argv[1]))
