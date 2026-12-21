"""Score a sealed set of choices. Held answers are read only by compare()."""
import numpy as np
from rank_k import WEIGHTS,LIMIT
from selector_j import predict,kernel,matrix,losses


def baselines(old,features):
    dev=old['training']
    names,x,y,_,groups=matrix(dev)
    kind,h,penalty=old['theta']
    assert names[:4]==['p03','exp','rational','field1'] and penalty==0.
    v=predict(dev,features,old['theta'])
    w=kernel(x,groups,np.array(features),kind,h)
    linear=w@(y[:,3]-y[:,1])
    np.testing.assert_allclose(linear,w@y[:,3]-w@y[:,1],rtol=0,atol=2e-14)
    return [dict(j=r['pick'],j_alert=r['alerts'],linear=float(gap),
                 j_gap=r['forecast']['field1']-r['forecast']['exp'],
                 old=old['old']['pick'],old_alert=old['old']['alerts']) for gap,r in zip(linear,v,strict=True)]


def compare(predictions,baselines,held,probes):
    assert len(predictions)==len(baselines)==len(held)==len(probes)==8
    names=list(held[0]['values'])
    assert names[:4]==['p03','exp','rational','field1'] and all(list(r['values'])==names for r in held)
    y=np.stack([losses(row['values'])[0] for row in held])
    correct=y.argmin(1)
    delta=y[:,3]-y[:,1]
    pair=lambda gap:'field1' if gap<0 else 'exp'
    picks={'I':[b['old'] for b in baselines],'J':[b['j'] for b in baselines],
           'linear':[pair(b['linear']) for b in baselines],
           'pose':[pair(p['pose']) for p in predictions],
           'pair':[p['raw'] for p in predictions],'guard':[p['pick'] for p in predictions],
           'field1':['field1']*8,'manual':['p03']*8}
    results={}
    for k,choices in picks.items():
        scores=y[np.arange(8),[names.index(c) for c in choices]]
        gap=scores-y.min(1)
        moved=np.array(choices)!='exp'
        better=scores<y[:,1]
        results[k]=dict(picks=choices,avg=float(gap.mean()),worst=float(gap.max()),
                        fast=float(gap[[1,2,3,5,6,7]].mean()),regret=gap.tolist(),
                        pair_hits=int((scores==y[:,[1,3]].min(1)).sum()) if set(choices)<={'exp','field1'} else None,
                        good=int((moved&better).sum()),bad=int((moved&~better).sum()))
    alarms={}
    bad=y[:,1:]>LIMIT
    for label,rows,key in [('I',baselines,'old_alert'),('J',baselines,'j_alert'),
                           ('direct',predictions,'uncalibrated'),('guard',predictions,'alerts')]:
        flag=np.array([[n in row[key] for n in names[1:]] for row in rows])
        alarms[label]=dict(tp=int((flag&bad).sum()),tn=int((~flag&~bad).sum()),
                           fp=int((flag&~bad).sum()),fn=int((~flag&bad).sum()))
    trend=np.array([h['signal'] for h in held])
    signs={}
    for k,raw in [('exp',np.diff(np.array([r['probe'] for r in probes])[:,:,12])),
                  ('field1',np.diff(np.array([r['probe'] for r in probes])[:,:,17])),
                  ('learned',np.array([r['trend'] for r in predictions]))]:
        hits=np.sign(trend)==np.sign(raw)
        signs[k]=dict(hits=int(hits.sum()),mae=float(abs(raw-trend).mean()),segments=hits.sum(1).tolist())
    def parts(v):
        return WEIGHTS*(np.array(v['field1'])-v['exp'])/v['p03']
    actual=np.array([parts(r['values']) for r in held])
    est=np.array([p['parts'] for p in predictions])
    np.testing.assert_allclose(actual.sum(1),delta,atol=1e-12)
    np.testing.assert_allclose(est.sum(1),[p['gap'] for p in predictions],atol=1e-12)
    metrics={}
    for k,d in [('J',[b['j_gap'] for b in baselines]),('linear',[b['linear'] for b in baselines]),
                ('pose',[p['pose'] for p in predictions]),('pair',est.sum(1))]:
        metrics[k]=dict(hits=int((np.sign(d)==np.sign(delta)).sum()),mae=float(abs(delta-d).mean()))
    segments=[]
    for i,p in enumerate(predictions):
        truth={n for n,z in zip(names[1:],bad[i]) if z}
        flags=set(p['alerts'])
        segments.append(dict(pick=p['pick'],raw=p['raw'],reject=p['reject'],pred=100*p['gap'],
                             actual=100*float(delta[i]),winner=names[correct[i]],
                             regret=100*results['guard']['regret'][i],fp=sorted(flags-truth),
                             fn=sorted(truth-flags),scores=dict(zip(names,y[i].tolist())),
                             direction=np.sign(p['trend']).astype(int).tolist(),
                             truth=np.sign(trend[i]).astype(int).tolist()))
    return dict(strategies=results,alarms=alarms,trend=signs,pair=metrics,segments=segments,
                components=actual.tolist(),hits=(np.sign(est)==np.sign(actual)).sum(0).tolist())
