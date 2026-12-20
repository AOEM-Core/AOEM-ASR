"""Pure ranking. Nothing in here reads image files or runtime assets."""
import itertools
import numpy as np
from structure import risk

# Published P03E/F composite. MDL-inspired description cost only in development selection.
WEIGHTS=np.array([.22,.26,.21,.07,.08,.06,.10])
LAMBDA=.004
def panel(values,lengths):
    # values: program -> one 7-vector per selected pair of consecutive frames
    rows={}
    for n,g in values.items():
        if n=='p03':continue
        s,m,d=risk(g,values['p03'],WEIGHTS)
        complexity=LAMBDA*np.log2(lengths[n]/lengths['exp'])
        rows[n]=dict(pre=float(s+complexity),average=m,penalty=float(complexity),
                     instability=float(max(d)-m),loo=d)
    order=sorted((r['pre'],n) for n,r in rows.items())
    leave=[min((r['loo'][i]+r['penalty'],n) for n,r in rows.items())[1] for i in range(len(values['p03']))]
    return dict(order=order,scores=rows,loo_winners=leave,retained=leave.count(order[0][1])/len(leave))
def tau(a,b):
    assert sorted(a)==sorted(b) and len(set(a))==len(a)
    return float(np.mean([1. if b.index(i)<b.index(j) else -1. for i,j in itertools.combinations(a,2)]))
def strata(rows,jobs,baseline):
    # Report raw per-group losses, not ratios of tiny per-frame errors.
    labels={'mouth':[str(i[1]) for i in jobs],
            'gain':['low' if i[-1]<.75 else 'high' if i[-1]>1.25 else 'mid' for i in jobs],
            'azimuth':['left' if i[5]<0 else 'right' for i in jobs]}
    out={}
    for group,keys in labels.items():
        sub={}
        for key in sorted(set(keys)):
            mask=np.array(keys)==key
            m=np.array(rows)[mask,:2].mean(0)
            ratio=float((m/np.array(baseline)[mask,:2].mean(0))@WEIGHTS[:2]/sum(WEIGHTS[:2]))
            sub[key]=dict(count=int(mask.sum()),mae=m.tolist(),ratio=ratio)
        out[group]=sub
    return out
def score_trial(all_stats,poses,panels):
    scores={};quality={}
    def arr(v):return np.r_[v['mae'],v['motion'][:4],v['gpu']]
    for n,r in all_stats.items():
        scores[n]=float(arr(r)/arr(all_stats['p03'])@WEIGHTS)
        quality[n]=strata(r['rows'],poses,all_stats['p03']['rows'])
    ordered=sorted([n for n in scores if n!='p03'],key=scores.get)
    report={}
    for arm,r in panels.items():
        orig=[n for _,n in r['order']]
        name=orig[0]
        report[arm]=dict(name=name,score=scores[name],regret=scores[name]-scores[ordered[0]],
                         rank=ordered.index(name)+1,tau=tau(orig,ordered))
    return dict(scores=scores,ranking=ordered,strata=quality,selections=report)
