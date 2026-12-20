from common_f import *
E=F
def run():
    dest=checked_dir(p3/'Show03F')
    root=p3/'Blind03F'
    lock=read(E/'lock.json')
    binding=read(E/'Blind03F_bind.json')
    assert binding['lock']==digest(E/'lock.json') and digest(Path(__file__).with_name('cycles_f.py'))==binding['script']
    for k,h in lock['code'].items():assert digest(here/k)==h
    for k,h in lock['files'].items():assert digest(F/k)==h
    assert read(root/'complete.json')['source_unchanged']
    prior=read(p3/'Design03F/plan.json')['tasks']
    jobs=read(root/'plan.json')['tasks']
    assert len(jobs)==24 and not set(tuple(a[1:6]) for a in jobs)&set(tuple(a[1:6]) for a in prior)
    for prev in ['Blind03E','Design03E']:
        assert not {tuple(a[1:6]) for a in jobs}&{tuple(a[1:6]) for a in read(p3/prev/'plan.json')['tasks']}
    names=[r[0] for r in jobs]
    samples=frames(root,names)
    arm={k:items[0][1] for k,items in lock['rank'].items()}
    save={'p03','rational','exp',*arm.values()}
    ref=tests(root,names)
    results={}
    for n,(scenehash,vs) in lock['programs'].items():
        assert sha(data(n))==scenehash and digest(paths(n)/'vert.spv')==vs
        with player(n) as p:
            stats=evaluate(p,samples,True)
            if n in save:
                tmp=checked_dir(E/('beauty_'+n))
                rows=compare(p,ref,tmp)
                assert not sum(t['empty']+t['negative'] for t in rows)
                for f in tmp.glob('*.exr'):f.rename(dest/(n+'_'+f.name))
                stats['pixel']=avg(rows)
            stats['gpu']=read(E/(n+'.json'))['gpu']
        store(E/('blind_'+n+'.json'),stats)
        results[n]={k:v for k,v in stats.items() if k not in ('rows','seq')}
        print(n,stats['mae'],stats['motion'][:4],flush=True)
    def vec(r):return np.r_[r['mae'],r['motion'][:4],r['gpu']]
    for r in results.values():
        r['score']=float((vec(r)/vec(results['p03']))@lock['weights'])
    assert binding['lock']==digest(E/'lock.json')
    store(dest/'scores.json',dict(results=results,arms=arm,lock=binding['lock']))
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    run()
