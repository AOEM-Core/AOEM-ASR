"""Public CPU replay from group statistics only. No private dependencies or asset loading."""
import json
import sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
sys.path.extend(str(HERE.parent/p) for p in ('p03g','p03f'))
from risk_i import ENV, LABELS, policy
from metrics_i import summarize


def decode(v):
    assert len(v)==7 and np.isfinite(v).all() and min(v)>=0
    return dict(mae=v[:2],motion=v[2:6],gpu=v[-1])


def replay(data):
    assert data['format']=='asr.p03i.groups/1' and data['columns']==LABELS
    train = {}
    for n,series in data['dev'].items():
        assert len(series)==10
        v = dict(zip(LABELS,map(decode,series)))
        train[n] = dict(pairs={e:[v[e+'0'],v[e+'1']] for e in ENV},
                        tracks={s:v[s] for s in 'jk'}, gpu=v['j']['gpu'])
    pol = policy(train,data['costs'])
    assert len(train)==13 and len(pol['cv'])==18
    assert pol['rankings']==data['rankings']
    assert (pol['automatic'],pol['deploy'])==tuple(data['decisions'])
    assert pol['cv'][0]['theta']==data['theta']
    if 'held' not in data:
        return pol,None
    held = {n:{k:decode(v) for k,v in tracks.items()} for n,tracks in data['held'].items()}
    assert set(train)==set(held) and all(set(v)==set('abcd') for v in held.values())
    result = summarize({'policy':pol},held)
    for method,v in result['policies'].items():
        assert abs(v['mean_regret']-data['regrets'][method])<1e-12
    return pol,result


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    p,r = replay(json.loads((HERE.parent/'reports/P03I-groups.json').read_text('utf8')))
    print('CV',p['cv'][0])
    print('Automatic',p['automatic'],'deploy',p['deploy'])
    if r:
        print('Fast alerts',r['all_alerts'])
        for k,v in r['policies'].items():
            print(k,v['program'],'E',v['mean'],'regret',v['mean_regret'],'fast',v['fast_regret'])
