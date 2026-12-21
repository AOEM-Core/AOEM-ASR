"""Directional transfer on the P03G nose patch. All fitting and diagnostics are offline."""
from pathlib import Path
import itertools
import random
import sys
from time import perf_counter

import numpy as np

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'p03g'))
import transfer as g

out = g.p3 / 'Compiler/H01/Nose'
lock_file = out / 'lock.json'
blind_file = out / 'blind.json'
sources = (g.lip, g.lip.parent.parent / 'rational/params.json')
seeds = tuple(range(516730, 516738))
families = ('exp', 'rational', 'continuous')
steps = (1, 4, 16, 64)
sizes = (6, 12, 24)
tracks = 'abc'
frames_per_track = 24


def hashes():
    paths = [Path(__file__), root / 'p03g/transfer.py', root / 'p03e/discover.py',
             root / 'p03d/data_d.py', *sources]
    return {str(p.parent.name + '/' + p.name): g.digest(p) for p in paths}


def matched(seed, directions):
    """A+ and D share the ordered scale and family draws. Only the direction pool changes."""
    pool = [(a, b, c, r, u, s) for a, b, c in itertools.permutations(range(3))
            for r, u, s in itertools.product([1, -1, 2, -2, .5, -.5], [False, True], [1, -1])
            if r != 1 or b < c]
    rng = random.Random(seed)
    family_rng = random.Random(seed + 1000)
    prior_rng = random.Random(seed + 2000)
    for _ in range(steps[-1]):
        fresh = [[rng.choice(pool), 2 ** rng.uniform(0, 5), family_rng.choice(families)]
                 for _ in range(2)]
        reused = [[prior_rng.choice(directions), p, f] for _, p, f in fresh]
        yield fresh, reused


def sweep(train, dev, programs):
    start = perf_counter()
    curve = {}
    best = float('inf')
    for index, ops in enumerate(programs, 1):
        program = g.fit(train.reshape(-1, 21), ops)
        loss = float(g.error(dev, program).mean())
        if loss < best:
            best = loss
            chosen = dict(program=program, index=index, dev=loss)
        if index in steps:
            curve[str(index)] = dict(chosen, seconds=perf_counter() - start)
    assert len(curve) == len(steps) and index == steps[-1]
    return curve


def prepare():
    if out.exists():
        raise FileExistsError(out)
    start = perf_counter()
    train, tm = g.frames([g.p3 / 'Light03' / f'flow{k:02}.exr'
                          for j in (0, 4, 2, 6) for k in range(j, 48, 8)], 128)
    dev, dm = g.frames([g.p3 / 'Design03F' / f'random{k}.exr' for k in range(12)], 128)
    load_seconds = perf_counter() - start
    source = g.read(sources[0])
    b = dict(ops=source['ops'], weights=source['weights'])
    directions = [op[0] for path in sources for op in g.read(path)['ops']]
    assert len(set(map(tuple, directions))) == len(directions) == 4
    start = perf_counter()
    loss = float(g.error(dev, b).mean())
    curves = {'B': {'0': {'0': dict(program=b, index=0, dev=loss, seconds=perf_counter() - start)}},
              'A': {}, 'C': {}}
    for size in sizes:
        for arm in ('AC' if size != 12 else 'CA'):
            curves[arm][str(size)] = g.sweep(train[:size], dev, None if arm == 'A' else b['ops'])
    threshold = 1.10 * min(curves[a]['24']['64']['dev'] for a in 'AC')
    assert abs(threshold - g.read(g.freeze)['threshold']) < 1.e-10
    for seed in seeds:
        pair = list(matched(seed, directions))
        if seed == seeds[0]:
            for (fresh, _), baseline in zip(pair, g.proposals(), strict=True):
                assert [op[:2] for op in fresh] == [op[:2] for op in baseline]
        for j in (0, 1) if seed % 2 == 0 else (1, 0):
            arm = ('A+', 'D')[j] + ('' if seed == seeds[0] else f'_{seed}')
            candidates = [row[j] for row in pair]
            curves[arm] = {str(n): sweep(train[:n], dev, candidates)
                           for n in (sizes if seed == seeds[0] else (24,))}
    out.mkdir(parents=True, exist_ok=False)
    g.store(lock_file, dict(hashes=hashes(), curves=curves, threshold=threshold, train=tm, dev=dm,
                           seeds=seeds, directions=directions, load_seconds=load_seconds,
                           validation=[f'{t}{i:02}' for t in tracks for i in range(frames_per_track)]))
    print('freeze', g.digest(lock_file), threshold, load_seconds)
    for arm, rows in curves.items():
        item = rows['0']['0'] if arm == 'B' else rows['24']['64']
        print(arm, item['dev'], item['index'], item['seconds'])


