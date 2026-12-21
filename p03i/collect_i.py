"""CPU-only preparation. Read finished EXRs once, keyed by source digests."""
import time
from common_i import *


def collect():
    planned = read(I/'design.json')['jobs']
    assert planned == read(DEV/'plan.json')['tasks']
    dest = checked_dir(I/'cache')
    index = {}
    for tag, *_ in planned:
        record = DEV/(tag+'.json')
        stop = time.monotonic()+300
        while not record.exists():
            if time.monotonic() > stop:
                raise TimeoutError(tag)
            time.sleep(1)
        time.sleep(.08)
        pose, *arrays = frames(DEV,[tag])[0]
        path = dest/(tag+'.npz')
        np.savez(path, *arrays)
        index[tag] = [pose, read(record)['exr_sha256'], digest(path)]
        if len(index)%24 == 0:
            print('observed', len(index), flush=True)
    store(I/'cache.json', index)


def samples():
    out = {}
    for tag,(pose,h,k) in read(I/'cache.json').items():
        path = I/'cache'/(tag+'.npz')
        assert read(DEV/(tag+'.json'))['exr_sha256'] == h and digest(path) == k
        with np.load(path,allow_pickle=False) as v:
            out[tag] = (pose, *(v[a] for a in v.files))
    return out


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    collect()
