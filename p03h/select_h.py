"""Offline calibration of the selector only. No weights or shaders are changed."""
from common_h import *
from design_h import experiment
from rank_h import rankings, WEIGHTS
from time import perf_counter

RULES = ['design_h.py', 'cycles_h.py', 'select_h.py', 'rank_h.py', 'common_h.py',
         'arcs_h.py', 'blind_h.py', 'transfer_h.py', '../p03g/common_g.py', '../p03g/rank_g.py',
         '../p03g/transfer.py', '../p03e/score_e.py', '../p03e/variants.py', '../p03f/common_f.py',
         '../p03f/structure.py', '../p03/reference.py', '../p03c/tournament.py', '../p03/calibrate.py',
         '../p03d/match_d.py', '../p03d/data_d.py', '../p03e/discover.py']


def prerequisites():
    assert not (p3/'Blind03H').exists() and not (H/'lock.json').exists()
    design = read(H/'design.json')
    assert design == json.loads(json.dumps(experiment()))
    bind = read(H/'Design03H_bind.json')
    assert digest(H/'design.json') == bind['lock']
    assert digest(SOURCE/'cycles_h.py') == bind['script']
    assert previous['weights'] == WEIGHTS.tolist() == W.tolist()
    for k, h in previous['files'].items():
        assert digest(G/k) == h, k
    assert pins(names) == previous['programs']
    assert (H/'Nose/lock.json').is_file()
    assert read(G/'Blind03G_bind.json')['lock'] == digest(G/'lock.json')
    return design


def panels(records):
    values = {g: {n: np.array([vec(dict(p, gpu=r['gpu'])) for p in r['groups'][g]])
                  for n, r in records.items()} for g in records['p03']['groups']}
    return rankings(values, {n:r['description'] for n, r in records.items()}, previous)


def run():
    design = prerequisites()
    root = p3/'Design03H'
    validate_frames(root, design['jobs'])
    ids = [a[0] for a in design['jobs']]
    assert len(set(ids)) == len(ids) == 96
    code = {k:digest(SOURCE/k) for k in RULES}
    samples = dict(zip(ids, frames(root, ids)))
    results = {}
    for n in np.random.default_rng(3902).permutation(names).tolist():
        start = perf_counter()
        g = read(G/(n+'.json'))
        # Same binaries, same timestamp series for both policies. Recheck the winner separately.
        r = dict(gpu=g['gpu'], description=g['description'], groups={})
        with player(n) as pl:
            for name, pairs in design['pairs'].items():
                r['groups'][name] = [evaluate(pl, [samples[i], samples[j]], True) for i, j in pairs]
        store(H/(n+'.json'), r)
        results[n] = r
        print(n, round(perf_counter()-start, 2), flush=True)
    groups, stability = panels(results)
    winners = {g:t['order'][0][1] for g, t in groups.items()}
    top = groups['robust']['deploy']
    winners.update(deploy=top, fixed='exp', manual='p03')
    files = ['design.json', 'Design03H_bind.json', 'Nose/lock.json', '../G01/lock.json',
             '../../Design03H/plan.json', '../../Design03H/complete.json']
    files += [n+'.json' for n in names] + ['../G01/'+k for k in previous['files']]
    assert code == {k:digest(SOURCE/k) for k in RULES}
    assert not (p3/'Blind03H').exists()
    store(H/'lock.json', dict(top=top, rank=groups, stability=stability, winners=winners,
          weights=WEIGHTS.tolist(), programs=previous['programs'], code=code,
          files={k:digest(H/k) for k in files}))
    print(winners, digest(H/'lock.json'), flush=True)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    run()
