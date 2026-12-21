"""Evaluate frozen programs, fit a selector and seal all hypotheses before new sampling."""
from time import perf_counter
from common_i import *
from design_i import design
from collect_i import samples
from risk_i import policy, WEIGHTS
from graph_i import costs

RULES = ['common_i.py','design_i.py','cycles_i.py','collect_i.py','select_i.py',
         'graph_i.py','risk_i.py','arcs_i.py','blind_i.py','metrics_i.py','region_i.py',
         'package_i.py','capture_i.py','../p03h/common_h.py','../p03g/common_g.py',
         '../p03g/rank_g.py','../p03g/transfer.py','../p03e/discover.py','../p03e/score_e.py',
         '../p03e/variants.py','../p03f/common_f.py','../p03f/structure.py',
         '../p03/reference.py','../p03c/tournament.py','../p03/calibrate.py',
         '../p03d/match_d.py','../p03d/data_d.py','../p03c/player.py','../p02/evaluate.py']


def inputs():
    return ['design.json','Design03I_bind.json','cache.json','Region/lock.json',
            '../H01/lock.json','../G01/lock.json','../Release01/manifest.json','../Release01/msaa.dll',
            '../Stamp01/single.dll','../Stamp01/multi.dll','../Release01/scene.bin','../Release01/vert.spv',
            '../Centroid01/centroid.spv','../Centroid01/centroid.frag',
            '../../Design03I/plan.json','../../Design03I/complete.json']


def prereqs():
    assert not BLIND.exists() and not (I/'lock.json').exists()
    d = design()
    assert d == read(I/'design.json')
    bind = read(I/'Design03I_bind.json')
    assert bind == dict(lock=digest(I/'design.json'), script=digest(SRC/'cycles_i.py'))
    validate_frames(DEV,d['jobs'])
    assert WEIGHTS.tolist() == previous['weights']
    assert read(DEV/'plan.json')['source_sha256'] == read(p3/'Design03H/plan.json')['source_sha256']
    frozen()
    return d


def compute(n, d, obs):
    r = dict(gpu=gpu(n), pairs={}, tracks={})
    with player(n) as pl:
        for key, pairs in d['pairs'].items():
            r['pairs'][key] = [evaluate(pl,[obs[i],obs[j]],True) for i,j in pairs]
        for key in d['tracks']:
            r['tracks'][key] = evaluate(pl,[obs[key+f'{i:02}'] for i in range(24)],True)
    return r


def run():
    d = prereqs()
    obs = samples()
    assert list(obs) == [j[0] for j in d['jobs']]
    code = disk_hashes(SRC,RULES)
    hashes = disk_hashes(I,inputs())
    table = costs(G,names)
    assert all(table[n]['json'] == read(G/(n+'.json'))['description'] for n in names if n!='p03')
    ident = dict(code=code, files=hashes, programs=previous['programs'])
    token = I/'prereqs.json'
    if token.exists():
        assert read(token) == ident
    else:
        store(token,ident)
    results = {}
    for n in names:
        path = I/(n+'.json')
        start = perf_counter()
        if not path.exists():
            store(path, compute(n,d,obs))
        results[n] = read(path)
        print(n, round(perf_counter()-start,2), flush=True)
    locked = policy(results, table)
    assert not BLIND.exists()
    assert disk_hashes(SRC,RULES) == code and disk_hashes(I,inputs()) == hashes
    files = disk_hashes(I,inputs()+['prereqs.json']+[n+'.json' for n in names])
    store(I/'lock.json',dict(policy=locked, programs=previous['programs'], code=code, files=files))
    print(locked['automatic'], locked['deploy'], locked['cv'][0], digest(I/'lock.json'))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    run()
