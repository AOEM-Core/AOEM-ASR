"""One held-out evaluation with the policy and all program files pinned."""
from common_h import *
from arcs_h import make, FREQUENCIES
from rank_g import score_trial
from rank_h import summary


def validate():
    lock = read(H/'lock.json')
    verify(lock)
    bind = read(H/'Blind03H_bind.json')
    assert bind['lock'] == digest(H/'lock.json')
    root = p3/'Blind03H'
    assert (H/'lock.json').stat().st_mtime_ns < (root/'plan.json').stat().st_mtime_ns
    jobs = sum([make(seed, s) for seed, s in zip(bind['seeds'], FREQUENCIES)], [])
    validate_frames(root, jobs)
    keys = {tuple(a[1:6]) for a in jobs}
    assert len(keys) == len(jobs) == 72
    for prev in ('Design03H','Blind03G','Design03G','Blind03E','Design03E','Blind03F','Design03F','Light03'):
        assert not keys & {tuple(a[1:6]) for a in read(p3/prev/'plan.json')['tasks']}
    return root, jobs, lock


def run():
    root, jobs, lock = validate()
    trials, series = {}, {}
    ids = [r[0] for r in jobs]
    samples = frames(root, ids)
    ref = tests(root, ids)
    save = {lock['winners'][s] for s in ('manual', 'fixed', 'legacyG', 'legacy',
                                         'middle', 'fast', 'robust', 'pooled', 'deploy')}
    dest = checked_dir(p3/'Show03H')
    for n in lock['programs']:
        series[n] = {}
        with player(n) as pl:
            for k, s in enumerate(FREQUENCIES):
                sl = slice(24*k, 24*k+24)
                stats = evaluate(pl, samples[sl], True)
                stats['gpu'] = read(H/(n+'.json'))['gpu']
                if n in save:
                    rows = compare(pl, ref[sl], dest)
                    assert not sum(t['empty']+t['negative'] for t in rows)
                    stats['pixel'] = avg(rows)
                    for name in ids[sl]:
                        (dest/(name+'.exr')).rename(dest/(n+'_'+name+'.exr'))
                series[n][s] = stats
        store(H/('blind_'+n+'.json'), series[n])
        print(n, [round(z['mae'][0], 7) for z in series[n].values()], flush=True)
    for k, s in enumerate(FREQUENCIES):
        trials[s] = score_trial({n:r[s] for n, r in series.items()}, jobs[k*24:k*24+24], lock['rank'])
    result = summary(lock, trials)
    store(dest/'scores.json', dict(trials=trials, summary=result, shown=sorted(save), lock=digest(H/'lock.json')))
    print(result['average'])


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    run()
