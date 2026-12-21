"""Retain every held-out observation, including any image failures, in a single run."""
from common_i import *
from capture_i import samples
from metrics_i import summarize
import ctypes as ct
from evaluate import write_exr


def validate():
    lock = read(I/'lock.json')
    frozen()
    assert previous['programs'] == lock['programs']
    assert disk_hashes(SRC,lock['code']) == lock['code']
    assert disk_hashes(I,lock['files']) == lock['files']
    return lock


def measure(pl, refs, tag, dest):
    pix = np.empty((480,640,4),'<f4')
    rows = []
    for r in refs:
        pl.render(r['pose'],dst=pix.ctypes.data)
        if not np.isfinite(pix).all():
            raise ValueError('nonfinite image '+r['name'])
        mask = r['roi']
        rgb = pix[:,:,:3]
        gap = mask & (pix[...,3]==0)
        negative = int((rgb[mask]<0).sum())
        if dest:
            write_exr(dest/(tag+'_'+r['name']+'.exr'),rgb)
        err = np.abs(rgb-r['ref']).mean(axis=2)
        rows.append(dict(name=r['name'], roi=int(mask.sum()), empty=int(gap.sum()),
                         negative=negative, missing_lip=int((gap&r['lip']).sum()),
                         mae=float(err[mask].mean()), edge=float(err[r['edge']].mean())))
    return rows


def quality(rows):
    return dict(empty=sum(r['empty'] for r in rows), negative=sum(r['negative'] for r in rows),
                missing_lip=sum(r['missing_lip'] for r in rows), pixels=sum(r['roi'] for r in rows),
                fail=[r['name'] for r in rows if r['empty'] or r['negative']],
                roi=float(np.mean([r['mae'] for r in rows])), edge=float(np.mean([r['edge'] for r in rows])))


def run():
    lock = validate()
    obs, refs = samples()
    pol = lock['policy']
    show = list(dict.fromkeys([pol['automatic'],pol['deploy'],'p03','exp','field1','rational',
                               *[r[0] for r in pol['rankings'].values()]]))
    dest = checked_dir(p3/'Show03I')
    series, checks = {}, {}
    for n in names:
        series[n] = {}
        with player(n) as pl:
            for i,s in enumerate(TRACKS):
                stats = evaluate(pl,obs[24*i:24*(i+1)],True)
                stats['gpu'] = gpu(n)
                series[n][s] = stats
            if n in show:
                single = measure(pl,refs,n,None)
        store(I/('blind_'+n+'.json'),series[n])
        if n in show:
            with hot(n) as pl:
                aa = measure(pl,refs,n,dest)
            checks[n] = dict(single=quality(single), centroid=quality(aa))
            store(I/('coverage_'+n+'.json'),dict(single=single,centroid=aa))
        print(n, checks.get(n,{}),flush=True)
    result = summarize(lock,series)
    passed = not any(q['centroid']['fail'] for q in checks.values())
    store(dest/'scores.json',dict(result=result, quality=checks, shown=show, centroid_passed=passed,
                                  lock=digest(I/'lock.json')))
    print(pol['automatic'], pol['deploy'], result['mean'], passed)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    run()