def evaluate(lock, obs):
    results = {}
    for arm, rows in lock['curves'].items():
        buf = []
        for size, curve in rows.items():
            for trials, item in curve.items():
                start = perf_counter()
                scores = g.error(obs, item['program'])
                elapsed = perf_counter() - start
                assert np.isfinite(scores).all()
                means = scores.reshape(len(tracks), frames_per_track).mean(1)
                refs = lock['train'][:int(size)] + lock['dev'] if arm != 'B' else []
                buf.append(dict(train=int(size), searches=int(trials), seconds=item['seconds'],
                                equivalent_cycles_s=sum(r[3] for r in refs),
                                mae=float(scores.mean()), scores=scores.tolist(), by_track=means.tolist(),
                                inference_s=elapsed, hit=bool(scores.mean() <= lock['threshold'])))
        results[arm] = buf
    return results


def report(results):
    for arm, rows in results.items():
        item = rows[-1]
        print(arm, item['mae'], item['by_track'], item['seconds'], item['inference_s'])
        print('hit', [(r['train'], r['searches']) for r in rows if r['hit']])
    for method in ('A+', 'D'):
        errors = [rows[-1]['mae'] for k, rows in results.items() if k.split('_')[0] == method]
        assert len(errors) == len(seeds)
        print(method, 'paired mean, median, min, max', np.mean(errors), np.median(errors),
              min(errors), max(errors))


def test(audit=False):
    if not audit and blind_file.exists():
        raise FileExistsError(blind_file)
    lock = g.read(lock_file)
    assert lock['hashes'] == hashes()
    folder = g.p3 / 'Blind03H'
    plan = folder / 'plan.json'
    assert lock_file.stat().st_mtime_ns < plan.stat().st_mtime_ns
    assert g.read(folder / 'complete.json')['source_unchanged']
    ids = lock['validation']
    assert len(ids) == len(set(ids)) == len(tracks) * frames_per_track
    assert set(ids) <= {row[0] for row in g.read(plan)['tasks']}
    start = perf_counter()
    obs, meta = g.frames([folder / (i + '.exr') for i in ids], 512)
    loaded = perf_counter() - start
    assert not {r[1] for r in meta} & {r[1] for r in lock['train'] + lock['dev']}
    results = evaluate(lock, obs)
    if audit:
        stored = g.read(blind_file)
        assert stored['lock'] == g.digest(lock_file) and stored['plan'] == g.digest(plan)
        assert stored['observations'] == meta and results.keys() == stored['results'].keys()
        for arm, rows in results.items():
            for row, prev in zip(rows, stored['results'][arm], strict=True):
                assert dict(row, inference_s=prev['inference_s']) == prev
        results = stored['results']
    else:
        g.store(blind_file, dict(results=results, lock=g.digest(lock_file), plan=g.digest(plan),
                                observations=meta, load_seconds=loaded))
    report(results)
    print('test', loaded, sum(row[3] for row in meta))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run with assertions')
    {'prepare': prepare, 'test': test, 'audit': lambda: test(True)}[sys.argv[1]]()
