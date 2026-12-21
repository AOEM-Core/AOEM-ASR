"""Replay the strict cuts. Keep timings as contextual evidence, not proof."""
from exam import *
from cuts import short
import tempfile

def verify():
    def read(label):return json.loads((ROOT/f'reports/P06D-{label}.json').read_text())
    measurements=read('gpu')
    rules=bank()
    with tempfile.TemporaryDirectory() as d:
        f=Path(d)/'tampered'
        f.write_bytes(b'{}')
        try:load(f,SHA)
        except ValueError:pass
        else:raise AssertionError('accepted changed bank')
    assert len(rules)==3
    gg=measurements['discovery']
    assert gg['rules'] and all(prove(r['op'],r['rhs'],r['if'])[0] for r in gg['rules'])
    # Regression cases from failed weaker hypotheses.
    assert not prove('min',0,[('le1',0)])[0]
    assert not prove('abs',0,[('ge0',0)])[0]
    x=('input','arbitrary')
    y=('input','limit')
    t=('min',('*',x,x),y)
    for hi,lo,ok in [(1.,1.,True),(1.01,1.,False),(1.,.9,False),(1.,0.,False)]:
        a,_=search(t,{'arbitrary':(-1.,hi),'limit':(lo,1.)},gg['rules'])
        assert (a!=t)==ok
    assert json.loads(json.dumps(short(training()[0])['hypotheses']))==read('cuts')['source']['hypotheses']
    traces=test()
    for key,row in read('replay').items():
        if isinstance(row,dict):
            for k in ('errors','nodes','reused','cold_hot_trials'):assert row[k]==traces[key][k]
    records=[]
    for name,group,keys,mode in [('bank',rules,'fresnel','D'),('gpu',gg['rules'],'draw','D')]:
        data=measurements[keys][mode]
        for r in group:
            records.append(dict(rule=r['op'],source=name,output=r['type'],
                inputs=['Bool','Float32','Float32'] if r['op']=='select' else ['Float32']*(1 if r['op']=='abs' else 2),
                witness_indices=[i for i,q in enumerate(read('bank')['counterexamples'] if name=='bank' else gg['counterexamples']) if q['op']==r['op']],
                program=keys,context_only_us=[v['gpu_us'] for v in data],isolated_cost=None))
    print(json.dumps(records,indent=2))
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    verify()
