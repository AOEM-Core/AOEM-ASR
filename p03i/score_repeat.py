"""Separate validation only. Same 13 programs, 24 frames per random phase, no reselection."""
import time
from blind_i import validate
from common_i import *
from repeat_i import LETTERS,RUN,jobs
from replication import summary
from metrics_i import totals
from audit_i import check_rows

ROOT = p3/RUN
SAVE = I/RUN


def planned():
    bind = read(I/(RUN+'_bind.json'))
    assert bind['lock']==digest(I/'lock.json')
    assert disk_hashes(SRC,bind['code'])==bind['code']
    assert bind['primary']==digest(p3/'Show03I/scores.json')
    tasks = jobs(bind['seeds'])
    assert tasks==read(ROOT/'plan.json')['tasks']
    new = {tuple(a[1:6]) for a in tasks}
    assert len(new)==96
    for old in ('Blind03I','Design03I','Blind03H','Design03H','Blind03G','Design03G',
                'Blind03E','Design03E','Blind03F','Design03F','Light03'):
        assert not new.intersection(tuple(a[1:6]) for a in read(p3/old/'plan.json')['tasks'])
    return tasks


def collect():
    tasks = planned()
    checked_dir(SAVE)
    index = {}
    for tag,*_ in tasks:
        stop = time.monotonic()+300
        while not (ROOT/(tag+'.json')).exists():
            if time.monotonic()>stop:
                raise TimeoutError(tag)
            time.sleep(.8)
        time.sleep(.12)
        pose,*arrays = frames(ROOT,[tag])[0]
        file = SAVE/(tag+'.npz')
        np.savez(file,*arrays)
        index[tag]=[pose,read(ROOT/(tag+'.json'))['exr_sha256'],digest(file)]
        if len(index)%24==0:
            print('sampled',len(index),flush=True)
    store(SAVE/'cache.json',index)


def compute(audit=False):
    lock = validate()
    tasks = planned()
    validate_frames(ROOT,tasks)
    assert read(ROOT/'plan.json')['source_sha256']==read(BLIND/'plan.json')['source_sha256']
    index = read(SAVE/'cache.json')
    assert list(index)==[v[0] for v in tasks]
    obs = []
    for tag,a,b,t,y,l,seed,split,g in tasks:
        pose,h,k=index[tag]
        file=SAVE/(tag+'.npz')
        assert pose==[a,b,t,y,l,g] and k==digest(file)
        assert h==read(ROOT/(tag+'.json'))['exr_sha256']
        if audit:
            assert digest(ROOT/(tag+'.exr'))==h
        else:
            with np.load(file,allow_pickle=False) as v:
                obs.append((pose,*(v[key] for key in v.files)))
    extra = {}
    for n in names:
        dest = SAVE/(n+'.json')
        if not audit:
            with player(n) as pl:
                store(dest,{s:evaluate(pl,obs[24*i:24*i+24],True) for i,s in enumerate(LETTERS)})
            print(n,flush=True)
        r=read(dest)
        for row in r.values():
            check_rows(row,24)
        extra[n]={s:totals(dict(v,gpu=gpu(n))).tolist() for s,v in r.items()}
    data=read(SRC.parent/'reports/P03I-groups.json')
    assert data['lock']==digest(I/'lock.json') and data['decisions']==[lock['policy'][k] for k in ('automatic','deploy')]
    out=dict(bind=digest(I/(RUN+'_bind.json')), rapid=extra, result=summary(data,extra))
    if audit:
        assert read(SAVE/'scores.json')==out
    else:
        store(SAVE/'scores.json',out)
    print('verified' if audit else 'scored',out['result']['oracle'],out['result']['checks'])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    {'collect':collect,'score':compute,'audit':lambda:compute(True)}[sys.argv[1]]()
