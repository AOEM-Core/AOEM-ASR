from common_g import *
from metrics_g import summary
from rank_g import score_trial
def validate():
    lock=read(G/'lock.json')
    assert read(G/'Blind03G_bind.json')['lock']==digest(G/'lock.json')
    for folder,key in [(HERE,'code'),(G,'files')]:
        for k,h in lock[key].items():assert digest(folder/k)==h,k
    root=p3/'Blind03G'
    assert read(root/'complete.json')['source_unchanged']
    assert (G/'lock.json').stat().st_mtime_ns<(root/'plan.json').stat().st_mtime_ns
    jobs=read(root/'plan.json')['tasks']
    assert len(jobs)==72
    keys={tuple(a[1:6]) for a in jobs}
    assert len(keys)==72
    for prev in ['Design03G','Blind03E','Design03E','Blind03F','Design03F','Light03']:
        assert not keys&{tuple(a[1:6]) for a in read(p3/prev/'plan.json')['tasks']}
    assert [a[0] for a in jobs]==[s+f'{k:02}' for s in 'ghi' for k in range(24)]
    return root,jobs,lock
def run():
    root,jobs,lock=validate()
    dest=checked_dir(p3/'Show03G')
    trials={}
    series={}
    ids=[r[0] for r in jobs]
    samples=frames(root,ids)
    save={'p03','exp','field1','alphaFit',lock['top'],*lock['winners'].values()}
    ref=tests(root,ids)
    for n,h in lock['programs'].items():
        assert pins([n])[n]==h
        series[n]={}
        with player(n) as pl:
            for k,s in enumerate('ghi'):
                sl=slice(24*k,24*k+24)
                stats=evaluate(pl,samples[sl],True)
                stats['gpu']=read(G/(n+'.json'))['gpu']
                if n in save:
                    rows=compare(pl,ref[sl],dest)
                    assert not sum(t['empty']+t['negative'] for t in rows)
                    stats['pixel']=avg(rows)
                    for name in ids[sl]:(dest/(name+'.exr')).rename(dest/(n+'_'+name+'.exr'))
                series[n][s]=stats
        store(G/('blind_'+n+'.json'),series[n])
        print(n,[round(z['mae'][0],7) for z in series[n].values()],flush=True)
    for k,s in enumerate('ghi'):
        trials[s]=score_trial({n:r[s] for n,r in series.items()},jobs[k*24:k*24+24],lock['rank'])
    result=summary(lock,trials)
    store(dest/'scores.json',dict(trials=trials,summary=result,shown=sorted(save),lock=digest(G/'lock.json')))
    print(result['mean_score'])
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    run()
