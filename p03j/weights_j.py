"""P03I development-only attribution. Never used to learn or score P03J."""
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'p03i'))
from risk_i import BLOCK, GRID, LABELS, WEIGHTS, mass, measures

BLOCKS = ('phase0', 'phase1', 'J', 'K')
FIXED = (0., 1., .5)
ABLATIONS = [(0., d, b) for b in (0., .5) for d in (0., 1.)]


def observations(dev, drop=None):
    """Normalize just the retained rows. Keep the historical ten-slot layout for measures()."""
    names = [n for n in dev if n != 'p03']
    if drop is not None and drop not in BLOCKS:
        raise ValueError('Unknown outer block')
    keep = BLOCK != (BLOCKS.index(drop) if drop is not None else -1)
    a = np.array([[dev[n][j] for j in np.flatnonzero(keep)] for n in ['p03', *names]])
    if not np.isfinite(a).all() or (a < 0).any() or (a[0] <= 1e-10).any():
        raise ValueError('Invalid development losses')
    x = np.zeros((len(names), len(BLOCK), len(WEIGHTS)))
    x[:,keep] = (a[1:] / a[0] - 1) * WEIGHTS
    return names, x, keep


def refit(names, x, keep):
    """Original development objective with validation and fitting both restricted to retained blocks."""
    cv = []
    a,b = np.triu_indices(len(names), 1)
    for theta in GRID:
        losses, picks, inversions = [], [], []
        for k in np.unique(BLOCK[keep]):
            test = BLOCK == k
            scores = measures(x, keep & ~test, theta)[0]
            target = 1 + x[:,test].sum(2).mean(axis=1)
            idx = min(range(len(names)), key=lambda j: (scores[j], names[j]))
            picks.append(names[idx])
            losses.append(float(target[idx] - target.min()))
            inversions.append(float(np.mean((scores[a]-scores[b]) * (target[a]-target[b]) < 0)))
        objective = .5*(np.mean(losses)+max(losses)) + .005*np.mean(inversions)
        cv.append(dict(theta=list(theta), picks=picks, regret=losses, reversals=inversions,
                       objective=float(objective)))
    return sorted(cv, key=lambda r: (r['objective'],sum(r['theta']),r['theta']))


def compare(names, x, keep, theta):
    scores = dict(zip(names, measures(x,keep,theta)[0].tolist()))
    ranking = sorted(scores, key=lambda n: (scores[n],n))
    return dict(theta=list(theta), ranking=ranking, scores=scores,
                gap=scores['field1']-scores['exp'], weights=mass(keep,theta[2]).tolist())


def leave_out(dev, drop):
    names, x, keep = observations(dev, drop)
    cv = refit(names,x,keep)
    return dict(blocks=[BLOCKS[i] for i in np.unique(BLOCK[keep])], cv=cv,
                fixed=compare(names,x,keep,FIXED), retuned=compare(names,x,keep,cv[0]['theta']))


def concentration(names, x, keep):
    """Tail weight is zero. Split the loss difference and vary K alone at fixed other proportions."""
    w = mass(keep,FIXED[2])
    k = LABELS.index('k')
    f, e = names.index('field1'), names.index('exp')
    cost = x + FIXED[1]*np.maximum(x,0.)
    gap = (cost[f]-cost[e]).sum(1)
    other = (gap@w-gap[k]*w[k])/(1-w[k])
    crossing = -other/(gap[k]-other)
    return dict(gap=gap.tolist(), contribution=(gap*w).tolist(), other=float(other),
                crossing=float(crossing), k_terms=((cost[f,k]-cost[e,k])*w[k]).tolist())


def main():
    data = json.loads((ROOT/'reports/P03I-groups.json').read_text('utf8'))
    assert data['columns'] == LABELS and data['format'] == 'asr.p03i.groups/1'
    dev = data['dev']
    args = observations(dev)
    full = leave_out(dev,None)
    assert full['cv'][0]['theta'] == list(FIXED)
    print('Full CV',full['cv'][0])
    print('Weights',dict(zip(LABELS,full['fixed']['weights'])))
    print('K attribution',concentration(*args))
    for theta in ABLATIONS:
        r = compare(*args,theta)
        print(theta,r['ranking'][:3],r['scores']['exp'],r['scores']['field1'],r['gap'])
    for drop in BLOCKS:
        r = leave_out(dev,drop)
        print('Removed',drop,'CV',r['cv'][0])
        for method in ('fixed','retuned'):
            q = r[method]
            print(method,q['theta'],q['ranking'][:3],q['gap'],q['weights'][-1])


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Requires assertions')
    main()
