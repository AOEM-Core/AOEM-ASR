from multi import *
import run as l
import arcs_m
k=l.k
L=k.x/'M01'
B=k.p3/'Blind03M'
PRE=ROOT=Path(__file__).resolve().parents[1]
PRE=ROOT/'reports/P03M-before.json'
original=l.code


def code():
    deps=['multi.py','run_m.py','arcs_m.py','../reports/P03L-held.json','../reports/P03L-before.json']
    return {**{'../p03l/'+n:v for n,v in original().items()},**k.disk_hashes(Path(__file__).parent,deps)}


def freeze():
    assert not B.exists()
    k.frozen()
    d=report('L-before')
    lock=dict(code=code(),dev=d['dev'],cal=d['cal'],prior=k.digest(k.K/'lock.json'))
    k.store(L/'lock.json',lock)
    seeds=[l.secrets.randbits(63) for _ in range(4)]
    jobs=arcs_m.plan(seeds)
    k.independent(jobs)
    for name in ('Blind03K','Blind03L'):
        assert not {tuple(j[1:6]) for j in jobs}&{tuple(j[1:6]) for j in k.read(k.p3/name/'plan.json')['tasks']}
    k.store(L/'controls.json',dict(jobs=jobs,seeds=seeds))
    start=time.perf_counter()
    target=l.calc(jobs,lock)
    target['multi']=infer(target)
    elapsed=time.perf_counter()-start
    k.store(L/'decision.json',target)
    assert code()==lock['code'] and not B.exists()
    l.publish(PRE,dict(**lock,**target,seeds=seeds,seconds=elapsed,controls=k.digest(L/'controls.json'),
                       decision=k.digest(L/'decision.json')))


def verify():
    d=k.read(PRE)
    assert code()==d['code'] and d['prior']==k.digest(k.K/'lock.json')
    assert all(k.digest(L/(p+'.json'))==d[p] for p in ('controls','decision'))
    res=l.calc(l.check(B),d)
    res['multi']=infer(res)
    assert res==k.read(L/'decision.json') and all(d[q]==v for q,v in res.items())


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    l.L,l.B,l.PRE,l.plan=L,B,PRE,arcs_m.plan
    if sys.argv[1]=='freeze':
        freeze()
    else:
        import observe_k as o
        o.B,o.K,o.check,o.verify=B,L,l.check,verify
        o.compare=lambda *a:dict(protocol='M')
        if sys.argv[1]=='collect':
            o.cache()
        elif sys.argv[1]=='score':
            o.measure()
            l.publish(ROOT/'reports/P03M-held.json',k.read(L/'held.json'))
        else:
            verify()
            assert o.outcomes()==report('M-held')
            k.validate_frames(B,l.check(B))
            for j in l.check(B):
                assert k.digest(B/(j[0]+'.exr'))==k.read(B/(j[0]+'.json'))['exr_sha256']
