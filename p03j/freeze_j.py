"""Generate the unseen schedule only after development choices and program digests are locked."""
from features_j import history,current
from local_j import *
from selector_j import select,fit,predict
from time import perf_counter
import secrets

CODE=['arcs_j.py','observe_j.py','features_j.py','selector_j.py','metrics_j.py','freeze_j.py',
      'transfer_j.py','local_j.py','../p03i/common_i.py','../p03/reference.py',
      '../p03e/score_e.py','../p03e/variants.py','../p03c/player.py','../p03i/region_i.py',
      '../p03i/audit_i.py','../p03i/risk_i.py','../p03i/metrics_i.py','../p03i/package_i.py']


def sources():
    fixed=['dev_bind.json','Transfer/lock.json','../I01/lock.json','../I01/Rapid03I/scores.json',
           '../G01/lock.json','../Centroid01/centroid.spv','../Release01/msaa.dll',
           '../Release01/scene.bin','Design03J/cache.json','../../../P02/Rig02/rig.npy']
    plans=['../../'+k+'/plan.json' for k in ('Design03I','Blind03I','Rapid03I','Design03J')]
    records=[f'{prefix}{n}.json' for n in names for prefix in
             ('Design03J/','../I01/','../I01/blind_','../I01/Rapid03I/','../G01/')]
    return fixed+plans+records


def stats(r,n,start=0):
    a=r['rows'][start:start+16]
    b=r['seq'][start:start+15]
    assert len(a)==16 and len(b)==15
    return [*np.mean(a,0).tolist()[:2],*np.mean(b,0).tolist()[:4],gpu(n)]


def training():
    features=history()+current(check(D))
    for r in features:
        r['values']={}
    for n in names:
        records={**read(I/(n+'.json'))['tracks'],**read(I/('blind_'+n+'.json')),
                 **read(I/'Rapid03I'/(n+'.json')),**read(J/D.name/(n+'.json'))}
        for r in features:
            r['values'][n]=stats(records[r['track']],n,r['offset'])
    return features


def legacy():
    pol=read(I/'lock.json')['policy']
    return dict(pick=pol['automatic'],alerts=[n for n,v in pol['scores'].items() if v['alert']],
                forecast={n:v['fast'] for n,v in pol['scores'].items()})


def freeze():
    assert not B.exists() and not (J/'controls.json').exists()
    frozen()
    validate_frames(D,check(D))
    data=training()
    clock=perf_counter()
    grid=fit(data)
    ms=(perf_counter()-clock)*1000
    store(J/'training.json',data)
    store(J/'lock.json',dict(code=disk_hashes(HERE,CODE),files=disk_hashes(J,sources()+['training.json']),
                             programs=previous['programs'],cv=grid,old=legacy(),fit_ms=ms))
    print('development winner',grid[0],digest(J/'lock.json'),flush=True)


def choose():
    assert not B.exists()
    lock=read(J/'lock.json')
    assert disk_hashes(HERE,CODE)==lock['code'] and disk_hashes(J,lock['files'])==lock['files']
    data=read(J/'training.json')
    seeds=[secrets.randbits(63) for _ in range(6)]
    controls=plan(seeds,True)
    store(J/'controls.json',dict(lock=digest(J/'lock.json'),seeds=seeds,jobs=controls))
    features=current(controls)
    test=[r['x'] for r in features]
    sel=select(data,test)
    assert sel['cv']==lock['cv']
    times=[]
    for i in range(24):
        t=perf_counter()
        u=current(controls)
        m=perf_counter()
        forecast=predict(data,[r['x'] for r in u],sel['theta'])
        end=perf_counter()
        assert forecast==sel['conditional']
        if i>=4:
            times.append([(m-t)*1000,(end-m)*1000])
    picks=[r['pick'] for r in sel['conditional']]
    assert not B.exists()
    store(J/'decision.json',dict(lock=digest(J/'lock.json'),controls=digest(J/'controls.json'),
                                 features=features,selection=sel,picks=picks,batch_ms=times))
    print('sealed decisions',picks,digest(J/'decision.json'),flush=True)


def verify():
    lock=read(J/'lock.json')
    frozen()
    assert disk_hashes(HERE,CODE)==lock['code'] and disk_hashes(J,lock['files'])==lock['files']
    assert previous['programs']==lock['programs']
    decision=read(J/'decision.json')
    controls=read(J/'controls.json')
    assert plan(controls['seeds'],True)==controls['jobs']
    assert decision['lock']==controls['lock']==digest(J/'lock.json')
    assert decision['controls']==digest(J/'controls.json')
    files=[J/'lock.json',J/'controls.json',J/'decision.json',J/'blind_bind.json',B/'plan.json']
    assert all(a.stat().st_mtime_ns<b.stat().st_mtime_ns for a,b in zip(files,files[1:]))
    assert decision['features']==current(controls['jobs'])
    assert training()==read(J/'training.json')
    assert decision['selection']==select(training(),[r['x'] for r in decision['features']])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    {'freeze':freeze,'choose':choose,'verify':verify}[sys.argv[1]]()
