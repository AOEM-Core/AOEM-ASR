"""Cache observations offline. No reference images or statistics in the live path."""
import time
from local_j import *
from audit_i import check_rows


def collect(root):
    jobs=check(root)
    dest=checked_dir(J/root.name)
    index={}
    for tag,*_ in jobs:
        start=time.monotonic()
        while not (root/(tag+'.json')).exists():
            if time.monotonic()-start>300:
                raise TimeoutError(tag)
            time.sleep(.7)
        time.sleep(.14)
        pose,*arrays=frames(root,[tag])[0]
        path=dest/(tag+'.npz')
        np.savez(path,*arrays)
        index[tag]=[pose,read(root/(tag+'.json'))['exr_sha256'],digest(path)]
        if len(index)%16==0:
            print('cached',len(index),flush=True)
    store(dest/'cache.json',index)


def measure(root,audit=False):
    tasks=check(root)
    validate_frames(root,tasks)
    dest=J/root.name
    idx=read(dest/'cache.json')
    assert list(idx)==[j[0] for j in tasks]
    if root==B:
        from freeze_j import verify
        verify()
    else:
        frozen()
        assert not B.exists()
    inputs=[]
    for tag,a,b,t,y,l,seed,split,g in tasks:
        path=dest/(tag+'.npz')
        pose,h,k=idx[tag]
        assert pose==[a,b,t,y,l,g] and digest(path)==k
        assert read(root/(tag+'.json'))['exr_sha256']==h
        if audit:
            assert digest(root/(tag+'.exr'))==h
        else:
            with np.load(path,allow_pickle=False) as v:
                inputs.append((pose,*(v[key] for key in v.files)))
    for n in names:
        f=dest/(n+'.json')
        if not audit:
            with player(n) as pl:
                record={tasks[i][7]:evaluate(pl,inputs[i:i+16],True) for i in range(0,len(tasks),16)}
            store(f,record)
        r=read(f)
        assert list(r)==[j[7] for j in tasks[::16]]
        for row in r.values():
            check_rows(row,16)
        print(n,flush=True)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    root={'dev':D,'blind':B}[sys.argv[1]]
    {'collect':collect,'score':measure,'audit':lambda root:measure(root,True)}[sys.argv[2]](root)
