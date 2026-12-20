"""Read-only checks. Block deletion is descriptive, never fed into the selector."""
from common_f import *
from structure import risk

def audit():
    lock=read(F/'lock.json')
    assert lock['weights']==W.tolist()
    for folder,keys in [(F,'files'),(here,'code')]:
        for name,h in lock[keys].items():assert digest(folder/name)==h
    for n in ['exp','rational']:
        assert lock['programs'][n]==read(OLD/'lock.json')['programs'][n]
        for k in ['params.json','vert.vert','wet','views','vert.spv']:
            assert digest(F/n/k)==digest(OLD/n/k)
    design=read(F/'design.json')
    assert design['jobs']==read(p3/'Design03F/plan.json')['tasks']
    assert [j[-1] for j in design['jobs'][:12]]==[j[-1] for j in design['jobs'][12:]]
    assert (np.arange(6)*12+np.argmax(np.array(design['info']).reshape(6,12),1)).tolist()==design['active']
    for arm,order in lock['rank'].items():
        group={}
        for n in lock['programs']:
            d=read(F/(n+'.json'))
            group[n]=np.array([vec(dict(p,gpu=d['gpu'])) for p in d[arm]])
        assert sorted([risk(v,group['p03'],W)[0],n] for n,v in group.items() if n!='p03')==order
    summary=read(p3/'Show03F/scores.json')
    assert digest(F/'lock.json')==read(F/'Blind03F_bind.json')['lock']==summary['lock']
    assert (F/'lock.json').stat().st_mtime_ns<(p3/'Blind03F/plan.json').stat().st_mtime_ns
    assert read(p3/'Blind03F/complete.json')['source_unchanged']
    def blocks(a):
        for k in range(6):
            rows=[s[:2] for i,s in enumerate(a['rows']) if i//4!=k]
            seq=[s[:4] for i,s in enumerate(a['seq']) if k not in (i//4,(i+1)//4)]
            yield np.r_[np.mean(rows,0),np.mean(seq,0),a['gpu']]
    ref=np.array(list(blocks(read(F/'blind_p03.json'))))
    for n,r in summary['results'].items():
        a=read(F/('blind_'+n+'.json'))
        assert len(a['rows'])==24 and len(a['seq'])==23
        assert np.allclose(np.mean(a['rows'],0)[:2],r['mae'])
        assert np.allclose(np.mean(a['seq'],0),r['motion'])
        assert np.isclose(vec(r)/vec(summary['results']['p03'])@W,r['score'])
        scores=np.array(list(blocks(a)))/ref@W
        print(n,*(round(float(q),7) for q in vec(r)),round(r['score'],6),read(F/(n+'.json'))['bytes'],round(min(scores),5),round(max(scores),5))
    log=read(F/'reload.json')
    assert log['diagnostic']==read(F/'Candidate/manifest.json')['checks']['0']
    assert log['readbacks']==0 and log['control_B']==64 and log['samples']==1110
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    audit()
