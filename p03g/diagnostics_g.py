"""Descriptive post-lock checks only. Compare conditions at the existing seven weights."""
from common_g import *

def development():
    lock=read(G/'lock.json')
    records={n:read(G/(n+'.json')) for n in lock['programs']}
    def v(n,a):
        r=records[n]
        return np.mean([vec(dict(p,gpu=r['gpu'])) for p in r[a]],0)
    changes={n:np.mean([(v(n,a)/v('p03',a)-1)*W for a in arms],0) for n in records}
    winners={}
    for a in arms:
        table=lock['rank'][a]['scores']
        winners[a]=[min(table,key=lambda n:table[n]['average']),
                    min(table,key=lambda n:table[n]['pre']-table[n]['penalty']),
                    min(table,key=lambda n:table[n]['pre'])]
    return changes,winners

def report():
    data=read(p3/'Show03G/scores.json')
    jobs=read(p3/'Blind03G/plan.json')['tasks']
    changes,winners=development()
    print('without adjustment / with risk / with risk and complexity',winners)
    r={n:read(G/('blind_'+n+'.json')) for n in data['summary']['mean_score']}
    def paired(z):
        return np.concatenate([np.abs(np.diff(z[k:k+24])) for k in (0,24,48)])
    delta=paired(np.array([a[-1] for a in jobs]))
    for d in [3,4,5,8]:
        v=paired(np.array([a[d] for a in jobs]))
        print('transition',d,'min/avg/max',v.min(),v.mean(),v.max())
    for n in ['exp','alphaFit','field1','rational']:
        effects=np.mean([(vec(r[n][s])/vec(r['p03'][s])-1)*W for s in 'ghi'],0)
        print(n,'weighted delta in pp dev vs test',np.round(changes[n]*100,4),np.round(effects*100,4))
    # Split at the observed median only for a descriptive comparison. No re-selection.
    threshold=np.median(delta)
    print('abs gain split',threshold)
    for n in ['p03','exp','alphaFit','field1','rational']:
        seq=np.vstack([r[n][s]['seq'] for s in 'ghi'])
        print(n,'coverage (lower/higher change)',*[np.mean(seq[t,3]) for t in [delta<=threshold,delta>threshold]])
if __name__=='__main__':report()
