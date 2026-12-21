"""Held-out accounting only. All policy inputs come from the pre-sampling lock."""
import numpy as np
from risk_i import WEIGHTS, THRESHOLD
from rank_g import tau


def totals(v):
    return np.array([*v['mae'], *v['motion'][:4], v['gpu']])


def summarize(lock, raw):
    pol = lock['policy']
    tracks = {}
    for s in 'abcd':
        ref = totals(raw['p03'][s])
        assert (ref > 0).all()
        ratios = {n:totals(r[s])/ref for n,r in raw.items()}
        losses = {n:float(x@WEIGHTS) for n,x in ratios.items()}
        order = sorted(pol['scores'], key=lambda n:(losses[n],n))
        best = min(losses,key=losses.get)
        tracks[s] = dict(E=losses, contributions={n:((x-1)*WEIGHTS).tolist() for n,x in ratios.items()},
                         ranking=order, auto_oracle=order[0], oracle=best)
    selections = {method:order[0] for method,order in pol['rankings'].items()}
    selections.update(automatic=pol['automatic'], deploy=pol['deploy'], manual='p03',
                      exp='exp', field1='field1', old='rational')
    means = {n:float(np.mean([r['E'][n] for r in tracks.values()])) for n in raw}
    fixed = min(means,key=means.get)
    selections['posthoc'] = fixed
    policies = {}
    for method,n in selections.items():
        e = [r['E'][n] for r in tracks.values()]
        rg = [r['E'][n]-r['E'][r['oracle']] for r in tracks.values()]
        item = dict(program=n, E=e, mean=means[n], regret=rg, worst=max(rg),
                    mean_regret=float(np.mean(rg)), fast_regret=float(np.mean(rg[1::2])),
                    fixed_regret=means[n]-means[fixed])
        if n != 'p03':
            rg12 = [r['E'][n]-r['E'][r['auto_oracle']] for r in tracks.values()]
            item.update(regret12=rg12, mean12=float(np.mean(rg12)),
                        ranks=[1+r['ranking'].index(n) for r in tracks.values()])
        key = 'none' if method=='automatic' else method
        if key in pol['rankings']:
            item['tau'] = float(np.mean([tau(pol['rankings'][key],t['ranking']) for t in tracks.values()]))
        policies[method] = item
    forecast = {}
    for n,r in pol['scores'].items():
        observed = [tracks[s]['E'][n] for s in 'bd']
        forecast[n] = dict(predicted=r['fast'], alert=r['alert'], observed=observed,
                           failed=max(observed)>THRESHOLD)
    def confusion(sub):
        counts = dict(tp=0,fp=0,tn=0,fn=0)
        for n in sub:
            f = forecast[n]
            counts[('t' if f['alert']==f['failed'] else 'f')+('p' if f['alert'] else 'n')] += 1
        return counts
    return dict(tracks=tracks, mean=means, policies=policies, forecast=forecast,
                all_alerts=confusion(forecast),
                core_alerts=confusion(['exp','rational','field1','field4','field8','multiply','continuous']))
