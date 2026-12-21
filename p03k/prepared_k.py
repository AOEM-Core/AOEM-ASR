"""Post-freeze acceleration check. No new ranking rules. CPU and public inputs only."""
from pathlib import Path
from time import perf_counter
import sys
import json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import numpy as np
from rank_k import choose,stack,kernel,summarize,equal,WEIGHTS,LIMIT
from replay_k import read,matching


def prepare(training,policy):
    mode,h,lam=policy['theta']
    assert mode in ('pair','full')
    out=dict(mode=mode,h=h,cost=training['cost'],names=training['names'],
             reject=policy['reject'],alarm=policy['alarm'],version='p03k.offline/1')
    for j,(x,g,w,y) in enumerate(stack(training['tracks'],True)):
        width=2 if j==0 else 4
        delta=y[:,3*width:4*width]-y[:,width:2*width]
        target=np.column_stack([y,delta*(w/(w*w+.015**2))[:,None]])
        a=kernel(x,x,mode,h)
        a.flat[::len(a)+1]+=lam/(20*len(set(g))*equal(g))
        a_inv=np.linalg.inv(a)
        coeff=a_inv@target
        # Votes need only the P03 denominator and the paired gap, not 13 programs.
        slim=np.column_stack([coeff[:,:width],coeff[:,-width:]])
        deleted=[]
        for phase in sorted(set(g)):
            at=np.flatnonzero(g==phase)
            correction=a_inv[:,at]@np.linalg.solve(a_inv[np.ix_(at,at)],slim[at])
            deleted.append(slim-correction)
        out[f'x{j}']=x
        out[f'c{j}']=np.column_stack([coeff,*deleted])
    return out


def load(path):
    with np.load(path,allow_pickle=False) as f:
        a={k:f[k] for k in f.files}
    assert a['version']=='p03k.offline/1'
    return a


def infer(a,probe):
    if any(set(p)!={'probe'} or len(p['probe'])!=16 for p in probe):
        raise ValueError('one probe per 16-frame segment required')
    full=[];base=[];gap=[]
    for j,(t,_,w,_) in enumerate(stack(probe,False)):
        width,n=(2,28) if j==0 else (4,57)
        z=kernel(a[f'x{j}'],t,str(a['mode']),float(a['h']))@a[f'c{j}']
        z[:,n-width:n]*=w[:,None]
        full.append(z[:,:n])
        slim=z[:,n:].reshape(len(t),-1,2*width)
        slim[:,:,width:]*=w[:,None,None]
        means=slim.reshape(len(probe),16-j,-1,2*width).mean(1)
        base.append(means[:,:,:width])
        gap.append(means[:,:,width:])
    den=np.maximum(np.concatenate(base,2),[1e-4,1e-4,1e-4,.05,1e-4,.001])
    cost=a['cost']
    omitted=np.concatenate(gap,2)/den@WEIGHTS[:6]+WEIGHTS[6]*(cost[3]-cost[1])/cost[0]
    pred,parts,trend=summarize(full,probe,cost)
    d=parts.sum(1)
    votes=((omitted<0)==(d[:,None]<0)).mean(1)
    results=[]
    for i,x in enumerate(d):
        raw='field1' if x<0 else 'exp'
        reject=bool(votes[i]<.8 or abs(x)<a['reject'])
        def alarms(margin):
            return [str(n) for n,y in zip(a['names'][1:],pred[i,1:]+margin,strict=True) if y>LIMIT]
        results.append(dict(raw=raw,pick='exp' if reject else raw,reject=reject,votes=float(votes[i]),
                            parts=parts[i].tolist(),gap=float(x),trend=trend[i].tolist(),
                            scores=pred[i].tolist(),alerts=alarms(a['alarm']),uncalibrated=alarms(0.)))
    return results


def run(path):
    src=read('P03K-groups')
    probe=[dict(probe=p['probe']) for p in src['probes']]
    expected=[{k:v for k,v in p.items() if k!='pose'} for p in src['pred']]
    policy=choose(src['training'])
    start=perf_counter()
    data=prepare(src['training'],policy)
    prep=1000*(perf_counter()-start)
    with path.open('xb') as file:
        np.savez(file,**data)
    del data,policy,src
    loaded=load(path)
    times=[]
    for i in range(35):
        start=perf_counter()
        result=infer(loaded,probe)
        elapsed=1000*(perf_counter()-start)
        if i>=5:
            times.append(elapsed)
    matching(result,expected)
    max_gap=max(abs(u['gap']-v['gap']) for u,v in zip(result,expected,strict=True))
    return dict(prepare_ms=prep,bytes=path.stat().st_size,median_ms=float(np.median(times)),
                p95_ms=float(np.quantile(times,.95)),max_gap_diff=max_gap)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    print(json.dumps(run(Path(sys.argv[1]))))
