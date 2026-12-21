"""Pre-registered policy. This module has no file I/O."""
import itertools
import numpy as np
from rank_g import panel, tau, WEIGHTS, LAMBDA

# Put most mass on joint motion. Interventions remove exactly one large step.
MIX = dict(middle=.42, fast=.30, without_gain=.07, without_light=.07,
           without_camera=.07, without_pose=.07)
MARGIN = .005


def reduce_loss(a, b):
    # Aggregate losses before normalization, even on a single-parameter probe.
    return float(a.mean(0)/np.maximum(b.mean(0), 1e-10) @ WEIGHTS)


def robust(values, lengths):
    """Input arrays [environment, mouth, metric]. Hold out a whole mouth at once."""
    scores = {}
    for n, x in values.items():
        b = values['p03']
        e = [reduce_loss(u, v) for u, v in zip(x, b)]
        loo = [float(np.dot(list(MIX.values()), [
            reduce_loss(np.delete(u, i, axis=0), np.delete(v, i, axis=0))
            for u, v in zip(x, b)])) for i in range(6)]
        mean = float(np.dot(list(MIX.values()), e))
        desc = 0 if n == 'p03' else LAMBDA*np.log2(lengths[n]/lengths['exp'])
        risk = mean+.2*(max(e)-mean)+.35*max(0, max(loo)-mean)+desc
        scores[n] = dict(average=mean, worst=max(e), loo=loo, env=dict(zip(MIX, e)),
                         std=float(np.std(e)), penalty=float(desc), pre=float(risk),
                         eligible=bool(risk <= 1-MARGIN and max(e) <= 1.05 and
                                       sum(v < 1 for v in loo) >= 4))
    order = sorted((row['pre'], n) for n, row in scores.items() if n != 'p03')
    eligible = [n for _, n in order if scores[n]['eligible']]
    top = eligible[0] if eligible else 'p03'
    if 'exp' in eligible and scores['exp']['pre'] <= scores[top]['pre']+MARGIN:
        top = 'exp'
    return dict(order=order, scores=scores, eligible=eligible, deploy=top)


def rankings(values, lengths, old):
    groups = {g: panel(rows, lengths) for g, rows in values.items()}
    mixed = {n: np.stack([values[g][n] for g in MIX]) for n in lengths}
    groups['robust'] = robust(mixed, lengths)
    groups['pooled'] = panel({n: a.reshape(-1, 7) for n, a in mixed.items()}, lengths)
    groups['legacyG'] = dict(order=sorted((float(np.mean([v['scores'][n]['pre']
        for arm, v in old['rank'].items() if arm.startswith('active')])), n)
        for n in lengths if n != 'p03'))
    assert groups['legacyG']['order'][0][1] == old['top']
    def order(g):
        return [n for _, n in groups[g]['order']]
    concordance = {g: float(np.mean([tau(order(g), order(j)) for j in MIX if j != g]))
                   for g in groups}
    return groups, concordance


def summary(lock, trials):
    candidates = list(lock['programs'])
    best = {s: min(t['scores'].values()) for s, t in trials.items()}
    avg = {n: float(np.mean([t['scores'][n] for t in trials.values()])) for n in candidates}
    selectors = {}
    for key, n in lock['winners'].items():
        series = {s: t['scores'][n]-best[s] for s, t in trials.items()}
        selectors[key] = dict(name=n, regret=series, mean=avg[n], worst=max(series.values()),
                              mean_regret=float(np.mean(list(series.values()))),
                              fixed_regret=avg[n]-min(avg.values()))
        if key in lock['rank']:
            rows = [t['selections'][key] for t in trials.values()]
            for item in ('rank', 'tau', 'regret'):
                selectors[key]['auto_'+item] = float(np.mean([r[item] for r in rows]))
    return dict(selectors=selectors, average=avg, oracle=best)
