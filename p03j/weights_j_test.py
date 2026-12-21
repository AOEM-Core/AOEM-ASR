"""CPU-only regression tests for the P03I concentration audit."""
from copy import deepcopy
from itertools import combinations
import json
from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import weights_j as w
from risk_i import fit


def scalar_check(names, x, retained, theta):
    """Rebuild leave-block objective with list arithmetic, no historical risk functions."""
    tail, downside, boost = theta
    blocks = sorted(set(w.BLOCK[retained]))
    losses, picks, reversals = [], [], []
    for held in blocks:
        train = [i for i,b in enumerate(w.BLOCK) if b in blocks and b != held]
        test = [i for i,b in enumerate(w.BLOCK) if b == held]
        m = {i: (1 if i < 8 else 4) for i in train}
        quick = sum(v for i,v in m.items() if i in (3,7,9))
        weights = {i:(1-boost)*v/sum(m.values())+(boost*v/quick if i in (3,7,9) else 0)
                   for i,v in m.items()}
        risks, target = [], []
        for prog in x.tolist():
            e = [1+sum(row) for row in prog]
            target.append(sum(e[i] for i in test)/len(test))
            mean = sum(e[i]*weights[i] for i in train)
            bad = sum(weights[i]*sum(max(0,t) for t in prog[i]) for i in train)
            remaining, top = .25, 0.
            for i in sorted(train, key=e.__getitem__, reverse=True):
                portion = min(weights[i],remaining)
                top += portion*e[i]
                remaining -= portion
            risks.append(mean+tail*(4*top-mean)+downside*bad)
        winner = min(range(len(names)), key=lambda i:(risks[i],names[i]))
        losses.append(target[winner]-min(target))
        picks.append(names[winner])
        flips = [(risks[a]-risks[b])*(target[a]-target[b])<0
                 for a,b in combinations(range(len(names)),2)]
        reversals.append(sum(flips)/len(flips))
    return picks, .5*(sum(losses)/len(losses)+max(losses))+.005*sum(reversals)/len(reversals)


class Stability(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev = json.loads((w.ROOT/'reports/P03I-groups.json').read_text('utf8'))['dev']

    def test_replay_grid(self):
        names, x, keep = w.observations(self.dev)
        self.assertEqual(len(names),12)
        self.assertNotIn('p03',names)
        cv = w.refit(names,x,keep)
        self.assertEqual(len(cv),18)
        self.assertEqual(cv,fit(x,names))
        self.assertEqual(tuple(cv[0]['theta']),w.FIXED)

    def test_four_ablations(self):
        args = w.observations(self.dev)
        grid = [w.compare(*args,t) for t in w.ABLATIONS]
        self.assertEqual([r['ranking'][0] for r in grid],['field1']*3+['exp'])
        np.testing.assert_allclose(grid[-1]['weights'],[1/32]*3+[11/96]+[1/32]*3+[11/96,1/8,11/24])

    def test_all_retrained_folds(self):
        for drop in w.BLOCKS:
            args = w.observations(self.dev,drop)
            cv = w.refit(*args)
            for item in cv:
                picks, score = scalar_check(*args,item['theta'])
                self.assertEqual(item['picks'],picks)
                self.assertAlmostEqual(item['objective'],score,places=12)

    def test_deleted_block_unavailable(self):
        for i,drop in enumerate(w.BLOCKS):
            incomplete = deepcopy(self.dev)
            for rows in incomplete.values():
                for j in np.flatnonzero(w.BLOCK==i):
                    rows[j] = None
            r = w.leave_out(incomplete,drop)
            self.assertEqual(r,w.leave_out(self.dev,drop))
            self.assertEqual(r['fixed']['ranking'][0],'field1' if i==3 else 'exp')
            self.assertEqual(r['retuned']['ranking'][0],'exp' if i==0 else 'field1')
            self.assertNotIn(drop,r['blocks'])
            for rule in ('fixed','retuned'):
                self.assertAlmostEqual(sum(r[rule]['weights']),1.)
                self.assertFalse(np.any(np.asarray(r[rule]['weights'])[w.BLOCK==i]))

    def test_k_accounting(self):
        args = w.observations(self.dev)
        s = w.concentration(*args)
        self.assertAlmostEqual(sum(s['contribution']),w.compare(*args,w.FIXED)['gap'])
        self.assertAlmostEqual(sum(s['k_terms']),s['contribution'][-1])
        self.assertAlmostEqual(s['crossing'],.2993566715019844)
        self.assertAlmostEqual(s['crossing']*s['gap'][-1]+(1-s['crossing'])*s['other'],0.)


if __name__ == '__main__':
    unittest.main()
