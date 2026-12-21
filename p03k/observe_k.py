"""Blind observation and audit in a separate process from the predictor."""
from local_k import *
from freeze_k import verify,public
from metrics_k import compare
from history_k import reference
from observe_j import check_rows,collect
import observe_j
import json


def cache():
    # Reuse J's EXR reader with K's schedule, destination and source checks.
    observe_j.J,observe_j.check=K,check
    collect(B)


def measure(audit=False):
    verify()
    jobs=check(B)
    validate_frames(B,jobs)
    folder=K/B.name
    index=read(folder/'cache.json')
    assert list(index)==[j[0] for j in jobs]
    samples=[]
    for tag,a,b,t,y,l,seed,split,g in jobs:
        pose,h,k=index[tag]
        path=folder/(tag+'.npz')
        assert pose==[a,b,t,y,l,g] and k==digest(path)
        assert read(B/(tag+'.json'))['exr_sha256']==h
        if audit:
            assert digest(B/(tag+'.exr'))==h
        else:
            with np.load(path,allow_pickle=False) as v:
                samples.append((pose,*(v[key] for key in v.files)))
    masks={}
    for n in names:
        path=folder/(n+'.json')
        if not audit:
            with player(n) as pl:
                scores={jobs[i][7]:evaluate(pl,samples[i:i+16],True) for i in range(0,len(jobs),16)}
            store(path,scores)
        records=read(path)
        assert list(records)==[j[7] for j in jobs[::16]]
        for tag,row in records.items():
            check_rows(row,16)
            counts=([v[2] for v in row['rows']],[v[4:] for v in row['seq']])
            assert masks.setdefault(tag,counts)==counts
        print(n,flush=True)
    summary=outcomes()
    a=read(K/'decision.json')
    result=compare(a['pred'],a['refs'],summary,a['probes'])
    if audit:
        assert result==read(K/'review.json')
        assert public()==read(PUBLIC/'P03K-groups.json')
        assert summary==read(PUBLIC/'P03K-held.json')
    else:
        store(K/'review.json',result)
        store(K/'held.json',summary)


def outcomes():
    jobs=check(B)
    loc=K/B.name
    series={n:read(loc/(n+'.json')) for n in names}
    return [dict(values={n:stats(series[n][j[7]],n) for n in names},
                 signal=reference(B,loc,loc/'cache.json',jobs[i:i+16]))
            for i,j in enumerate(jobs) if i%16==0]


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    {'collect':cache,'score':measure,'audit':lambda:measure(True)}[sys.argv[1]]()
