"""Fixed interpretation of balanced repeats. No selector reads any holdout."""
from common_g import *
from rank_g import tau,score_trial
import itertools
def summary(lock,trials):
    panels=lock['rank']
    result={}
    d=read(G/'design.json')
    for label in ('active','random'):
        aa=[a for a in arms if a.startswith(label)]
        orders=[[n for _,n in panels[a]['order']] for a in aa]
        rows=[]
        for k,a in enumerate(aa):
            trial=trials['ghi'[k]]
            r=trial['selections'][a]
            n=r['name']
            worst={}
            for group,sub in trial['strata'][n].items():
                worst[group]=max([(z['ratio'],j) for j,z in sub.items()])
            rows.append(dict(**r,arm=a,worst=worst,loo=panels[a]['retained'],
                seconds=lock['cost'][a],proposal=d['trials'][k]['seconds'][int(label=='random')],
                cross_score=float(np.mean([t['scores'][n] for t in trials.values()])),
                cross_regret=float(np.mean([t['selections'][a]['regret'] for t in trials.values()]))))
        result[label]=dict(rows=rows,pair_tau=float(np.mean([tau(i,j) for i,j in itertools.combinations(orders,2)])),
            mean={key:float(np.mean([r[key] for r in rows])) for key in
                  ('score','regret','rank','tau','seconds','proposal','loo','cross_score','cross_regret')})
    result['mean_score']={n:float(np.mean([r['scores'][n] for r in trials.values()])) for n in lock['programs']}
    return result
