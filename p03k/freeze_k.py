"""Train and lock before drawing phases. Commit decisions before generating references."""
from local_k import *
from arcs_k import plan
from probes_k import observe
from rank_k import choose,forecast
from metrics_k import baselines
from time import perf_counter
import json,secrets

CODE=['arcs_k.py','local_k.py','history_k.py','rank_k.py','probes_k.py','metrics_k.py',
      'freeze_k.py','observe_k.py','transfer_k.py','../p03j/transfer_j.py','../p03j/features_j.py',
      '../p03j/selector_j.py','../p03j/freeze_j.py','../p03i/common_i.py','../p03e/score_e.py',
      '../p03c/player.py','../p03/reference.py','../reports/P03J-groups.json']
FILES=['training.json','Transfer/lock.json','../J01/lock.json','../J01/decision.json',
       '../Centroid01/centroid.spv','../Release01/msaa.dll','../Release01/scene.bin',
       '../../../P02/Rig02/rig.npy']+['../G01/'+n+'/params.json' for n in ('exp','field1')]


def freeze():
    assert not B.exists() and not (K/'controls.json').exists()
    frozen()
    data=read(K/'training.json')
    t=perf_counter()
    policy=choose(data)
    store(K/'lock.json',dict(policy=policy,fit_ms=1000*(perf_counter()-t),programs=previous['programs'],
                             code=disk_hashes(HERE,CODE),files=disk_hashes(K,FILES)))


def locked():
    lock=read(K/'lock.json')
    assert disk_hashes(HERE,CODE)==lock['code'] and disk_hashes(K,FILES)==lock['files']
    assert lock['programs']==previous['programs']
    return lock


def infer(jobs,data,old,policy):
    start=perf_counter()
    probes=[observe(jobs[i:i+16]) for i in range(0,128,16)]
    mid=perf_counter()
    pred=forecast(data,[dict(probe=r['probe']) for r in probes],policy)
    end=perf_counter()
    refs=baselines(old,[r['x'] for r in probes])
    return dict(probes=probes,pred=pred,refs=refs,picks=[r['pick'] for r in pred]),[
        1000*(mid-start),1000*(end-mid),1000*(perf_counter()-end)]


def decide():
    assert not B.exists()
    lock=locked()
    seeds=[secrets.randbits(63) for _ in range(8)]
    jobs=plan(seeds)
    independent(jobs)
    store(K/'controls.json',dict(lock=digest(K/'lock.json'),jobs=jobs,seeds=seeds))
    args=(jobs,read(K/'training.json'),read(PUBLIC/'P03J-groups.json'),lock['policy'])
    result,_=infer(*args)
    clocks=[]
    for _ in range(5):
        repeated,ms=infer(*args)
        assert result==repeated
        clocks.append(ms)
    assert not B.exists()
    store(K/'decision.json',dict(lock=digest(K/'lock.json'),controls=digest(K/'controls.json'),
                                 ms=clocks,**result))
    print(lock['policy']['theta'],result['picks'],np.median(clocks,axis=0))


def verify():
    frozen()
    lock=locked()
    decision=read(K/'decision.json')
    ctrl=read(K/'controls.json')
    assert ctrl['lock']==decision['lock']==digest(K/'lock.json')
    assert digest(K/'controls.json')==decision['controls']
    jobs=plan(ctrl['seeds'])
    assert jobs==ctrl['jobs']
    independent(jobs)
    data=read(K/'training.json')
    assert lock['policy']==choose(data)
    r,_=infer(jobs,data,read(PUBLIC/'P03J-groups.json'),lock['policy'])
    assert all(v==decision[k] for k,v in r.items())
    if B.exists():
        assert check(B)==jobs
        steps=[K/n for n in ('lock.json','controls.json','decision.json','blind_bind.json')]+[B/'plan.json']
        assert all(a.stat().st_mtime_ns<b.stat().st_mtime_ns for a,b in zip(steps,steps[1:]))


def public():
    lock=locked()
    r=read(K/'decision.json')
    return dict(format='asr.p03k.groups/1',lock=r['lock'],decision=digest(K/'decision.json'),
                transfer=lock['files']['Transfer/lock.json'],fit_ms=lock['fit_ms'],ms=r['ms'],
                training=read(K/'training.json'),theta=lock['policy']['theta'],probes=r['probes'],
                pred=r['pred'],refs=r['refs'],picks=r['picks'])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    if sys.argv[1]=='export':
        print(json.dumps(public(),allow_nan=False,separators=(',',':')))
    else:
        {'freeze':freeze,'decide':decide,'verify':verify}[sys.argv[1]]()
