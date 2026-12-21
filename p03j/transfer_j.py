"""P03J offline transfer. Use a finite observation budget and seal all decisions before testing."""
from pathlib import Path
from itertools import permutations
from time import process_time_ns, perf_counter_ns
import sys
import os

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'p03i'))
import region_i as prev

g = prev.g
OUT = g.p3/'Compiler/J01/Transfer'
LOCK = OUT/'lock.json'
TEST = OUT/'test.json'
BLIND = g.p3/'Blind03J'
BANDS = {'upper':(766,774), 'lower':(744,755)}
SEEDS = tuple(range(904831,904837))
SEARCH = ('A','D','F','P','DFP')
FIXED = ('nose','lip','refitN','refitL')
STRATEGIES = FIXED+SEARCH
LIMIT = (64-len(FIXED))//len(SEARCH)
assert LIMIT*len(SEARCH)+len(FIXED)==64


def hashes():
    files = [Path(__file__),ROOT/'p03i/region_i.py',prev.LOCK, *[prev.DEST/(s+'.json') for s in prev.BANKS]]
    return {**prev.hashes(),**{f.parent.name+'/'+f.name:g.digest(f) for f in files}}


def samples(files, count):
    obs = {k:[] for k in BANDS}
    meta = []
    for f in files:
        row = g.read(f.with_suffix('.json'))
        assert g.digest(f)==row['exr_sha256']
        a,_ = g.layers(f)
        v = g.camera(row['yaw'])
        x,y,z = [1000*a['Position.'+l] for l in 'XYZ']
        skin = (a['Object Index.X']==1)&(np.abs(x-.5)>26.5)&(np.abs(x-.5)<34)&(y< -68)
        visible = {}
        for zone,(lo,hi) in BANDS.items():
            mask = skin&(z>lo)&(z<hi)
            n = np.stack([a['Normal.'+l][mask] for l in 'XYZ'],axis=-1)
            ok = (np.linalg.norm(n,axis=1)>.99)&(n@v>.18)
            sides = [np.flatnonzero(ok&((x[mask]-.5)*s>0)) for s in (-1,1)]
            visible[zone] = list(map(len,sides))
            assert min(visible[zone])>=count,(f.stem,zone)
            take = np.concatenate([s[np.linspace(0,len(s)-1,count,dtype=int)] for s in sides])
            obs[zone].append(np.column_stack([g.raw(n[take],v,row['suns']),g.spec(a)[mask][take]]))
        meta.append(dict(tag=f.stem,sha=row['exr_sha256'],visible=visible,
                         pose=[row[k] for k in ('start','end','fraction','yaw','lighting','gain')]))
    result = {k:np.stack(v) for k,v in obs.items()}
    for a in result.values():
        assert a.shape==(len(files),2*count,21) and np.isfinite(a).all()
    return result,meta


def select(choices):
    # Deterministic tie break prioritizes zero fitting, independent of noisy local clocks.
    return min(choices,key=lambda k:(choices[k]['mae'],STRATEGIES.index(k)))


def clocks():
    return np.array([process_time_ns(),perf_counter_ns()],dtype=np.int64)


def contest(train,dev,controls,bank):
    flat = train.reshape(-1,21)
    branches, timings = {}, {}
    def evaluate(name,ops):
        model = controls[name] if ops is None else g.fit(flat,ops)
        e = g.error(dev,model)
        assert np.isfinite(e).all()
        return dict(program=model,mae=float(e.mean()),frames=e.tolist())
    evaluate('nose',None)
    base = {}
    for k,ops in zip(FIXED,[None,None,controls['nose']['ops'],controls['lip']['ops']],strict=True):
        t=clocks()
        base[k]=evaluate(k,ops)
        timings[k]=(clocks()-t).tolist()
    for seed in SEEDS:
        t=clocks()
        grid=list(prev.proposals(seed,bank))
        costs={'draw':(clocks()-t).tolist()}
        assert len(grid)==64
        data = {n:[] for n in SEARCH}
        for i,row in enumerate(grid):
            for j in range(len(SEARCH)):
                arm=SEARCH[(j+i+seed)%len(SEARCH)]
                t=clocks()
                data[arm].append(evaluate(arm,row[arm]))
                costs.setdefault(arm,[]).append((clocks()-t).tolist())
        strategies={}
        for limit in (LIMIT,64):
            chosen = {}
            for k,items in data.items():
                idx = min(range(limit),key=lambda j:items[j]['mae'])
                chosen[k]=dict(items[idx],index=idx+1)
            strategies[str(limit)] = dict(search=chosen,pick=select({**base,**chosen}))
        timings[str(seed)]=costs
        branches[str(seed)]=strategies
    return dict(base=base,branches=branches),timings


