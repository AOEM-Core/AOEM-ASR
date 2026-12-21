"""Prepare validation inputs on CPU after lock, never feed them to selection."""
import time
from common_i import *
from arcs_i import schedule


def planned():
    b = read(I/'Blind03I_bind.json')
    assert b['lock'] == digest(I/'lock.json')
    jobs = schedule(b['seeds'])
    plan = BLIND/'plan.json'
    assert (I/'lock.json').stat().st_mtime_ns < plan.stat().st_mtime_ns
    assert jobs == read(plan)['tasks']
    keys = {tuple(a[1:6]) for a in jobs}
    assert len(keys) == len(jobs) == 96
    for prev in ('Design03I','Blind03H','Design03H','Blind03G','Design03G',
                 'Blind03E','Design03E','Blind03F','Design03F','Light03'):
        assert not keys & {tuple(a[1:6]) for a in read(p3/prev/'plan.json')['tasks']}
    return jobs


def collect():
    jobs = planned()
    dest = checked_dir(I/'holdout')
    index = {}
    for tag,*_ in jobs:
        record = BLIND/(tag+'.json')
        stop = time.monotonic()+300
        while not record.exists():
            if time.monotonic()>stop:
                raise TimeoutError(tag)
            time.sleep(1)
        time.sleep(.08)
        pose,*arrays = frames(BLIND,[tag])[0]
        r = tests(BLIND,[tag])[0]
        assert pose == r.pop('pose') and tag == r.pop('name')
        path = dest/(tag+'.npz')
        np.savez(path,*arrays,**r)
        index[tag] = [pose, read(record)['exr_sha256'], digest(path)]
        if len(index)%24 == 0:
            print('reference', len(index), flush=True)
    store(I/'holdout.json', index)


def samples():
    jobs = planned()
    validate_frames(BLIND,jobs)
    assert read(BLIND/'plan.json')['source_sha256'] == read(DEV/'plan.json')['source_sha256']
    obs, refs = [], []
    index = read(I/'holdout.json')
    assert list(index)==[j[0] for j in jobs]
    for tag,(pose,h,k) in index.items():
        path = I/'holdout'/(tag+'.npz')
        assert read(BLIND/(tag+'.json'))['exr_sha256']==h and digest(path)==k
        with np.load(path,allow_pickle=False) as v:
            obs.append((pose, *(v['arr_'+str(i)] for i in range(5))))
            refs.append(dict(pose=pose,name=tag,**{k:v[k] for k in v.files if not k.startswith('arr_')}))
    return obs,refs


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    collect()
