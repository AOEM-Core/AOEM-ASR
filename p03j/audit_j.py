"""Reconcile original references, sealed choices and the public replay without rendering."""
from local_j import B,D,J,check,validate_frames,read,digest,names
from observe_j import check_rows
from freeze_j import verify
from export_j import export
from replay_j import replay,read_public


def audit_frames(root):
    jobs=check(root)
    validate_frames(root,jobs)
    cache=J/root.name
    index=read(cache/'cache.json')
    assert list(index)==[j[0] for j in jobs]
    for tag,a,b,t,y,l,seed,split,g in jobs:
        pose,h,k=index[tag]
        assert pose==[a,b,t,y,l,g]
        assert digest(root/(tag+'.exr'))==h==read(root/(tag+'.json'))['exr_sha256']
        assert digest(cache/(tag+'.npz'))==k
    masks={}
    for name in names:
        scores=read(cache/(name+'.json'))
        assert list(scores)==[j[7] for j in jobs[::16]]
        for key,r in scores.items():
            check_rows(r,16)
            sample_counts=([v[2] for v in r['rows']],[v[4:] for v in r['seq']])
            assert masks.setdefault(key,sample_counts)==sample_counts
    print(root.name,len(jobs),'frames,',len(names),'programs',flush=True)


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    verify()
    for root in (D,B):
        audit_frames(root)
    data=read_public()
    assert data==export(True)
    sel,result=replay(data)
    assert sel==read(J/'decision.json')['selection']
    print('Reconciled all local and public decisions',data['decision'])