def decompose(hist):
    """Counterfactual pairs. Change one of direction, response, scale or fit region at a time."""
    files = [g.p3/'Light03'/f'flow{k:02}.exr' for k in range(0,48,2)]
    nose,meta = g.frames(files,128)
    cheek,ids = prev.sample(files,64)
    assert [v[1] for v in meta]==[v['digest'] for v in ids]==[v['digest'] for v in hist['train']]
    sources = [cheek.reshape(-1,21),nose.reshape(-1,21)]
    target=hist['controls']['nose']
    def distance(z):
        return (sum(a[0]!=b[0] for a,b in zip(z,target['ops'])),
                sum(a[2]!=b[2] for a,b in zip(z,target['ops'])),
                sum(abs(np.log2(a[1]/b[1])) for a,b in zip(z,target['ops'])))
    groups={}
    for seed,arms in hist['winners'].items():
        origin=arms['DFP']['program']
        prior=min(permutations(origin['ops']),key=distance)
        group={}
        for mask in range(16):
            # Input tuple order is direction, scale, response.
            ops = [[(new if mask&flag else old)[j] for j,flag in enumerate((1,4,2))]
                   for old,new in zip(prior,target['ops'])]
            group[str(mask)] = g.fit(sources[mask>>3],ops)
        def equivalent(a,b):
            np.testing.assert_allclose(g.matrix(sources[0],a['ops'])@a['weights'],
                                       g.matrix(sources[0],b['ops'])@b['weights'],atol=1e-11,rtol=1e-10)
        equivalent(group['0'],origin)
        equivalent(group['15'],target)
        groups[seed]=group
    return groups


def build():
    t=clocks()
    prior=prev.verify()
    bank=prev.restore()
    fit,fit_ids=samples([g.p3/'Blind03I'/f'{s}{q:02}.exr' for s in 'abcd' for q in (1,10,19)],64)
    dev,dev_ids=samples([g.p3/'Rapid03I'/f'{s}{q:02}.exr' for s in 'efgh' for q in (3,12,21)],64)
    assert len({v['sha'] for v in fit_ids+dev_ids})==24
    time={'load':(clocks()-t).tolist()}
    result={}
    for zone in BANDS:
        result[zone],time[zone] = contest(fit[zone],dev[zone],prior['controls'],bank)
        print(zone,[[c[k]['pick'] for c in result[zone]['branches'].values()] for k in ('12','64')],flush=True)
    t=clocks()
    models=decompose(prior)
    time['counterfactual']=(clocks()-t).tolist()
    return dict(code=hashes(),train=fit_ids,dev=dev_ids,contest=result,attribution=models),time


def prepare():
    assert not BLIND.exists() and not OUT.exists()
    code=hashes()
    state,t=build()
    assert code==state['code'] and not BLIND.exists()
    OUT.mkdir(exist_ok=False)
    g.store(OUT/'cost.json',t)
    g.store(LOCK,dict(state,cost=g.digest(OUT/'cost.json')))
    print('locked',g.digest(LOCK))


def verify(rebuild=False):
    lock=g.read(LOCK)
    assert lock['code']==hashes() and lock['cost']==g.digest(OUT/'cost.json')
    if rebuild:
        state,_=build()
        assert lock==dict(state,cost=lock['cost'])
        print('all proposals, fitted programs and picks reproduced',g.digest(LOCK))
    return lock


def test(audit=False):
    lock=verify()
    f=BLIND/'plan.json'
    assert LOCK.stat().st_mtime_ns<f.stat().st_mtime_ns
    assert g.read(BLIND/'complete.json')==dict(count=96,source_unchanged=True)
    tasks=g.read(f)['tasks']
    assert len(set(v[0] for v in tasks))==len(tasks)==96
    obs,meta=samples([BLIND/(k+'.exr') for k,*_ in tasks],128)
    assert not any(a[k]==b[k] for k in ('sha','pose') for a in meta for b in lock['train']+lock['dev'])
    out={}
    def score(patch,model):
        v=g.error(patch,model)
        assert np.isfinite(v).all()
        return dict(mae=float(v.mean()),tracks=v.reshape(6,16).mean(1).tolist(),frames=v.tolist())
    for zone,state in lock['contest'].items():
        base={k:score(obs[zone],x['program']) for k,x in state['base'].items()}
        branches={}
        for seed,choices in state['branches'].items():
            branches[seed]={}
            for cap,choice in choices.items():
                scores={**base,**{k:score(obs[zone],x['program']) for k,x in choice['search'].items()}}
                chosen=choice['pick']
                branches[seed][cap]=dict(scores=scores,pick=chosen,
                    regret=scores[chosen]['mae']-min(r['mae'] for r in scores.values()))
        out[zone]=branches
    attr={k:{i:score(obs['upper'],m) for i,m in models.items()} for k,models in lock['attribution'].items()}
    res=dict(lock=g.digest(LOCK),plan=g.digest(f),observations=meta,contest=out,attribution=attr)
    if audit:
        assert g.read(TEST)==res
        print('all independent frame losses verified')
    else:
        g.store(TEST,res)
        print('evaluated',len(meta),'frames per target')


if __name__=='__main__':
    if not __debug__ or any(os.environ.get(k)!='1' for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS')):
        raise RuntimeError('Require assertions and one BLAS/OpenMP worker')
    {'prepare':prepare,'verify':lambda:verify(True),'test':test,'audit':lambda:test(True)}[sys.argv[1]]()
