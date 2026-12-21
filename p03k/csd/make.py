"""Create synthetic CSD interoperability fixtures. Never run on private observations."""
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check


def observations(kind, seed, count):
    rng = random.Random(seed)
    u = [round(rng.uniform(-1.65, 1.65), 6) for _ in range(count)]
    v = [round(rng.uniform(-1.65, 1.65), 6) for _ in range(count)]
    phi = [math.exp(-1.75*a*a) for a in u]
    if kind == "source":
        x, y = {"t":u}, [.16 + 1.2*p for p in phi]
    elif kind == "product":
        x, y = {"a":u, "b":v}, [a*b for a,b in zip(u,v)]
    elif kind == "alias":
        x, y = {"a":u, "b":[2*a for a in u]}, u
    else:
        x = {"增益":v, "位置":u}
        y = [-.23*a+1.1*b*p for a,b,p in zip(u,v,phi)]
    return dict(x=x, y=y, group=[i%4 for i in range(count)])


def build():
    cases = {}
    def add(key, req, category, error=None, test=None):
        raw = req if isinstance(req,str) else json.dumps(req, ensure_ascii=False, allow_nan=False)
        expected = check.reference(raw)
        assert expected['exit']==(2 if error else 0)
        assert expected['reply'].get('error')==error
        item = dict(category=category, expected=expected)
        item["wire" if isinstance(req,str) else "request"] = req
        if test is not None:
            item["test"] = test
        assert key not in cases
        cases[key] = item
        return expected['reply'].get('result')

    add('protocol',check.request('describe'),'fixed')
    def fit(kind, seed, **kwargs):
        task = dict(format='csd.task/1', train=observations(kind,seed,48),
                    validation=observations(kind,seed+1,20), **kwargs)
        test = observations(kind,seed+2,16)
        p = add('fit_'+kind,check.request('fit',task=task),'search',test=test)
        return p, test

    p, test = fit('source', 115)
    part, = add('fragment',check.request('fragments',program=p),'binding')
    assert part['model']['family']=='gaussian' and part['model']['alpha']==1.75
    add('source', check.request('predict',program=p,x=test['x']),'fixed')
    bindings = add('binding',check.request('bind',fragment=part,variables=['增益','位置']),'binding')
    m, target = fit('target', 215, imports=bindings, max_programs=6)
    for key,x in [('bound',target['x']), ('reverse',dict(reversed(target['x'].items())))]:
        add(key,check.request('predict',program=m,x=x),'fixed')
    add('evaluate',check.request('evaluate',program=m,test=target),'fixed')
    add('approximation',check.request('evaluate',program=p,
        test=dict(test,y=[v+.01 for v in test['y']])),'fixed')

    def fixed(kind, seed, **kwargs):
        task = dict(format='csd.task/1',train=observations(kind,seed,48),
                    validation=observations(kind,seed+1,20), **kwargs)
        return check.reference(json.dumps(check.request('fit',task=task)))['reply']['result']

    prod = fixed('product',315)
    binary, = add('binary',check.request('fragments',program=prod),'binding')
    add('permutations',check.request('bind',fragment=binary,variables=['y','z','x']),'binding')
    add('insufficient',check.request('evaluate',program=fixed('alias',415),
                                     test=observations('alias',417,16)),'fixed')
    add('exhausted',check.request('evaluate',program=fixed('source',515,max_programs=1),
                                  test=observations('source',517,16)),'fixed')
    assert {c['expected']['reply']['result']['status'] for c in cases.values()
            if c['request']['op']=='evaluate'}=={'recovered','approximation','insufficient','budget_exhausted'}

    def reject(key, req, error='invalid_payload'):
        add(key, req, 'reject', error)

    reject('duplicate_key','{"format":"csd.request/1","op":"describe","args":{},"args":{}}','invalid_json')
    reject('overflow','1e400','invalid_json')
    reject('missing_args',{'format':'csd.request/1','op':'describe'},'invalid_request')
    reject('unsupported',dict(check.request('describe'),format='csd.request/2'),'unsupported_version')
    reject('unknown',check.request('read'),'unknown_operation')
    reject('bad_id',check.request('bind',fragment=dict(part,id='bad'),variables=['t']))
    reject('duplicate_variable',check.request('bind',fragment=part,variables=['u','u']))
    reject('missing_variable',check.request('predict',program=p,x={'u':[0]}))
    reject('bad_number',check.request('predict',program=p,x={'t':[True]}))
    reject('unknown_program',check.request('predict',program=dict(p,format='csd.program/2'),x={'t':[0]}))
    reject('broken_binding',check.request('predict',program=dict(m,imports=[
        dict(bindings[0],bind={'t':'不存在'}),bindings[1]]),x=target['x']))
    reject('mismatched_rows',check.request('predict',program=m,x={'位置':[0,1],'增益':[2]}))
    reject('test_in_fit',check.request('fit',task=dict(cases['fit_source']['request']['args']['task'],test=test)))
    return dict(format=check.SUITE, tolerance=check.TOL, cases=cases)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    suite = build()
    check.save(Path(sys.argv[1]),dict(suite,sha256=check.digest(suite)))
