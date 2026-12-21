"""P03K: same search and calibration budget as J, two new spatial targets."""
import os
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'p03j'))
import transfer_j as j

g = j.g
OUT = g.p3/'Compiler/K01/Transfer'
LOCK = OUT/'lock.json'
COST = OUT/'cost.json'
TEST = OUT/'test.json'
BLIND = g.p3/'Blind03K'
NEW = {'chin':(0,12,-67,717,724),'nasal':(6,18,-77,768,775)}
OLD = {k:(26.5,34,-68,*band) for k,band in j.BANDS.items()}


def hashes():
    return {**j.hashes(),'script':g.digest(Path(__file__)),'cheek_lock':g.digest(j.LOCK)}


def samples(files, count, targets):
    obs = {k:[] for k in targets}
    meta = []
    for f in files:
        row = g.read(f.with_suffix('.json'))
        assert g.digest(f)==row['exr_sha256']
        a,_ = g.layers(f)
        v = g.camera(row['yaw'])
        x,y,z = [1000*a['Position.'+k] for k in 'XYZ']
        skin = a['Object Index.X']==1
        gloss = g.spec(a)
        visible = {}
        for zone,(a0,a1,y1,z0,z1) in targets.items():
            m = skin&(abs(x-.5)>a0)&(abs(x-.5)<a1)&(y<y1)&(z>z0)&(z<z1)
            n = np.stack([a['Normal.'+k][m] for k in 'XYZ'],axis=-1)
            ok = (np.linalg.norm(n,axis=1)>.99)&(n@v>.18)
            sides = [np.flatnonzero(ok&((x[m]-.5)*s>0)) for s in (-1,1)]
            visible[zone] = list(map(len,sides))
            assert min(visible[zone])>=count,(f.stem,zone)
            take = np.concatenate([s[np.linspace(0,len(s)-1,count,dtype=int)] for s in sides])
            obs[zone].append(np.column_stack([g.raw(n[take],v,row['suns']),gloss[m][take]]))
        meta.append(dict(tag=f.stem,sha=row['exr_sha256'],visible=visible,
                         pose=[row[k] for k in ('start','end','fraction','yaw','lighting','gain')]))
    result = {k:np.stack(v) for k,v in obs.items()}
    for a in result.values():
        assert a.shape==(len(files),2*count,21) and np.isfinite(a).all()
    return result,meta


def build():
    t = j.clocks()
    old,prior,bank = j.verify(),j.prev.verify(),j.prev.restore()
    paths = [g.p3/'Blind03I'/f'{s}{q:02}.exr' for s in 'abcd' for q in (1,10,19)]
    fit,train = samples(paths,64,NEW)
    dev,validation = samples([g.p3/'Rapid03I'/f'{s}{q:02}.exr' for s in 'efgh' for q in (3,12,21)],64,NEW)
    ids = [v['sha'] for v in train+validation]
    assert len(set(ids))==24 and ids==[v['sha'] for v in old['train']+old['dev']]
    costs = {'load':(j.clocks()-t).tolist()}
    contest = {}
    for zone in NEW:
        contest[zone],costs[zone] = j.contest(fit[zone],dev[zone],prior['controls'],bank)
        print(zone,[v['12']['pick'] for v in contest[zone]['branches'].values()],flush=True)
    # Explanatory control only. Fit *the same* nose operators on the same 12 frames
    # with 128 samples/frame at the source. Never enter this model in the competition.
    nose,meta = g.frames(paths,128)
    assert [v[1] for v in meta]==ids[:12]
    matched = g.fit(nose.reshape(-1,21),prior['controls']['nose']['ops'])
    assert all(q['base']['refitN']['program']['ops']==matched['ops'] for q in contest.values())
    return dict(code=hashes(),train=train,dev=validation,contest=contest,matched=matched),costs


def prepare():
    assert not OUT.exists() and not BLIND.exists()
    code = hashes()
    lock,cost = build()
    assert lock['code']==code and not BLIND.exists()
    OUT.mkdir(exist_ok=False)
    g.store(COST,cost)
    g.store(LOCK,dict(lock,cost=g.digest(COST)))
    print('sealed',g.digest(LOCK))


def verify(rebuild=False):
    lock = g.read(LOCK)
    assert lock['code']==hashes() and lock['cost']==g.digest(COST)
    if rebuild:
        state,_ = build()
        assert dict(state,cost=lock['cost'])==lock
        print('all programs and decisions match')
    return lock


def test(audit=False):
    lock = verify()
    plan = BLIND/'plan.json'
    assert LOCK.stat().st_mtime_ns<plan.stat().st_mtime_ns
    assert g.read(BLIND/'complete.json')==dict(count=128,source_unchanged=True)
    tasks = g.read(plan)['tasks']
    assert len({t[0] for t in tasks})==len(tasks)==128
    assert len({t[7] for t in tasks})==8
    assert all(len({t[7] for t in tasks[i:i+16]})==1 for i in range(0,128,16))
    obs,meta = samples([BLIND/(k+'.exr') for k,*_ in tasks],128,{**NEW,**OLD})
    assert all(m['pose']==t[1:6]+[t[8]] for m,t in zip(meta,tasks,strict=True))
    for key in ('sha','pose'):
        new = {tuple(v[key]) for v in meta}
        assert len(new)==128 and new.isdisjoint(tuple(v[key]) for v in lock['train']+lock['dev'])
    def score(model):
        v = g.error(patch,model)
        assert v.shape==(128,) and np.isfinite(v).all()
        return dict(mae=float(v.mean()),tracks=v.reshape(8,16).mean(1).tolist(),frames=v.tolist())
    contest = {}
    for zone,patch in obs.items():
        state = (lock if zone in NEW else j.verify())['contest'][zone]
        base = {k:score(r['program']) for k,r in state['base'].items()}
        out = dict(base=base,branches={},matched=score(lock['matched']))
        for seed,choices in state['branches'].items():
            out['branches'][seed] = {
                cap:{k:score(r['program']) for k,r in branch['search'].items()}
                for cap,branch in choices.items()}
        contest[zone]=out
    result = dict(lock=g.digest(LOCK),plan=g.digest(plan),observations=meta,contest=contest)
    if audit:
        assert result==g.read(TEST)
        print('all four zones and per-frame errors verified')
    else:
        assert not TEST.exists()
        g.store(TEST,result)
        print('scored',len(meta),'new frames per zone')


if __name__=='__main__':
    if not __debug__ or any(os.environ.get(k)!='1' for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS')):
        raise RuntimeError('Require assertions and one BLAS/OpenMP worker')
    {'prepare':prepare,'verify':lambda:verify(True),'test':test,'audit':lambda:test(True)}[sys.argv[1]]()
