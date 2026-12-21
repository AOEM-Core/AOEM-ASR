"""Generic bounded basis discovery. Programs consume ordered, anonymous scalar columns."""
import numpy as np
import itertools,time
from collections import Counter

POWERS=(1.,.5,-1.,-.5)
EPS=1e-4

def matrix(X,terms):
    if not np.isfinite(X).all():raise ValueError('nonfinite input')
    with np.errstate(all='raise'):
        cols=[]
        for term in terms:
            col=np.ones(X.shape[1])
            for k,p in enumerate(term):
                if p<0 and np.min(abs(X[k]))<1e-6:raise ValueError('inverse domain')
                if p:col*=X[k]**p
            cols.append(col)
        M=np.column_stack(cols)
        if not np.isfinite(M).all() or abs(M).max()>1e30:raise ValueError('range')
        return M

def predict(program,X):
    with np.errstate(all='raise'):
        M=matrix(X,program['terms'])
        z=M@program['coeff']
        if z.min()<=1e-12:raise ValueError('response domain')
        v=z**(1/program['power'])
        if not np.isfinite(v).all() or v.max()>1e30:raise ValueError('range')
        return v

def terms_for(kind,j):
    left=range(-2,3) if kind=='signed' else range(5)
    grid=itertools.product(left,range(3)) if kind!='single' else itertools.product(range(10),[0])
    return [(b,a) if j else (a,b) for a,b in grid]

def fit(X,y,p,terms,cost,sparse=False,ntrain=64):
    cost['columns']+=len(terms)
    M=matrix(X,terms)
    def solve(A):
        cost['fit']+=1
        c,_,rank,_=np.linalg.lstsq(A[:ntrain],y[:ntrain]**p,rcond=None)
        if rank<len(c):raise ValueError('rank')
        return c
    c=solve(M)
    if sparse:
        scale=abs(c)*np.linalg.norm(M[:ntrain],axis=0)
        keep=scale>=max(scale)*1e-5
        if not keep.all():
            M=M[:,keep]
            terms=[t for t,k in zip(terms,keep) if k]
            c=solve(M)
    cost['eval']+=1
    z=M@c
    if z.min()<=1e-12:raise ValueError('sign')
    with np.errstate(all='raise'):
        e=abs(z[ntrain:]**(1/p)/y[ntrain:]-1)
    return dict(terms=terms,coeff=c.tolist(),power=p,dev=float(e.reshape(4,-1).mean(1).max()))

def trial(X,y,pool,mode,history,axis,ntrain=64):
    # Axis is only disclosed to deliberately disadvantaged D and E.
    start=time.perf_counter()
    counts=Counter(retrieval=0,bind=0,columns=0,fit=0,eval=0)
    order=list(pool)
    if mode in 'BCDEF':
        counts['retrieval']+=1
        parent=history['power'] if mode!='F' else 1.
        if mode=='B':
            order=[('parent',parent,j) for j in range(2)]
        elif mode=='E':
            order=[k for k in pool if k[2]!=axis]
        else:
            # Extend the parent response along a second input with both general dictionaries.
            prior=[k for k in pool if k[1]==parent and (mode!='D' or k[2]!=axis)]
            order=prior+[k for k in pool if k not in prior]
    if mode in ('single','poly','signed'):order=[k for k in pool if k[0]==mode]
    if mode=='sparse':order=[k for k in pool if k[0]!='single']
    best=first=None
    rows=[]
    for index,(kind,p,j) in enumerate(order):
        # At most 1 binding, 15 columns, 2 fits, 1 evaluation. Charge actual operations.
        if sum(counts.values())+19>460:break
        counts['bind']+=1
        try:
            terms=terms_for(kind,j)
            if kind=='parent':terms=[(0,k) if j else (k,0) for k in range(history['degree']+1)]
            v=fit(X,y,p,terms,counts,mode not in ('single','poly','signed','B'),ntrain)
            if best is None or v['dev']<best['dev']:best=dict(v,family=kind,slot=j)
            if first is None and best['dev']<EPS:first=sum(counts.values())
        except (ValueError,FloatingPointError):counts['invalid']+=1
        rows.append((sum(counts.values()),best,dict(counts),1000*(time.perf_counter()-start)))
    return rows,first

def score(program,X,y):
    if program is None:return None
    try:return float(abs(predict(program,X)/y-1).mean())
    except (ValueError,FloatingPointError):return None

def original(X,y,Z,t):
    start=time.perf_counter()
    counts=Counter()
    best=None
    for j,p,d in itertools.product(range(2),POWERS,range(1,10)):
        counts['bind']+=1
        try:
            v=fit(X,y,p,[(0,k) if j else (k,0) for k in range(d+1)],counts)
            if not best or v['dev']<best['dev']:best=v
        except (ValueError,FloatingPointError):counts['invalid']+=1
    return dict(ms=1000*(time.perf_counter()-start),counts=dict(counts),err=score(best,Z,t))

def run(sample,seed,hist,task=None):
    rng=np.random.default_rng(seed)
    axis=seed%2
    def batch(n):
        X=rng.random((2,n))
        X[axis]=.30+.65*X[axis]
        if task:return X,task(X[axis],X[1-axis])
        return X,sample(X[1-axis],X[axis]**4).astype(float)
    X,y=batch(576)
    pool=list(itertools.product(['single','poly','signed'],POWERS,[0,1]))
    rng.shuffle(pool)
    modes=list('ABCDEF')+['single','poly','signed','sparse']
    rng.shuffle(modes)
    frozen={m:trial(X,y,pool,m,hist,axis if m in 'DE' else None) for m in modes}
    Z,t=batch(1024)
    results={}
    for m,(rows,first) in frozen.items():
        record={'first_dev_cost':first}
        for limit in (80,460):
            cost,best,counts,ms=next(row for row in reversed(rows) if row[0]<=limit)
            err=score(best,Z,t)
            record[str(limit)]=dict(cost=cost,counts=counts,ms=ms,err=err,
                ok=bool(best and best['dev']<EPS and err is not None and err<EPS),
                choice=[best['family'],best['power'],best['slot'],len(best['terms'])] if best else None)
        results[m]=record
    return dict(seed=seed,role=axis,arms=results,legacy=original(X,y,Z,t))
