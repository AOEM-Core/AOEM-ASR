"""CPU tests for the experimental split, selector and independent accounting."""
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.extend(str(Path(__file__).resolve().parents[1]/p) for p in ('p03g','p03f'))
from design_i import design
from arcs_i import schedule
from risk_i import BLOCK, FAST, GRID, mass, measures, policy
from metrics_i import summarize


class Protocol(unittest.TestCase):
    def test_signs(self):
        d = design()
        jobs = {r[0]:r for r in d['jobs']}
        self.assertEqual(len(jobs), 204)
        for m in range(6):
            for k in range(2):
                tag = f'i{m}{k}'
                a = jobs[tag+'base']
                self.assertEqual(a[1],12+m)
                for sign,direction in [('p',1),('n',-1)]:
                    b = jobs[tag+'gain'+sign]
                    self.assertEqual(a[1:7],b[1:7])
                    self.assertAlmostEqual(b[8]-a[8],.93*direction)
                    c = jobs[tag+'light'+sign]
                    self.assertEqual(c[1:5]+c[6:7]+c[8:],a[1:5]+a[6:7]+a[8:])
                    self.assertEqual(c[5]-a[5],96*direction)
                    for suffix,l in [('p',1),('n',-1)]:
                        f = jobs[tag+'fast'+sign+suffix]
                        g = jobs[tag+'mid'+sign+suffix]
                        self.assertEqual(f[1:5]+f[6:7],g[1:5]+g[6:7])
                        self.assertEqual([f[5]-a[5],g[5]-a[5]],[96*l,40*l])
                        self.assertEqual(f[8],b[8])
                        self.assertAlmostEqual(f[3]-a[3],.25)
        self.assertEqual(len(d['pairs']),12)
        for rows in d['pairs'].values():
            self.assertEqual(len(rows),12)

    def test_new_tracks(self):
        jobs = schedule([12832,2300])
        self.assertEqual(len({tuple(j[1:6]) for j in jobs}),96)
        for k in (0,48):
            for a,b in zip(jobs[k:k+24],jobs[k+24:k+48]):
                self.assertEqual(a[1:5]+a[6:7],b[1:5]+b[6:7])
                self.assertNotEqual(a[5],b[5])
        with self.assertRaises(ValueError):
            schedule([2,2])

    def test_no_leakage(self):
        x = np.random.default_rng(22).random((6,len(BLOCK),7))
        for k in range(4):
            mask = BLOCK!=k
            altered = x.copy()
            altered[:,~mask] += 99
            for theta in GRID:
                weights = mass(mask,theta[-1])
                self.assertAlmostEqual(sum(weights),1)
                self.assertFalse(weights[~mask].any())
                np.testing.assert_allclose(measures(x,mask,theta),measures(altered,mask,theta))

    def test_tail(self):
        x = np.zeros((1,len(BLOCK),7))
        x[:,0,0] = .8
        x[:,1,0] = .4
        # Each of two bad phase groups occupies 1/16, the other 1/8 of tail mass is clean.
        score, avg, tail, _ = measures(x, BLOCK>=0, (.5,0.,0.))
        self.assertAlmostEqual(tail[0],1.3)
        self.assertAlmostEqual(avg[0],1.075)
        self.assertAlmostEqual(score[0],1.1875)

    def test_gating(self):
        def record(r):
            row = dict(mae=[r]*2,motion=[r]*4)
            return dict(pairs={k:[row]*12 for k in design()['pairs']},tracks={'j':row,'k':row},gpu=1.)
        rec = dict(exp=record(1.15),rational=record(1.2),p03=record(1.))
        costs = {n:dict(json=100,graph=50) for n in rec}
        p = policy(rec,costs)
        self.assertEqual((p['automatic'], p['deploy']),('exp','p03'))
        self.assertTrue(p['scores']['exp']['alert'])
        rec['rational'] = record(.9)
        p = policy(rec,costs)
        self.assertEqual((p['automatic'],p['deploy']),('rational','rational'))

    def test_regret_denominators(self):
        programs = ['exp','rational','field1','field4','field8','multiply','continuous']
        pol = dict(automatic='rational', deploy='p03', rankings=dict(none=programs[::-1]),
                   scores={n:dict(fast=1.2,alert=True) for n in programs})
        raw = {n:{s:dict(mae=[v,v],motion=[v]*4,gpu=v) for s in 'abcd'}
               for n,v in zip(programs+['p03'],[1.05,1.2,1.3,1.4,1.5,1.6,1.7,1])}
        r = summarize(dict(policy=pol),raw)['policies']
        self.assertAlmostEqual(r['automatic']['mean12'],.15)
        self.assertAlmostEqual(r['automatic']['mean_regret'],.2)
        self.assertAlmostEqual(r['deploy']['mean_regret'],0.)


if __name__ == '__main__':
    unittest.main()
