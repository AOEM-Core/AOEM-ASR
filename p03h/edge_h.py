"""Post-failure regression only. Compare coverage under existing single and 4x sample modes."""
from common_h import *
from player import load


def check():
    lock = read(H/'lock.json')
    assert lock['top'] == 'p03'
    assert [digest(base/k) for k in ('scene.bin','vert.spv')] == lock['programs']['p03']
    root = p3/'Blind03H'
    ids = [j[0] for j in read(root/'plan.json')['tasks']]
    assert len(ids) == len(set(ids)) == 72
    refs = tests(root, ids)
    pix = np.empty((480, 640, 4), '<f4')
    result = dict(lock=digest(H/'lock.json'), roi=sum(int(r['roi'].sum()) for r in refs))
    missing = {}
    for aa, mode in [(False, 'single'), (True, 'msaa4')]:
        stats = dict(empty=0, negative=0, missing_lip=0, errors=[], failures={}, probe={})
        with load(base, aa) as pl:
            for r in refs:
                pl.render(r['pose'], dst=pix.ctypes.data)
                assert np.isfinite(pix).all()
                rgb = pix[:,:,:3]
                mask = r['roi']
                name = r['name']
                gap = mask & (pix[:,:,3] == 0)
                neg = int((rgb[mask] < 0).sum())
                stats['empty'] += int(gap.sum())
                stats['missing_lip'] += int((gap & r['lip']).sum())
                stats['negative'] += neg
                stats['errors'].append(float(abs(rgb[mask]-r['ref'][mask]).mean()))
                if gap.any() or neg:
                    stats['failures'][name] = [int(gap.sum()), neg]
                if not aa and gap.any():
                    missing[name] = gap.copy()
                if name in missing:
                    y, x = np.where(missing[name])
                    stats['probe'][name] = dict(pixels=np.stack([x,y],1).tolist(),
                        depth=pix[y,x,3].tolist(), ref=r['ref'][y,x].tolist(), rgb=rgb[y,x].tolist(),
                        depth_left=pix[y,np.maximum(x-1,0),3].tolist(),
                        depth_right=pix[y,np.minimum(x+1,639),3].tolist())
        result[mode] = stats
        print(mode, stats['empty'], stats['negative'], stats['missing_lip'], stats['failures'],
              np.mean(stats['errors']), flush=True)
    store(H/'edge.json', result)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    check()
