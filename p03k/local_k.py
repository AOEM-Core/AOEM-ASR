"""Local dependencies only. Keep asset data and unaggregated measurements outside Git."""
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'p03j'))
from local_j import (J,I,G,x,p3,p2,base,rig,ids,params,meta,read,store,digest,names,
                     validate_frames,checked_dir,previous,frozen,np,player,evaluate,
                     disk_hashes,hot,fingerprint,frames)
from common_i import gpu
from freeze_j import stats

K=x/'K01'
B=p3/'Blind03K'
PUBLIC=HERE.parent/'reports'
HISTORY=('Design03I','Blind03I','Rapid03I','Design03J','Blind03J')


def check(root):
    assert root==B
    plan=read(root/'plan.json')
    jobs=plan['tasks']
    assert jobs==read(K/'controls.json')['jobs'] and len(jobs)==128
    assert read(K/'blind_bind.json')['decision']==digest(K/'decision.json')
    assert plan['source_sha256']==read(p3/'Blind03J/plan.json')['source_sha256']
    return jobs


def independent(jobs):
    seen={tuple(j[1:6]) for j in jobs}
    assert len(seen)==len(jobs)
    for name in HISTORY+('Blind03H','Design03H','Blind03G','Design03G','Blind03F',
                         'Design03F','Blind03E','Design03E','Light03'):
        assert not seen.intersection(tuple(j[1:6]) for j in read(p3/name/'plan.json')['tasks'])
