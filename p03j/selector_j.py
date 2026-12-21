"""Pure segment-level prediction. No renderer, file or reference access."""
import itertools
import numpy as np

WEIGHTS=np.array([.22,.26,.21,.07,.08,.06,.10])
LIMIT=1.03
CAP=.18
SLICES={'start':slice(0,6),'motion':slice(6,18),'proxy':slice(18,28),
        'controls':slice(0,18),'all':slice(None)}
GRID=list(itertools.product(SLICES,(.4,.8,1.6),(0.,.5,1.)))
MODES=('equal',*SLICES)


def losses(y):
    names=list(y)
    values=np.asarray([y[n] for n in names],float)
    base=values[names.index('p03')]
    if values.shape!=(13,7) or not np.isfinite(values).all() or (values<0).any() or (base<=0).any():
        raise ValueError('invalid aggregate losses')
    z=(values/base-1)*WEIGHTS
    return 1+z.sum(1),np.maximum(z,0).sum(1)


def matrix(dev):
    if any(list(r['values'])!=list(dev[0]['values']) for r in dev):
        raise ValueError('inconsistent program order')
    x=np.asarray([r['x'] for r in dev],float)
    if x.shape!=(len(dev),28) or not np.isfinite(x).all():
        raise ValueError('invalid features')
    y,d=np.stack([losses(r['values']) for r in dev],axis=1)
    groups=np.array([r['phase'] for r in dev])
    return list(dev[0]['values']),x,y,d,groups


def equal(groups):
    _,inv,c=np.unique(groups,return_inverse=True,return_counts=True)
    return 1./(len(c)*c[inv])


def kernel(x,groups,test,kind,width):
    # All slices of one phase (including both speeds) share the same cap.
    prior=equal(groups)
    if kind=='equal':
        return np.broadcast_to(prior,(len(test),len(x)))
    spread=np.maximum(.001,np.sqrt(prior@((x-prior@x)**2)))
    delta=((test[:,None,:]-x[None,:,:])/spread)[:,:,SLICES[kind]]
    dist=(delta**2).mean(2)
    w=prior*np.exp(-np.minimum(dist/(2*width**2),40.))
    keys,inv=np.unique(groups,return_inverse=True)
    if CAP*len(keys)<1:
        raise ValueError('too few independent phases for cap')
    masses=w@(keys[None,:]==groups[:,None])
    clipped=np.zeros_like(masses,dtype=bool)
    for _ in range(len(keys)):
        pool=np.where(clipped,0.,masses)
        q=pool*((1-CAP*clipped.sum(1))/pool.sum(1))[:,None]
        more=q>CAP
        if not more.any():
            break
        clipped|=more
    weights=w*(np.where(clipped,CAP,q)/masses)[:,inv]
    if not np.allclose(weights.sum(1),1):
        raise ArithmeticError('normalization')
    return weights


def predict(dev,features,theta):
    # Only numeric controls/proxies are accepted here, never validation records.
    kind,width,penalty=theta
    names,x,y,d,groups=matrix(dev)
    t=np.asarray(features,float)
    if t.ndim!=2 or t.shape[1]!=28 or not np.isfinite(t).all():
        raise ValueError('decision requires 28 observable quantities')
    w=kernel(x,groups,t,kind,width)
    estimate=w@y
    risk=estimate+penalty*(w@d)
    phases=sorted(set(groups))
    out=[]
    for i,row in enumerate(risk):
        order=sorted((n for n in names if n!='p03'),key=lambda n:(row[names.index(n)],n))
        pred=dict(zip(names,estimate[i].tolist()))
        out.append(dict(pick=order[0],order=order,forecast=pred,
                        risk=dict(zip(names,row.tolist())),alerts=[n for n in order if pred[n]>LIMIT],
                        mass={str(g):float(w[i,groups==g].sum()) for g in phases}))
    return out


def fit(dev):
    names,x,y,d,groups=matrix(dev)
    auto=[j for j,n in enumerate(names) if n!='p03']
    truth=y[:,auto]
    scores=[]
    errors={theta:np.empty((len(x),4)) for theta in GRID}
    for g in sorted(set(groups)):
        keep=groups!=g
        target=truth[~keep]
        alert=target>LIMIT
        for kind in SLICES:
            for width in (.4,.8,1.6):
                w=kernel(x[keep],groups[keep],x[~keep],kind,width)
                p=w@truth[keep]
                sev=w@d[keep][:,auto]
                for penalty in (0.,.5,1.):
                    r=p+penalty*sev
                    idx=[min(range(len(row)),key=lambda j:(row[j],names[auto[j]])) for row in r]
                    regret=target[np.arange(len(r)),idx]-target.min(1)
                    errors[kind,width,penalty][~keep]=np.column_stack([
                        regret,abs(p-target).mean(1),((p>LIMIT)&~alert).mean(1),
                        ((p<=LIMIT)&alert).mean(1)])
    # Give each independent phase one vote even with two speeds or multiple windows.
    for theta,err in errors.items():
        m,mae,fp,fn=equal(groups)@err
        worst=err[:,0].max()
        objective=.65*m+.35*worst+.05*mae+.01*fp+.02*fn
        scores.append(dict(theta=list(theta),loss=float(objective),mean=float(m),worst=float(worst),
                           mae=float(mae),fp=float(fp),fn=float(fn)))
    return sorted(scores,key=lambda v:(round(v['loss'],12),v['theta']))


def deletion(dev,theta,features):
    # Delete a complete trajectory, also delete the shared seed when speeds are paired.
    result={}
    for field in ('track','phase'):
        for k in sorted({r[field] for r in dev}):
            left=[r for r in dev if r[field]!=k]
            refit=fit(left)[0]['theta']
            def picks(t):
                return [p['pick'] for p in predict(left,features,t)]
            result[field+'_'+k]=dict(fixed=picks(theta),refit=picks(refit),theta=refit)
    return result


def select(dev,features):
    grid=fit(dev)
    theta=grid[0]['theta']
    ablation={'equal':['equal',1.,0.]}
    for m in SLICES:
        ablation[m]=next(v['theta'] for v in grid if v['theta'][0]==m)
    return dict(cv=grid,theta=theta,settings=ablation,conditional=predict(dev,features,theta),
                ablations={m:predict(dev,features,t) for m,t in ablation.items()},
                deleted=deletion(dev,theta,features))
