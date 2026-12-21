"""Local P03L runner. Reuse locked K estimators and measurement code."""
from policy import ROOT,predict,report,transfer,speed
import local_k as k
import freeze_k as f
from arcs import plan
from spatial import describe
import sys,secrets,json,time

HERE=ROOT/'p03l'
L=k.x/'L01'
B=k.p3/'Blind03L'
PRE=ROOT/'reports/P03L-before.json'


def publish(path,data):
    with path.open('x',encoding='utf8',newline='\n') as fp:
        json.dump(data,fp,allow_nan=False,separators=(',',':'))
        fp.write('\n')


def code():
    deps=['run.py','policy.py','arcs.py','spatial.py','../reports/P03K-groups.json',
          '../reports/P03K-held.json','../reports/P03K-transfer.json',
          '../p03k/transfer_public_k.py','../p03k/transfer_k.py','../p03k/observe_k.py']
    return k.disk_hashes(HERE,deps+['../p03k/'+p for p in f.CODE])


def windows():
    result=[]
    for t in report('K-groups')['training']['tracks']:
        name,s=t['track'].split('-')
        jobs=[j for j in k.read(k.p3/name/'plan.json')['tasks'] if j[7]==s]
        for q in range(0,len(jobs)-15,4):
            result.append(describe(jobs[q:q+16]))
    return result


def calc(jobs,lock):
    old=report('K-groups')
    target,_=f.infer(jobs,old['training'],report('J-groups'),f.locked()['policy'])
    target.pop('picks')
    target['soft']=[describe(jobs[i:i+16]) for i in range(0,128,16)]
    target['policy']=predict(lock['dev'],lock['cal'],target)
    target['picks']=[r['pick'] for r in target['policy']['rows']]
    return target


def freeze():
    assert not B.exists()
    k.frozen()
    past=k.read(k.B/'plan.json')['tasks']
    lock=dict(code=code(),dev=windows(),cal=[describe(past[i:i+16]) for i in range(0,128,16)],
              transfer=transfer(report('K-transfer')),prior=k.digest(k.K/'lock.json'))
    k.store(L/'lock.json',lock)
    seeds=[secrets.randbits(63) for _ in range(4)]
    jobs=plan(seeds)
    k.independent(jobs)
    assert not {tuple(j[1:6]) for j in jobs}&{tuple(j[1:6]) for j in past}
    k.store(L/'controls.json',dict(jobs=jobs,seeds=seeds))
    start=time.perf_counter()
    target=calc(jobs,lock)
    elapsed=time.perf_counter()-start
    assert all(abs(speed(p['probe'])-2-i%2)<1.e-5 for i,p in enumerate(target['probes']))
    k.store(L/'decision.json',target)
    assert code()==lock['code'] and not B.exists()
    publish(PRE,dict(**lock,**target,seeds=seeds,seconds=elapsed,controls=k.digest(L/'controls.json'),
                      decision=k.digest(L/'decision.json')))
    print(target['picks'],elapsed,lock['transfer'])


def check(root):
    assert root==B
    d=k.read(PRE)
    jobs=plan(d['seeds'])
    assert k.read(L/'blind_bind.json')==dict(decision=d['decision'],public=k.digest(PRE))
    assert jobs==k.read(root/'plan.json')['tasks']==k.read(L/'controls.json')['jobs']
    assert k.read(root/'plan.json')['source_sha256']==k.read(k.B/'plan.json')['source_sha256']
    return jobs


def verify():
    k.frozen()
    d=k.read(PRE)
    assert code()==d['code'] and d['prior']==k.digest(k.K/'lock.json')
    assert all(k.digest(L/(p+'.json'))==d[p] for p in ('controls','decision'))
    res=calc(check(B),d)
    assert res==k.read(L/'decision.json') and all(d[q]==v for q,v in res.items())


def measure(mode):
    import observe_k as o
    o.B,o.K,o.check,o.verify=B,L,check,verify
    if mode=='collect':
        return o.cache()
    # Reuse score collection only. Never use K's fast-index grouping.
    o.compare=lambda *a:dict(protocol='L')
    if mode=='score':
        o.measure()
        publish(ROOT/'reports/P03L-held.json',k.read(L/'held.json'))
    else:
        assert mode=='audit'
        assert o.outcomes()==report('L-held')
        verify()
        k.validate_frames(B,check(B))
        for j in check(B):
            assert k.digest(B/(j[0]+'.exr'))==k.read(B/(j[0]+'.json'))['exr_sha256']


def regional():
    import transfer_k as t
    from transfer_public_k import export
    t.BLIND,t.TEST=B,L/'transfer.json'
    t.test()
    result=export()
    result['format']='asr.p03l.transfer/1'
    publish(ROOT/'reports/P03L-transfer.json',result)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    mode=sys.argv[1]
    if mode=='freeze':
        freeze()
    elif mode=='transfer':
        regional()
    else:
        measure(mode)
