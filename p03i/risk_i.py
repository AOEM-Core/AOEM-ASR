"""Selection from development errors only. No runtime, holdout or file dependencies."""
import itertools
import numpy as np
from graph_i import choose, METHODS

WEIGHTS = np.array([.22,.26,.21,.07,.08,.06,.10])
ENV = ('gain','light','mid','fast')
LABELS = [e+str(k) for k in range(2) for e in ENV]+['j','k']
BLOCK = np.array([0]*4+[1]*4+[2,3])
FAST = np.array([False,False,False,True]*2+[False,True])
THRESHOLD = 1.03
GRID = list(itertools.product((0.,.25,.50), (0.,.5,1.), (0.,.5)))


def tensor(records):
    """[program,environment,term]; two phase panels, two independent development tracks."""
    def v(r, gpu):
        return np.array([*r['mae'], *r['motion'][:4], gpu], float)

    def one(r):
        p = r['pairs']
        rows = []
        for k in range(2):
            for e in ENV:
                rows.append(np.mean([v(z, r['gpu']) for name, items in p.items()
                                    if name.startswith(e) for z in items[k::2]], 0))
        return np.vstack(rows+[v(r['tracks'][j],r['gpu']) for j in 'jk'])
    a = np.stack([one(r) for r in records.values()])
    if not np.isfinite(a).all() or (a < 0).any():
        raise ValueError('loss must be finite and nonnegative')
    b = a[list(records).index('p03')]
    if (b <= 1e-10).any():
        raise ValueError('undefined normalization')
    return (a/b-1)*WEIGHTS


def mass(keep, boost):
    w = np.zeros(len(BLOCK))
    for k in set(BLOCK[keep]):
        w[BLOCK==k] = 1/np.sum(BLOCK==k)
    w /= w.sum()
    fast = w*FAST
    if fast.sum():
        w = (1-boost)*w+boost*fast/fast.sum()
    return w


def measures(x, keep, theta):
    """Weighted worst quarter, computed including fractional mass at its boundary."""
    tail, downside, boost = theta
    w = mass(keep, boost)
    e = 1+x.sum(2)
    order = np.argsort(-e, axis=1, kind='stable')
    mw = w[order]
    q = np.minimum(mw, np.maximum(0., .25-(mw.cumsum(axis=1)-mw)))
    worst = (q*np.take_along_axis(e, order, axis=1)).sum(axis=1)/.25
    mean = e@w
    excess = np.maximum(x,0.).sum(axis=2)@w
    return mean+tail*(worst-mean)+downside*excess, mean, worst, excess


def fit(x, names):
    """Tune only the evaluator. P03 is never an eligible program in these folds."""
    ranking = []
    for theta in GRID:
        losses, picks, inversions = [], [], []
        for k in range(4):
            keep = BLOCK!=k
            r = measures(x, keep, theta)[0]
            target = 1+x[:,~keep].sum(2).mean(axis=1)
            idx = min(range(len(r)), key=lambda j:(r[j],names[j]))
            picks.append(names[idx])
            losses.append(float(target[idx]-target.min()))
            a,b = np.triu_indices(len(names),1)
            inversions.append(float(np.mean((r[a]-r[b])*(target[a]-target[b]) < 0)))
        objective = .5*(np.mean(losses)+max(losses))+.005*np.mean(inversions)
        ranking.append(dict(theta=list(theta), picks=picks, regret=losses, reversals=inversions,
                            objective=float(objective)))
    return sorted(ranking,key=lambda d:(d['objective'],sum(d['theta']),d['theta']))


def policy(records, costs):
    names = [n for n in records if n != 'p03']
    x = tensor(records)[[list(records).index(n) for n in names]]
    cv = fit(x,names)
    theta = cv[0]['theta']
    keep = np.ones(len(BLOCK),bool)
    r, mean, worst, downside = measures(x, keep, theta)
    plain = measures(x, keep, (0.,0.,0.))[0]
    old = plain+.20*(1+x.sum(2).max(1)-plain)
    leave = np.stack([measures(x, BLOCK!=k, (0.,0.,0.))[0] for k in range(4)])
    old += .35*np.maximum(0,leave.max(0)-plain)
    risks = {n:float(y) for n,y in zip(names,r)}
    rankings = {m:choose(risks,costs,m) for m in METHODS}
    rankings['mean'] = choose(dict(zip(names,plain)),costs,'none')
    rankings['previous_style'] = choose(dict(zip(names,old)),costs,'json')
    first = rankings['none'][0]
    # Forecast failure on a rapid sequence using the two rapid phase groups and track k.
    # These are predeclared proxy alerts, not calibrated probabilities.
    z = 1+x.sum(2)
    scores = {}
    for i,n in enumerate(names):
        fast = z[i,FAST]
        forecast = .5*float(fast.mean()+fast.max())
        idx = int(np.argmax(x[i,FAST].mean(0)))
        scores[n] = dict(risk=risks[n], mean=float(mean[i]), cvar=float(worst[i]),
                         downside=float(downside[i]), pooled=float(plain[i]), old=float(old[i]),
                         env=dict(zip(LABELS,z[i].tolist())), fast=forecast, alert=forecast>THRESHOLD,
                         main_loss=idx, leave=leave[:,i].tolist())
    s = scores[first]
    accept = (not s['alert'] and s['pooled'] < 1.0 and sum(v<1 for v in s['leave']) >= 3)
    return dict(cv=cv, scores=scores, rankings=rankings, costs=costs,
                automatic=first, deploy=first if accept else 'p03')
