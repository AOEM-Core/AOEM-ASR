"""Reconstruct preselection and decompose regret without private assets."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from multi import *
from replay_k import matching


def main():
    d=report('M-before')
    matching(infer(d),d['multi'])
    data=train()
    names=data[0]
    x=np.array([features(p['probe'],s) for p,s in zip(d['probes'],d['soft'],strict=True)])
    for subset in (FIVE,names):
        times=[]
        for i in range(110):
            start=time.perf_counter_ns()
            rank(data,x,subset)
            if i>=10:
                times.append((time.perf_counter_ns()-start)/1.e6)
        print(len(subset),'CPU ms',np.percentile(times,[50,95]))
    print('all forecasts ms',d['seconds']*1000)
    if '--before' in sys.argv:
        return
    y=scores(report('M-held'),names)
    best=y.min(1)
    assert y.shape==(8,13) and np.isfinite(y).all()
    for i,row in enumerate(y):
        print(i+1,names[row.argmin()],round(row.min(),5))
    def show(label,chosen,floor):
        regret=(np.array([row[names.index(n)] for n,row in zip(chosen,y,strict=True)])-best)*100
        assert np.all(regret>=floor-1e-10)
        print(label,np.round([regret.mean(),regret.max(),regret[1::2].mean(),floor.mean(),
                              (regret-floor).mean()],5),sum(regret<1e-10),' '.join(chosen))
    for subset in (['exp','field1'],FIVE,names):
        idx=[names.index(n) for n in subset]
        rows=y[:,idx]
        floor=(rows.min(1)-best)*100
        show('oracle'+str(len(idx)),[subset[j] for j in rows.argmin(1)],floor)
        if len(idx)==2:
            show('L',d['picks'],floor)
            continue
        forecasts=d['multi'][str(len(idx))]
        a,b=np.triu_indices(len(idx),1)
        pairs=np.array([p['votes'] for p in forecasts])
        u=np.array([p['risk'] for p in forecasts])
        real=rows[:,a]-rows[:,b]
        for v in [pairs,u[:,a]-u[:,b]]:
            print('order',int(np.sum(v*real>0)),real.size)
        print('cycles, conflicts, rejects',*[sum(p[k] for p in forecasts) for k in ['cycles','conflicts','reject']])
        for k in ['pair','uniform','guard']:
            choices=[(base if f['reject'] else f['pair']) if k=='guard' else f[k]
                     for f,base in zip(forecasts,d['picks'],strict=True)]
            show(k,choices,floor)


if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    main()
