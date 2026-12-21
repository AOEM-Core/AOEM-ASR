"""Read only P03H development files. Reconstruct risk from per-frame records."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import graph_i

ENV = dict(middle=.42, fast=.30, without_gain=.07, without_light=.07,
           without_camera=.07, without_pose=.07)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def vectors(r):
    def sample(pair):
        assert len(pair['rows']) == 2 and len(pair['seq']) == 1
        first = np.mean(pair['rows'], axis=0)[:2]
        second = pair['seq'][0][:4]
        np.testing.assert_array_equal(first, pair['mae'])
        np.testing.assert_array_equal(second, pair['motion'][:4])
        return [*first, *second, r['gpu']]
    result = np.array([[sample(p) for p in r['groups'][env]] for env in ENV])
    assert result.shape == (6, 6, 7) and np.isfinite(result).all()
    return result


def components(x, control, weights):
    def per_env(a, b):
        return [float(row @ weights) for row in
                a.mean(1)/np.maximum(b.mean(1), 1.e-10)]
    e = per_env(x, control)
    mass = list(ENV.values())
    avg = float(np.dot(mass, e))
    drops = [float(np.dot(mass, per_env(np.delete(x, k, 1), np.delete(control, k, 1))))
             for k in range(6)]
    tail = .2*(max(e)-avg)
    stability = .35*max(0., max(drops)-avg)
    return dict(mean=avg, tail=tail, stability=stability, loss=avg+tail+stability, loo=drops)


def run(root, out):
    h, g = root/'H01', root/'G01'
    lock = json.loads((h/'lock.json').read_text(encoding='utf8'))
    assert digest(h/'lock.json') == '187d663b5854db030a3aa73a4b1dd442214ac50ef48819ac23e10611910c4f7e'
    data, detail = {}, {}
    for n in lock['programs']:
        keys = [n+'.json', '../G01/'+n+'.json']
        if n != 'p03':
            keys.append('../G01/'+n+'/params.json')
        for key in keys:
            assert digest(h/key) == lock['files'][key], key
        batch, before = [json.loads((h/k).read_text(encoding='utf8')) for k in keys[:2]]
        assert batch['gpu'] == before['gpu'] and batch['description'] == before['description']
        data[n] = vectors(batch)
        if n != 'p03':
            recipe = json.loads((h/keys[-1]).read_text(encoding='utf8'))
            nodes = graph_i.graph(recipe)
            detail[n] = dict(description=batch['description'],
                             histogram=dict(sorted(Counter(t[0] for t in nodes).items())))
    costs = graph_i.costs(g, data)
    old = lock['rank']['robust']
    risks = {}
    for n, row in detail.items():
        assert costs[n]['json'] == row['description']
        assert costs[n]['graph'] == sum(row['histogram'].values())
        row.update(components(data[n], data['p03'], lock['weights']))
        risks[n] = row['loss']
        assert row['loo'] == old['scores'][n]['loo']
        for kind in ('json', 'graph'):
            delta = graph_i.PENALTY * math.log2(costs[n][kind]/costs['exp'][kind])
            row[kind] = dict(delta=delta, score=risks[n]+delta)
        assert row['json']['score'] == old['scores'][n]['pre']
    ranks = {m:graph_i.choose(risks, costs, m) for m in graph_i.METHODS}
    assert ranks['json'] == [n for _, n in old['order']]
    result = dict(lock=digest(h/'lock.json'), code=digest(HERE/'graph_i.py'),
                  audit=digest(Path(__file__)), costs=costs, detail=detail, ranks=ranks)
    out.mkdir(parents=True, exist_ok=False)
    with (out/'replay.json').open('x', encoding='utf8') as f:
        json.dump(result, f, indent=2, allow_nan=False)
    for n in ('exp', 'rational'):
        print(n, detail[n])
    for n, loss in sorted(risks.items(), key=lambda r:r[1]):
        print(n, costs[n]['json'], costs[n]['graph'], f'{loss:.9f}',
              f"{detail[n]['json']['score']:.9f}", f"{detail[n]['graph']['score']:.9f}")
    print('winners', {m:v[0] for m,v in ranks.items()})


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    run(Path(sys.argv[1]), Path(sys.argv[2]))
