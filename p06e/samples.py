"""Nested-prefix sample audit. No test observations enter the stopping decision."""
from family import ROOT, extract, Path, sys, json, np
from search import trial, score, POWERS, EPS, fit, terms_for, Counter, itertools

SIZES=(8,12,14,15,16,20,24,32,48,64)
LIMITS=(80,460)

def experiment(sample,seed,parent):
    rng=np.random.default_rng(seed)
    axis=seed%2
    def data(size):
        X=rng.random((2,size))
        X[axis]=.3+.65*X[axis]
        return X,sample(X[1-axis],X[axis]**4).astype(float)
    X,y=data(64)
    V,w=data(512)
    pool=list(itertools.product(['single','poly','signed'],POWERS,[0,1]))
    rng.shuffle(pool)
    decisions={}
    for n in SIZES:
        for arm in 'AC':
            rows,_=trial(np.c_[X[:,:n],V],np.r_[y[:n],w],pool,arm,parent,None,n)
            for limit in LIMITS:
                cost,best,_,_=next(row for row in reversed(rows) if row[0]<=limit)
                if best and best['dev']<EPS:
                    decisions.setdefault((arm,limit),(n,best,cost))
    # Separate offset sweep. Refit both possible roles under a shared parent power.
    tested=Counter()
    options=[]
    for j,b in itertools.product(range(2),(-.125,-.0625,0.,.0625,.125)):
        U=np.c_[X,V]
        U[j]+=b
        try:
            p=fit(U,np.r_[y,w],parent['power'],terms_for('signed',j),tested,True)
            options.append((p['dev'],j,b,p))
        except (ValueError,FloatingPointError):pass
    dev,j,b,chosen=min(options,key=lambda t:t[0])
    T,z=data(1024)
    record={'seed':seed}
    for arm,limit in itertools.product('AC',LIMITS):
        key=arm+str(limit)
        record[key]=None
        if (arm,limit) in decisions:
            n,best,cost=decisions[arm,limit]
            record[key]=dict(n=n,cost=cost,test=score(best,T,z))
    T[j]+=b
    record['offset']=dict(slot=j,shift=b,dev=dev,test=score(chosen,T,z),counts=dict(tested))
    return record

if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    out=Path(sys.argv[1])
    out.mkdir()
    _,sample=extract(out)
    parent=json.loads((ROOT/'reports/P06D-gpu.json').read_text())['pick']
    rows=[experiment(sample,int(sys.argv[2])+i,parent) for i in range(40)]
    for key in ['A80','C80','A460','C460']:
        print(key,Counter(v[key]['n'] if v[key] else None for v in rows),
              sum(bool(v[key] and v[key]['test'] is not None and v[key]['test']<EPS) for v in rows))
    print('offset',Counter(v['offset']['shift'] for v in rows))
    (out/'samples.json').write_text(json.dumps(rows,indent=2,allow_nan=False)+'\n',newline='\n')
