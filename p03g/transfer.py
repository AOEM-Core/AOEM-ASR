"""P03G transfer of shared response structure to a held-out nose patch.
No material, rig, compiled scene or device state is modified.
"""
from pathlib import Path
import sys, itertools, random, time
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root/'p03d'),str(root/'p03e')]
from data_d import camera, raw, read, layers, digest, spec, store, p3
from discover import field, transform
out=p3/'Compiler/G01/Nose'
lip=p3/'Compiler/F01/exp/params.json'
freeze=out/'lock.json'
clock=time.perf_counter
def frames(paths,count):
    obs=[]; meta=[]
    for f in paths:
        row=read(f.with_suffix('.json'))
        assert row['exr_sha256']==digest(f)
        a,_=layers(f)
        v=camera(row['yaw'])
        x,y,z=[1000*a['Position.'+k] for k in 'XYZ']
        m=(a['Object Index.X']==1)&(np.abs(x-.5)<4.2)&(y< -95)&(z>770.5)&(z<775)
        n=np.stack([a['Normal.'+k][m] for k in 'XYZ'],axis=-1)
        ok=np.flatnonzero((np.linalg.norm(n,axis=1)>.99)&(n@v>.18))
        assert len(ok)>=count,(f,len(ok))
        take=ok[np.linspace(0,len(ok)-1,count,dtype=int)]
        obs.append(np.column_stack([raw(n[take],v,row['suns']),spec(a)[m][take]]))
        meta.append([f.stem,row['exr_sha256'],len(ok),row['seconds_with_exr']])
    arr=np.asarray(obs)
    assert np.isfinite(arr).all()
    return arr,meta

def matrix(obs,ops):
    columns=[np.ones(len(obs))]
    for key,p,f in ops:
        columns.append((obs[:,9:18:4]*transform(field(obs,key),p,f)).sum(1))
    return np.column_stack(columns)

def fit(obs,ops):
    # Three-column nonnegative ridge, exact active set enumeration.
    X=matrix(obs,ops)
    g=X.T@X/len(obs)+1.e-6*np.eye(3)
    c=X.T@obs[:,18:]/len(obs)
    best=np.zeros(3)
    w=np.zeros_like(c)
    for mask in range(1,8):
        ix=[i for i in range(3) if mask>>i&1]
        z=np.zeros_like(c)
        z[ix]=np.linalg.solve(g[np.ix_(ix,ix)],c[ix])
        score=(z*(g@z-2*c)).sum(0)
        select=(z.min(0)>=0)&(score<best)
        best[select]=score[select]
        w[:,select]=z[:,select]
    return dict(ops=ops,weights=w.tolist())

def error(obs,model):
    flat=obs.reshape(-1,21)
    pred=matrix(flat,model['ops'])@model['weights']
    return np.abs(pred-flat[:,18:]).reshape(len(obs),-1).mean(1)

def proposals(seed_ops=None):
    # Same exponential family and two terms. A knows no direction or coefficient from the source.
    rng=random.Random(516730)
    pool=[(a,b,c,r,u,s) for a,b,c in itertools.permutations(range(3))
          for r,u,s in itertools.product([1,-1,2,-2,.5,-.5],[False,True],[1,-1])
          if r!=1 or b<c]
    def op():return [rng.choice(pool),2**rng.uniform(0,5),'exp']
    for i in range(64):
        if seed_ops is None:yield [op(),op()]
        elif i==0:yield seed_ops
        else:
            ops=list(seed_ops)
            j=i%2
            key,p,f=ops[j]
            if i%3==0:ops[j]=op()
            elif i%3==1:ops[j]=[key,p*2**rng.uniform(-1,1),f]
            else:
                new=list(key)
                new[3]*=2**rng.uniform(-1,1)
                ops[j]=[new,p,f]
            yield ops

def sweep(train,dev,seed):
    start=clock()
    curve={}
    best=np.inf
    for i,ops in enumerate(proposals(seed),1):
        candidate=fit(train.reshape(-1,21),ops)
        mae=float(error(dev,candidate).mean())
        if mae<best:best=mae;chosen=dict(program=candidate,index=i,dev=mae)
        if i in (1,4,16,64):curve[str(i)]=dict(chosen,seconds=clock()-start)
    return curve

def prepare():
    assert not freeze.exists()
    start=clock()
    train,tm=frames([p3/'Light03'/f'flow{k:02}.exr' for j in [0,4,2,6] for k in range(j,48,8)],128)
    dev,dm=frames([p3/'Design03F'/f'random{k}.exr' for k in range(12)],128)
    load_seconds=clock()-start
    source=read(lip)
    b=dict(ops=source['ops'],weights=source['weights'])
    start=clock()
    err=float(error(dev,b).mean())
    curves={'B':{'0':{'0':dict(program=b,dev=err,index=0,seconds=clock()-start)}},'A':{},'C':{}}
    for size in (6,12,24):
        for arm in ('A','C') if size!=12 else ('C','A'):
            curves[arm][str(size)]=sweep(train[:size],dev,None if arm=='A' else b['ops'])
    target=1.10*min(curves[a]['24']['64']['dev'] for a in 'AC')
    out.mkdir(exist_ok=False)
    store(freeze,dict(script=digest(Path(__file__)),source=digest(lip),curves=curves,
          threshold=target,train=tm,dev=dm,load_seconds=load_seconds))
    print(digest(freeze),target,load_seconds)
    for arm,rows in curves.items():
        for size,curve in rows.items():
            print(arm,size,[round(item['dev'],8) for item in curve.values()],list(curve.values())[-1]['seconds'])

def test():
    lock=read(freeze)
    assert lock['script']==digest(Path(__file__)) and lock['source']==digest(lip)
    d=p3/'Blind03G'
    assert read(d/'complete.json')['source_unchanged']
    assert freeze.stat().st_mtime_ns<(d/'plan.json').stat().st_mtime_ns
    ids=[t[0] for t in read(d/'plan.json')['tasks']]
    assert len(ids)==len(set(ids))==24
    start=clock()
    obs,meta=frames([d/(i+'.exr') for i in ids],512)
    loaded=clock()-start
    assert not {r[1] for r in meta}&{r[1] for r in lock['train']+lock['dev']}
    results={}
    for arm,rows in lock['curves'].items():
        buf=[]
        for size,curve in rows.items():
            for trials,item in curve.items():
                start=clock()
                scores=error(obs,item['program'])
                elapsed=clock()-start
                count=int(size)
                refs=lock['train'][:count]+lock['dev'] if arm!='B' else []
                buf.append(dict(train=count,dev=12 if arm!='B' else 0,searches=int(trials),seconds=item['seconds'],
                    equivalent_cycles_s=sum(r[3] for r in refs),mae=float(scores.mean()),scores=scores.tolist(),
                    inference_s=elapsed,hit=bool(scores.mean()<=lock['threshold'])))
        results[arm]=buf
        print(arm,buf[-1]['mae'],buf[-1]['seconds'],buf[-1]['equivalent_cycles_s'])
        print('hit',[(z['train'],z['searches'],round(z['seconds'],4),round(z['mae'],7)) for z in buf if z['hit']])
    print('test',loaded,sum(r[3] for r in meta))
    store(out/'blind.json',dict(results=results,lock=digest(freeze),observations=meta,load_seconds=loaded))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run with assertions')
    {'prepare':prepare,'test':test}[sys.argv[1]]()
