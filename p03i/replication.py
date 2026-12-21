"""Held-out replication from seven published aggregate losses for each program and track."""
from replay_i import replay,decode
from risk_i import WEIGHTS,THRESHOLD
from metrics_i import totals
from repeat_i import LETTERS
import numpy as np


def summary(data, extra):
    pol,_ = replay(data)
    assert set(extra)==set(data['dev']) and all(set(a)==set(LETTERS) for a in extra.values())
    ratios = {}
    for n,series in extra.items():
        a = np.array([totals(decode(series[k])) for k in LETTERS])
        b = np.array([totals(decode(extra['p03'][k])) for k in LETTERS])
        assert (b>0).all() and np.allclose(a[:,6],data['dev'][n][-1][-1],rtol=1e-12)
        ratios[n] = (a/b)@WEIGHTS
    best = np.minimum.reduce(list(ratios.values()))
    auto = np.minimum.reduce([v for n,v in ratios.items() if n!='p03'])
    out = {}
    for n,v in ratios.items():
        out[n] = dict(E=v.tolist(),mean=float(v.mean()),regret=(v-best).tolist(),
                      avg=float((v-best).mean()),worst=float((v-best).max()),
                      avg12=None if n=='p03' else float((v-auto).mean()))
    checks = []
    for first in (0,2):
        failed = sorted(n for n,v in ratios.items() if max(v[first:first+2])>THRESHOLD)
        alerts = sorted(n for n,v in pol['scores'].items() if v['alert'])
        checks.append(dict(failed=failed, alerts=alerts, missed=sorted(set(failed)-set(alerts)),
                           false=sorted(set(alerts)-set(failed))))
    return dict(scores=out,checks=checks,oracle=[min(ratios,key=lambda n:ratios[n][i]) for i in range(4)])


if __name__=='__main__':
    import json
    from pathlib import Path
    if not __debug__:
        raise RuntimeError('Assertions required')
    d = json.loads((Path(__file__).resolve().parents[1]/'reports/P03I-groups.json').read_text())
    s = summary(d,d['rapid'])
    for n,v in s['scores'].items():
        print(n,v['mean'],v['avg'],v['worst'])
    print(s['oracle'],s['checks'])
