"""Score only after all choices are sealed. Losses are differences in P03 units."""
import numpy as np
from selector_j import losses,LIMIT


def compare(selection,old,held):
    preds=selection['conditional']
    count=len(preds)
    assert count==len(held)==6
    names=list(held[0])
    assert all(list(row)==names for row in held)
    auto=sorted(set(names)-{'p03'})
    actual=np.stack([losses(row)[0] for row in held])
    oracle=actual.min(1)
    result={}
    choices={'manual':['p03']*count,'exp':['exp']*count,'field1':['field1']*count,
             'I':[old['pick']]*count,'conditional':[p['pick'] for p in preds]}
    for k,a in selection['ablations'].items():
        choices[k]=[r['pick'] for r in a]
    for k,order in choices.items():
        y=actual[np.arange(count),[names.index(n) for n in order]]
        gap=y-oracle
        auto_min=actual[:,[names.index(n) for n in auto]].min(1)
        result[k]=dict(picks=order,E=y.tolist(),mean=float(y.mean()),regret=gap.tolist(),
                       avg=float(gap.mean()),worst=float(gap.max()),
                       auto_avg=None if k=='manual' else float((y-auto_min).mean()),
                       fast=float(gap[[1,2,3,5]].mean()))
    def alerts(models):
        s=[]
        for r,y in zip(models,actual,strict=True):
            truth={n for n in auto if y[names.index(n)]>LIMIT}
            flag=set(r['alerts'])
            s.append(dict(tp=len(truth&flag),tn=len(set(auto)-truth-flag),
                          missed=sorted(truth-flag),false=sorted(flag-truth),
                          mae=float(np.mean([abs(r['forecast'][n]-y[names.index(n)]) for n in auto]))))
        return dict(rows=s,tp=sum(v['tp'] for v in s),tn=sum(v['tn'] for v in s),
                    fp=sum(len(v['false']) for v in s),fn=sum(len(v['missed']) for v in s),
                    mae=float(np.mean([v['mae'] for v in s])))
    checks={k:alerts(v) for k,v in dict(selection['ablations'],conditional=preds,I=[old]*count).items()}
    return dict(strategies=result,alerts=checks,oracle=[names[i] for i in actual.argmin(1)],
                E={n:y.tolist() for n,y in zip(names,actual.T)})
