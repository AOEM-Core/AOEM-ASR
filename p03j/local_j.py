"""Paths and local read-only adapters for the frozen AOEM/Vulkan program pool."""
import sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'p03i'))
from common_i import (I,p3,p2,x,read,store,digest,checked_dir,validate_frames,frames,
                      disk_hashes,frozen,names,player,gpu,evaluate,hot,previous,
                      np,meta,rig,ids,params,G,base,timing,fingerprint)
from arcs_j import plan,DEV

J=x/'J01'
D=p3/'Design03J'
B=p3/'Blind03J'


def check(root):
    jobs=read(root/'plan.json')['tasks']
    expected=plan(DEV,False) if root==D else read(J/'controls.json')['jobs']
    assert jobs==expected
    assert read(root/'plan.json')['source_sha256']==read(p3/'Design03I/plan.json')['source_sha256']
    seen={tuple(v[1:6]) for v in jobs}
    assert len(seen)==len(jobs)
    for k in ['Design03I','Blind03I','Rapid03I','Design03H','Blind03H','Design03G','Blind03G',
              'Design03F','Blind03F','Design03E','Blind03E','Light03']+(['Design03J'] if root==B else []):
        assert not seen.intersection(tuple(a[1:6]) for a in read(p3/k/'plan.json')['tasks'])
    if root==B:
        assert read(J/'blind_bind.json')['decision']==digest(J/'decision.json')
    else:
        assert read(J/'dev_bind.json')['code']==digest(HERE/'arcs_j.py')
    return jobs
