"""CPU tests for the frozen policy without access to the object, GPU or labels."""
import json
from pathlib import Path
import sys
import unittest

import numpy as np

base = Path(__file__).resolve().parent
sys.path[:0] = [str(base), str(base.parent/'p03g'), str(base.parent/'p03f')]
from design_h import experiment, FACTORS
from rank_h import robust, MIX, summary
from arcs_h import make


class Policy(unittest.TestCase):
    def test_matched(self):
        d = experiment()
        poses = {p[0]: np.array([p[8], p[5], p[4], p[3]]) for p in d['jobs']}
        self.assertEqual(len(poses), 96)
        for key, pairs in d['pairs'].items():
            self.assertEqual(len(pairs), 6)
            for a, b in pairs:
                np.testing.assert_allclose(abs(poses[a]-poses[b]), d['steps'][key])
        for i, factor in enumerate(FACTORS):
            diff = np.subtract(d['steps']['fast'], d['steps']['without_'+factor])
            np.testing.assert_allclose(diff, d['steps'][factor+'_fast'])

    def test_paths(self):
        self.assertEqual(len(set(tuple(r[1:6]) for i,s in enumerate('abc')
                                 for r in make(81+i, s))), 72)
        self.assertEqual(make(15, 'a'), make(15, 'a'))

    def test_gate(self):
        lengths = dict(p03=None, exp=100, other=100)
        x = np.ones((len(MIX), 6, 7))
        self.assertAlmostEqual(sum(MIX.values()), 1)
        def run(f, g):
            return robust(dict(p03=x, exp=f*x, other=g*x), lengths)['deploy']
        self.assertEqual(run(.999, 1.1), 'p03')
        self.assertEqual(run(.95, .947), 'exp')
        self.assertEqual(run(.95, .92), 'other')
        bad = .8*x
        bad[-1] = 1.10
        self.assertEqual(run(1, bad), 'p03')

    def test_regret_includes_manual_and_keeps_fixed_oracle(self):
        lock = dict(programs=['p03','exp'], winners=dict(deploy='p03'), rank={})
        r = summary(lock, {s:dict(scores=dict(p03=1, exp=v)) for s,v in zip('ab',[.8,1.4])})
        self.assertAlmostEqual(r['selectors']['deploy']['mean_regret'], .1)
        self.assertAlmostEqual(r['selectors']['deploy']['fixed_regret'], 0)
        json.dumps(r, allow_nan=False)


if __name__ == '__main__':
    unittest.main()
