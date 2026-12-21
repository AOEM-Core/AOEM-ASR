"""Forensics after the frozen image gate stopped on P03, track b. Never certify or reselect."""
from blind_h import *
import ctypes as ct


def failures(player, items, rows):
    bad = []
    for item, row in zip(items, rows, strict=True):
        if not (row['empty'] or row['negative']):
            continue
        pix = np.empty((480, 640, 4), '<f4')
        player.render(item['pose'], dst=pix.ctypes.data)
        roi = item['roi']
        empty = (pix[...,3] == 0) & roi
        negative = np.any(pix[...,:3] < 0, axis=-1) & roi
        assert int(empty.sum()) == row['empty']
        assert int((pix[roi,:3] < 0).sum()) == row['negative']
        y, x = np.nonzero(empty | negative)
        bad.append(dict(name=row['name'], empty=row['empty'], negative=row['negative'],
                        roi=int(roi.sum()), xywh=[int(x.min()),int(y.min()),int(np.ptp(x)+1),int(np.ptp(y)+1)],
                        minimum=float(pix[roi,:3].min())))
    return bad


def run():
    root, jobs, lock = validate()
    trials, series = {}, {}
    ids = [r[0] for r in jobs]
    samples = frames(root, ids)
    ref = tests(root, ids)
    save = {lock['winners'][s] for s in ('manual', 'fixed', 'legacyG', 'legacy',
                                         'middle', 'fast', 'robust', 'pooled', 'deploy')}
    dest = checked_dir(p3/'Show03HInspect')
    for n in lock['programs']:
        series[n] = {}
        with player(n) as pl:
            for k, s in enumerate(FREQUENCIES):
                sl = slice(24*k, 24*k+24)
                stats = evaluate(pl, samples[sl], True)
                stats['gpu'] = read(H/(n+'.json'))['gpu']
                if n in save:
                    rows = compare(pl, ref[sl], dest)
                    stats['failures'] = failures(pl, ref[sl], rows)
                    print('ROI', n, s, stats['failures'], flush=True)
                    stats['pixel'] = avg(rows)
                    for name in ids[sl]:
                        (dest/(name+'.exr')).rename(dest/(n+'_'+name+'.exr'))
                series[n][s] = stats
        store(H/('blind_'+n+'.json'), series[n])
        print(n, [round(z['mae'][0], 7) for z in series[n].values()], flush=True)
    for k, s in enumerate(FREQUENCIES):
        trials[s] = score_trial({n:r[s] for n, r in series.items()}, jobs[k*24:k*24+24], lock['rank'])
    result = summary(lock, trials)
    defects = {n:[z for r in series[n].values() for z in r.get('failures', [])] for n in sorted(save)}
    assert defects['p03'], 'expected a reproducible gate failure'
    store(dest/'scores.json', dict(accepted=False, failures=defects, trials=trials, summary=result, shown=sorted(save), lock=digest(H/'lock.json')))
    print(result['average'])


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    run()
