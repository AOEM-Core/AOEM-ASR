"""Cross-region ablation. Calibration, graph construction and evaluation are offline."""
from itertools import permutations, product
from pathlib import Path
from random import Random
import sys
from time import perf_counter

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'p03g'))
import transfer as g

DEST = g.p3/'Compiler/I01/Region'
LOCK = DEST/'lock.json'
TEST = DEST/'test.json'
SOURCE = g.lip, g.lip.parent.parent/'rational/params.json', g.p3/'Compiler/H01/Nose/lock.json'
BANKS = ('direction', 'response', 'scale')
SEEDS = tuple(range(789106, 789114))
ARMS = ('A', 'D', 'F', 'P', 'DF', 'DP', 'FP', 'DFP')
FRESH = [(a, b, c, r, u, s) for a, b, c in permutations(range(3))
         for r, u, s in product([1, -1, 2, -2, .5, -.5], [False, True], [1, -1])
         if r != 1 or b < c]
FAMILIES = ('exp', 'rational', 'continuous')
TRACKS = 'abcd'
STEPS = 64


def hashes():
    files = [Path(__file__), ROOT/'p03g/transfer.py', ROOT/'p03d/data_d.py',
             ROOT/'p03e/discover.py', ROOT/'p03/calibrate.py', *SOURCE]
    return {f.parent.name+'/'+f.name: g.digest(f) for f in files}


def extract():
    exp, rational, nose = map(g.read, SOURCE)
    directions = [op[0] for r in [exp, rational] for op in r['ops']]
    chosen = [rows['24']['64']['program'] for key, rows in nose['curves'].items()
              if key.split('_')[0] == 'D']
    # Preserve response and scale frequencies but sever their source pairings.
    responses = sorted(op[2] for r in chosen for op in r['ops'])
    scales = sorted(op[1] for r in chosen for op in r['ops'])
    assert len(set(map(tuple, directions))) == 4
    assert set(responses) == set(FAMILIES) and len(responses) == len(scales) == 16
    assert all(np.isfinite(p) and p > 0 for p in scales)
    for name, values in zip(BANKS, (directions, responses, scales), strict=True):
        g.store(DEST/(name+'.json'), dict(component=name, values=values))
    return dict(lip={k:exp[k] for k in ('ops','weights')}, nose=chosen[0])


def restore():
    values = []
    for name in BANKS:
        obj = g.read(DEST/(name+'.json'))
        assert obj['component'] == name
        values.append(obj['values'])
    return values


def proposals(seed, banks):
    # The same six random draws serve all eight arms at each operator slot.
    d, f, p = banks
    rng = Random(seed)
    for _ in range(STEPS):
        choices = [(rng.choice(FRESH), rng.choice(FAMILIES), 2**rng.uniform(0, 5),
                    rng.choice(d), rng.choice(f), rng.choice(p)) for _ in range(2)]
        yield {arm: [[list(z[3 if 'D' in arm else 0]), z[5 if 'P' in arm else 2],
                      z[4 if 'F' in arm else 1]] for z in choices] for arm in ARMS}


def sample(files, count):
    obs, meta = [], []
    for file in files:
        row = g.read(file.with_suffix('.json'))
        assert row['exr_sha256'] == g.digest(file)
        a, _ = g.layers(file)
        v = g.camera(row['yaw'])
        x, y, z = [1000*a['Position.'+k] for k in 'XYZ']
        m = ((a['Object Index.X'] == 1) & (np.abs(x-.5) > 26.5) & (np.abs(x-.5) < 34)
             & (y < -68) & (z > 766) & (z < 774))
        n = np.stack([a['Normal.'+k][m] for k in 'XYZ'], axis=-1)
        ok = (np.linalg.norm(n, axis=1) > .99) & (n@v > .18)
        sides = [np.flatnonzero(ok & ((x[m]-.5)*s > 0)) for s in (-1, 1)]
        assert min(map(len, sides)) >= count, (file.name, list(map(len, sides)))
        take = np.concatenate([ii[np.linspace(0, len(ii)-1, count, dtype=int)] for ii in sides])
        obs.append(np.column_stack([g.raw(n[take], v, row['suns']), g.spec(a)[m][take]]))
        meta.append(dict(id=file.stem, digest=row['exr_sha256'], visible=list(map(len,sides)),
                         pose=[row[k] for k in ('start','end','fraction','yaw','lighting','gain')]))
    arr = np.stack(obs)
    assert np.isfinite(arr).all() and arr.shape == (len(files), 2*count, 21)
    return arr, meta


