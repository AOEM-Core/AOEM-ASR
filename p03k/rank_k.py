"""Offline ranking from candidate pair responses. No rendering or file access."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p03j'))
from selector_j import WEIGHTS,LIMIT,equal

# Label-independent feature units. P95, peak, coverage, and finite differences
# use the same units for both programs. Columns 21..23 are signed/absolute gaps.
UNIT=np.array([1,1,.8,.4,1,1,1,.05,.04,.06,.08]+[.004,.007,.01,.18,.00015]*2+[.15,.002,.002])
CENTER=np.array([0,0,1,0,0,0,0,.2,0,-.7,-.2]+[.012,.02,.025,.16,0]*2+[0,0,0])
BANK={'pose':[0,1,2,3,4,5,6,7,8,9,10],
      'pair':[0,1,2,3,4,11,12,13,14,15,16,17,18,19,20,21,22,23],
      'full':list(range(24))}
GRID=[(kind,h,l) for kind in BANK for h in (.55,1.,2.) for l in (.01,.15,.8)]
PROGRAMS=13


def stack(tracks,labels):
    f=[];m=[];scale=[];change=[];a=[];b=[];ids=[];phases=[]
    for r in tracks:
        x=np.asarray(r['probe'],float)
        if x.shape not in ((16,24),(24,24)) or not np.isfinite(x).all():
            raise ValueError('invalid observations')
        z=(x-CENTER)/UNIT
        f.append(z)
        m.append(np.column_stack([z[:-1],z[1:],np.diff(z,axis=0)]))
        # Signed multiplier for per-frame errors. A program gap of zero implies a tied loss.
        w=x[:,21]
        scale.append(w)
        change.append(np.sqrt(w[:-1]**2+w[1:]**2))
        if labels:
            t=np.asarray(r['steps'])
            assert t.shape==(len(x),PROGRAMS,6)
            a.append(t[:,:,:2].reshape(len(x),-1))
            b.append(np.column_stack([t[:-1,:,2:].reshape(len(x)-1,-1),r['signal']]))
        phases.extend([r.get('phase')]*(len(x)-1))
        ids.extend([r.get('phase')]*len(x))
    return [(np.vstack(f),np.array(ids),np.concatenate(scale),np.vstack(a) if labels else None),
            (np.vstack(m),np.array(phases),np.concatenate(change),np.vstack(b) if labels else None)]


def kernel(x,t,mode,h):
    ix=[i+k for k in range(0,x.shape[1],24) for i in BANK[mode]]
    u,v=t[:,ix],x[:,ix]
    ab=u@v.T/len(ix)
    dist=(u*u).mean(1)[:,None]+(v*v).mean(1)-2*ab
    return 1+.2*ab+np.exp(-np.maximum(0,dist)/(2*h*h))


def solve(train,test,theta,holdout=False):
    """Grouped out-of-fold predictions by exact deletion of each block in kernel ridge."""
    mode,h,lam=theta
    results=[]
    for j,((x,g,w,y),(t,_,wt,_)) in enumerate(zip(train,test,strict=True)):
        width=2 if j==0 else 4
        # Supervise paired loss gap / modulation. Downweight ill-conditioned near-ties.
        delta=y[:,3*width:4*width]-y[:,width:2*width]
        if mode=='pose':
            w=np.ones(len(x));wt=np.ones(len(t))
        target=np.column_stack([y,delta*(w/(w*w+.015**2))[:,None]])
        a=kernel(x,x,mode,h)
        a.flat[::len(a)+1]+=lam/(20*len(set(g))*equal(g))
        if holdout:
            inv=np.linalg.inv(a)
            c=inv@target
            pred=np.empty_like(target)
            for key in set(g):
                at=np.flatnonzero(g==key)
                pred[at]=target[at]-np.linalg.solve(inv[np.ix_(at,at)],c[at])
        else:
            pred=kernel(x,t,mode,h)@np.linalg.solve(a,target)
        pred[:,-width:]*=wt[:,None]
        assert np.isfinite(pred).all()
        results.append(pred)
    return results


def support(tracks):
    a=b=0
    for r in tracks:
        n=len(r['probe'])
        for i in range(0,n-15,4):
            yield slice(a+i,a+i+16),slice(b+i,b+i+15),r,i
        a+=n
        b+=n-1


def summarize(pred,tracks,cost):
    rows=[]
    for f,m,r,i in support(tracks):
        a=pred[0][f].mean(0)
        b=pred[1][m].mean(0)
        t=np.column_stack([a[:26].reshape(13,2),b[:52].reshape(13,4),cost])
        # The denominator model has a positive floor only for inference.
        t=np.maximum(t,0)
        denom=np.maximum(t[0],[1e-4,1e-4,1e-4,.05,1e-4,.001,.001])
        scores=t/denom@WEIGHTS
        parts=np.r_[a[-2:],b[-4:],cost[3]-cost[1]]/denom*WEIGHTS
        rows.append((scores,parts,pred[1][m,52]))
    return tuple(map(np.array,zip(*rows)))


def truth(tracks,cost):
    rows=[]
    for _,_,r,i in support(tracks):
        v=np.asarray(r['steps'])[i:i+16]
        t=np.column_stack([v[:,:,:2].mean(0),v[:-1,:,2:].mean(0),cost])
        rows.append((t/t[0]@WEIGHTS,(t[3]-t[1])/t[0]*WEIGHTS,r['signal'][i:i+15],r['phase']))
    return tuple(map(np.array,zip(*rows)))


def choose(data):
    tracks=data['tracks'];cost=data['cost']
    assert data['names'][:4]==['p03','exp','rational','field1']
    train=stack(tracks,True)
    obs,actual,signal,g=truth(tracks,cost)
    wt=equal(g)
    score=actual.sum(1)
    pool=[]
    for theta in GRID:
        forecasts,parts,trend=summarize(solve(train,train,theta,True),tracks,cost)
        gap=parts.sum(1)
        error=(gap<0)!=(score<0)
        regret=abs(score)*error
        missed=(np.sign(signal)!=np.sign(trend)).mean(1)
        value=wt@(regret+.15*abs(score-gap)+.004*error+.002*missed)+.1*regret.max()
        pool.append((dict(theta=list(theta),objective=float(value),regret=float(wt@regret),
                          sign=float(1-wt@error),trend=float(1-wt@missed),
                          delta_mae=float(wt@abs(score-gap)),worst=float(regret.max())),
                     forecasts,gap))
    pool.sort(key=lambda r:(round(r[0]['objective'],12),r[0]['theta']))
    best=next(r for r in pool if r[0]['theta'][0]!='pose')
    # One-sided safety offsets from out-of-phase predictions. Preserve the event at 1.03.
    thresholds=[]
    for n in range(1,len(cost)):
        def alarm_cost(offset):
            flag=best[1][:,n]+offset>LIMIT
            bad=obs[:,n]>LIMIT
            return wt@(4*(bad&~flag)+1*(flag&~bad))+offset
        thresholds.append(min([k*.005 for k in range(13)],key=alarm_cost))
    return dict(grid=[v[0] for v in pool],theta=best[0]['theta'],
                pose=next(r[0]['theta'] for r in pool if r[0]['theta'][0]=='pose'),
                reject=float(.25*np.median(abs(best[2]-score))),alarm=thresholds)


def forecast(data,probes,policy):
    tracks=data['tracks'];cost=data['cost']; names=data['names']
    # Only numerical probes are accepted. Selection never sees held-out outcomes.
    if any(set(p)!={'probe'} for p in probes):
        raise ValueError('unrecognized decision input')
    test=stack(probes,False)
    def run(training,theta):
        return summarize(solve(stack(training,True),test,theta),probes,cost)
    pred,parts,signed=run(tracks,policy['theta'])
    _,pose,_=run(tracks,policy['pose'])
    gap=parts.sum(1)
    omitted=np.array([run([t for t in tracks if t['phase']!=g],policy['theta'])[1].sum(1)
                      for g in sorted(set(r['phase'] for r in tracks))])
    votes=((omitted<0)==(gap<0)).mean(0)
    result=[]
    for i,d in enumerate(gap):
        raw='field1' if d<0 else 'exp'
        reject=bool(votes[i]<.8 or abs(d)<policy['reject'])
        alarms=lambda extra:[name for name,y in zip(names[1:],pred[i,1:]+extra,strict=True) if y>LIMIT]
        result.append(dict(raw=raw,pick='exp' if reject else raw,reject=reject,votes=float(votes[i]),
                           pose=float(pose[i].sum()),parts=parts[i].tolist(),gap=float(d),
                           trend=signed[i].tolist(),scores=pred[i].tolist(),
                           alerts=alarms(policy['alarm']),uncalibrated=alarms(0.)))
    return result
