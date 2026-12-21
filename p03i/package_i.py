"""Seal the centroid packages for independent reload, plus separate GPU timestamp runs."""
import ctypes as ct
from common_i import *


def measured(n, aa):
    lib = x/'Stamp01'/('multi.dll' if aa else 'single.dll')
    frag = CENTROID/'centroid.spv' if aa else base/'frag.spv'
    with Player(meta,data(n),lib,(paths(n)/'vert.spv').read_bytes(),frag.read_bytes()) as pl:
        wall = [timing(pl,444,74)['p95'] for _ in range(3)]
        assert pl.copies == 0 and pl.count == 3*(444+74)
        stamp = pl.lib.batch_ns
        stamp.argtypes = [ct.c_void_p, ct.c_uint32]
        a = np.empty(pl.count,'<f8')
        assert stamp(a.ctypes.data,pl.count) == 0 and np.all(a>0)
        times = np.quantile(a.reshape(3,-1)[:,74:]*1e-6,.95,axis=1,method='inverted_cdf')
        return dict(p95_ms=times.tolist(), gpu=float(np.median(times)), wall_ms=wall,
                    allocations=list(pl.sizes[:3]), readbacks=pl.copies)


def export(n, lock):
    src = paths(n)
    root = checked_dir(I/('Player_'+n))
    buf = data(n)
    assert [sha(buf), digest(src/'vert.spv')] == lock['programs'][n]
    (root/'scene.bin').write_bytes(buf)
    store(root/'controls.json',dict(meta,scene_sha256=sha(buf)))
    for f in ('player.py','msaa.dll'):
        shutil.copyfile(base/f,root/f)
    shutil.copyfile(src/('formula.vert' if n=='p03' else 'vert.vert'),root/'formula.vert')
    shutil.copyfile(src/'vert.spv', root/'vert.spv')
    shutil.copyfile(CENTROID/'centroid.spv', root/'frag.spv')
    shutil.copyfile(CENTROID/'centroid.frag', root/'centroid.frag')
    recipe = read(src/('structure.json' if n=='p03' else 'params.json'))
    store(root/'structure.json',dict(candidate=n, lock=digest(I/'lock.json'), launch='--aa', parameters=recipe))
    with hot(n) as pl:
        fp = fingerprint(pl)
    store(root/'manifest.json',dict(format='ASR-03C-v1', files={f.name:digest(f) for f in root.iterdir()},
                                     checks={'1':fp}))
    return sum(f.stat().st_size for f in root.iterdir())


def run():
    lock = read(I/'lock.json')
    assert read(I/'Blind03I_bind.json')['lock'] == digest(I/'lock.json')
    assert read(BLIND/'complete.json')['source_unchanged']
    assert disk_hashes(SRC,lock['code']) == lock['code']
    assert disk_hashes(I,lock['files']) == lock['files']
    p = lock['policy']
    results = {}
    for i,n in enumerate(dict.fromkeys([p['automatic'],p['deploy'],'p03'])):
        sizes = export(n,lock)
        modes = ('single','centroid') if i%2 else ('centroid','single')
        results[n] = dict(asset_bytes=sizes, **{m:measured(n,m=='centroid') for m in modes})
        print(n, results[n],flush=True)
    store(I/'timing.json', results)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    run()
