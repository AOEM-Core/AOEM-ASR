"""Separate engineering replay of the P03C centroid fragment, without changing the lock."""
from common_h import *


def regression():
    old = x/'Centroid01'
    lock = read(H/'lock.json')
    assert lock['top'] == 'p03' and read(H/'edge.json')['lock'] == digest(H/'lock.json')
    assert [digest(base/k) for k in ('scene.bin','vert.spv')] == lock['programs']['p03']
    assert read(old/'scores.json')['spv'] == digest(old/'centroid.spv')
    for f,h in read(base/'manifest.json')['files'].items():
        assert digest(base/f) == h
    dest = checked_dir(H/'Centroid')
    for name in ('player.py','controls.json','msaa.dll','vert.spv','formula.vert','scene.bin'):
        shutil.copyfile(base/name, dest/name)
    shutil.copyfile(old/'centroid.spv', dest/'frag.spv')
    shutil.copyfile(old/'centroid.frag', dest/'centroid.frag')
    # This experiment uses --aa only, with no change to the compiled optical program.
    store(dest/'structure.json', dict(parent=digest(H/'lock.json'), post_lock=True, launch='--aa'))
    root = p3/'Blind03H'
    ids = [j[0] for j in read(root/'plan.json')['tasks']]
    assert len(ids) == len(set(ids)) == 72
    refs = tests(root, ids)
    with Player(meta, (dest/'scene.bin').read_bytes(), dest/'msaa.dll',
                (dest/'vert.spv').read_bytes(), (dest/'frag.spv').read_bytes()) as pl:
        rows = compare(pl, refs)
        fp = fingerprint(pl)
    store(dest/'manifest.json', dict(format='ASR-03C-v1', files={p.name:digest(p) for p in dest.iterdir()},
                                    checks={'1':fp}))
    report = dict(lock=digest(H/'lock.json'), frames=rows, avg=avg(rows),
                  negative=sum(r['negative'] for r in rows), empty=sum(r['empty'] for r in rows))
    store(H/'centroid.json', report)
    print(report['negative'], report['empty'], report['avg'])


def audit():
    dest = H/'Centroid'
    report = read(H/'centroid.json')
    checks = read(dest/'manifest.json')
    log = read(H/'centroid_reload.json')
    assert report['lock'] == digest(H/'lock.json') == read(dest/'structure.json')['parent']
    assert [r['name'] for r in report['frames']] == [j[0] for j in read(p3/'Blind03H/plan.json')['tasks']]
    assert len(report['frames']) == 72
    for key in ('empty', 'negative'):
        assert sum(r[key] for r in report['frames']) == report[key] == 0
    assert avg(report['frames']) == report['avg']
    for f, h in checks['files'].items():
        assert digest(dest/f) == h
    assert digest(dest/'frag.spv') == read(x/'Centroid01/scores.json')['spv']
    assert [digest(dest/k) for k in ('scene.bin','vert.spv')] == read(H/'lock.json')['programs']['p03']
    assert log['samples'] == 1110 and log['readbacks'] == 0 and log['control_B'] == 64
    assert log['diagnostic'] == checks['checks']['1'] and len(log['diagnostic']) == 7
    print('Verified separate centroid regression', log['p95'], report['avg']['roi'])


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    if sys.argv[1:] == ['audit']:
        audit()
    else:
        regression()