def prepare():
    assert not (g.p3/'Blind03I').exists()
    train, train_ids = sample([g.p3/'Light03'/f'flow{k:02}.exr' for k in range(0,48,2)], 64)
    dev, dev_ids = sample([g.p3/'Design03F'/f'random{k}.exr' for k in range(12)], 64)
    DEST.mkdir(exist_ok=False)
    controls = extract()
    banks = restore()
    best, counts = {}, {}
    for seed in SEEDS:
        start = perf_counter()
        winners = {}
        seen = {arm:set() for arm in ARMS}
        for j, step in enumerate(proposals(seed, banks), 1):
            for arm, ops in step.items():
                stamp = tuple(sorted((tuple(k), p, f) for k, p, f in ops))
                seen[arm].add(stamp)
                model = g.fit(train.reshape(-1,21), ops)
                loss = float(g.error(dev, model).mean())
                assert np.isfinite(loss)
                if arm not in winners or loss < winners[arm]['loss']:
                    winners[arm] = dict(index=j, loss=loss, program=model)
        best[str(seed)] = winners
        counts[str(seed)] = {arm:len(v) for arm, v in seen.items()}
        print(seed, round(perf_counter()-start, 2), {a:round(r['loss'],8) for a,r in winners.items()}, flush=True)
    assert not (g.p3/'Blind03I').exists()
    bank_hash = {k:g.digest(DEST/(k+'.json')) for k in BANKS}
    validation = [f'{s}{i:02}' for s in TRACKS for i in range(24)]
    g.store(LOCK, dict(code=hashes(), bank_hash=bank_hash, steps=STEPS, validation=validation,
                       train=train_ids, dev=dev_ids, winners=best, controls=controls, unique=counts))
    print('lock', g.digest(LOCK))


def verify():
    state = g.read(LOCK)
    assert state['code'] == hashes() and state['steps'] == STEPS
    for key, val in state['bank_hash'].items():
        assert val == g.digest(DEST/(key+'.json'))
    for seed in SEEDS:
        frozen = state['winners'][str(seed)]
        assert set(frozen) == set(ARMS)
        choices = list(proposals(seed, restore()))
        for arm, item in frozen.items():
            assert item['program']['ops'] == choices[item['index']-1][arm]
    return state


def summary(result):
    mean = {a:float(np.mean([r[a]['mae'] for r in result.values()])) for a in ARMS}
    for arm, v in mean.items():
        err = np.array([r[arm]['mae'] for r in result.values()])
        wins = sum(r[arm]['mae'] < r['A']['mae'] for r in result.values())
        print(arm, 'mean', v, 'vs A', wins, min(err), max(err),
              np.array([r[arm]['by_track'] for r in result.values()]).mean(0))
    for component in 'DFP':
        pairs = [(a, ''.join(k for k in 'DFP' if k == component or k in a))
                 for a in ARMS if component not in a]
        before = np.mean([mean[a] for a,b in pairs])
        after = np.mean([mean[b] for a,b in pairs])
        print(component, 'paired marginal', before, after, (1-after/before)*100)


def test(audit=False):
    state = verify()
    folder = g.p3/'Blind03I'
    plan = folder/'plan.json'
    assert LOCK.stat().st_mtime_ns < plan.stat().st_mtime_ns
    assert g.read(folder/'complete.json') == dict(source_unchanged=True, count=96)
    assert state['validation'] == [a[0] for a in g.read(plan)['tasks']]
    obs, meta = sample([folder/(k+'.exr') for k in state['validation']], 256)
    for key in ('digest','pose'):
        assert not any(a[key] == b[key] for a in meta for b in state['train']+state['dev'])
    def evaluate(program):
        scores = g.error(obs, program)
        assert np.isfinite(scores).all()
        return dict(mae=float(scores.mean()), by_track=scores.reshape(len(TRACKS),24).mean(1).tolist(),
                    by_frame=scores.tolist())
    result = {key:{a:evaluate(w['program']) for a,w in winners.items()}
              for key, winners in state['winners'].items()}
    controls = {key:evaluate(model) for key,model in state['controls'].items()}
    record = dict(lock=g.digest(LOCK), plan=g.digest(plan), observations=meta, result=result, controls=controls)
    if audit:
        assert g.read(TEST) == record
    else:
        g.store(TEST, record)
    summary(result)
    print('fixed controls', {k:v['mae'] for k,v in controls.items()})


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions enabled')
    {'prepare':prepare, 'verify':verify, 'test':test, 'audit':lambda:test(True)}[sys.argv[1]]()
