"""Verify the frozen experiment, including numerical refits and boundaries of the object edits."""
from match_d import *
def check():
    fit=Fit()
    lock=read(D/'lock.json')
    assert digest(D/'apfl.json')==digest(x/'graph.json')
    assert lock['source']==digest(Path(__file__).with_name('match_d.py'))
    table=lock['table']
    assert lock['rule']==read(D/'rule.json')
    first=[];unique=set()
    for name,r in table.items():
        details=read(D/(name+'.json'))
        assert len(details['rows'])==48 and len(details['delta'])==47
        assert avg(details['rows'])=={k:r[k] for k in WEIGHTS}
        assert r['temporal']==float(np.mean(details['delta']))
        assert r['gpu']==float(np.median(r['times']))
        assert r['score']==sum(w*r[k]/table['p03'][k] for k,w in lock['rule'].items())
        if name=='p03':continue
        if not name.startswith('child'):first.append(name)
        params=read(D/name/'params.json')
        ops=params['ops']
        w=nonnegative(design(fit.o,ops),fit.o[:,18:])
        assert np.allclose(w,params['weights'],rtol=1e-9,atol=1e-11)
        assert shader(ops,np.array(params['weights']))==(D/name/'vert.vert').read_text()
        assert digest(D/name/'vert.spv')==r['spv']==params['spv']
        for k in ('wet','views'):
            assert digest(D/name/k)==params[k]
            arr=np.fromfile(D/name/k,'<f4').reshape(6,len(fit.rig[0]),4)
            assert np.isfinite(arr).all()
            if k=='wet':assert arr[:,:,:3].min()>=np.float32(.18) and arr[:,:,:3].max()<=2.5
        unique.add((params['wet'],params['views']))
    score=lambda n:table[n]['score']
    assert min(first,key=score)==lock['parent']
    assert min(table,key=score)==lock['top']
    assert min(set(table)-{'p03'},key=score)==lock['best']
    pkg=D/'Candidate'
    assert digest(pkg/'scene.bin')==sha(scene(lock['best']))==lock['scene']
    assert digest(pkg/'vert.spv')==table[lock['best']]['spv']
    assert digest(D/'lock.json')==read(pkg/'structure.json')['lock']==read(D/'Blind03D_bind.json')['lock']
    assert (D/'lock.json').stat().st_mtime_ns<(p3/'Blind03D/plan.json').stat().st_mtime_ns
    for k,h in read(pkg/'manifest.json')['files'].items():assert digest(pkg/k)==h
    print('PASS',len(table)-1,'independent refits,',len(unique),'different spatial solutions')
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    check()
