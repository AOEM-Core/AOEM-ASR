"""Pure NumPy tests, including controls that do not need any K validation answers."""
import sys
from pathlib import Path
import unittest
from copy import deepcopy
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
from replay_k import replay,read,matching
from rank_k import forecast,truth,stack,support,WEIGHTS
from prepared_k import infer,prepare
from metrics_k import compare
from arcs_k import plan


class Selection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=read('P03K-groups')
        cls.training=cls.d['training']
        cls.policy,cls.pred,cls.refs=replay(cls.d)
        cls.probe=[dict(probe=r['probe']) for r in cls.d['probes']]

    def test_new_phases(self):
        rows=plan(list(range(8)))
        self.assertEqual(len(rows),128)
        self.assertEqual(len({tuple(r[1:6]) for r in rows}),128)
        self.assertEqual(len({r[0] for r in rows}),128)
        with self.assertRaises(ValueError):
            plan([0]*8)

    def test_no_targets(self):
        with self.assertRaises(ValueError):
            forecast(self.training,[dict(self.probe[0],signal=[1]*15)],self.policy)
        z=deepcopy(self.probe)
        z[0]['probe'][1][7]=float('nan')
        with self.assertRaises(ValueError):
            stack(z,False)

    def test_intervals(self):
        tracks=self.training['tracks']
        fv,mv=stack(tracks,True)
        self.assertEqual((len(fv[0]),len(mv[0])),(400,380))
        windows=list(support(tracks))
        self.assertEqual(len(windows),40)
        for f,m,r,i in windows:
            self.assertEqual(set(fv[1][f]),{r['phase']})
            self.assertEqual(set(mv[1][m]),{r['phase']})
            np.testing.assert_allclose(mv[3][m,-1],r['signal'][i:i+15])
        scores,parts,_,_=truth(tracks,self.training['cost'])
        np.testing.assert_allclose(scores[:,3]-scores[:,1],parts.sum(1),atol=1e-12)

    def test_linear_control(self):
        for r in self.refs:
            self.assertAlmostEqual(r['j_gap'],r['linear'],13)
        gaps=[abs(r['gap']-r['scores'][3]+r['scores'][1]) for r in self.pred]
        self.assertGreater(max(gaps),1e-5)

    def test_rejection(self):
        for p in self.pred:
            reject=(p['votes']<.8 or abs(p['gap'])<self.policy['reject'])
            self.assertEqual(p['reject'],reject)
            self.assertEqual(p['pick'],'exp' if reject else p['raw'])
            self.assertEqual(p['raw'],'field1' if p['gap']<0 else 'exp')
            self.assertTrue(set(p['uncalibrated'])<=set(p['alerts']))

    def test_independent_preparation(self):
        data=prepare(self.training,self.policy)
        ref=[{k:v for k,v in p.items() if k!='pose'} for p in self.pred]
        matching(infer(data,self.probe),ref)
        matching(infer(data,[self.probe[6]]),[ref[6]])

    def test_synthetic_outcome(self):
        names=self.training['names']
        fake=[]
        for i in range(8):
            vals={n:[1.]*7 for n in names}
            vals['exp']=[.95]*7
            vals['field1']=[.90 if i in (0,4) else 1.06]*7
            fake.append(dict(values=vals,signal=[.001]*15))
        out=compare(self.pred,self.refs,fake,self.d['probes'])
        self.assertAlmostEqual(out['strategies']['I']['avg'],.0125)
        self.assertAlmostEqual(out['strategies']['I']['fast'],0.)
        self.assertAlmostEqual(out['strategies']['field1']['fast'],.11)
        self.assertEqual(out['strategies']['field1']['good'],2)
        self.assertEqual(out['strategies']['field1']['bad'],6)
        for a in out['alarms'].values():
            self.assertEqual(a['tp']+a['fn'],6)
            self.assertEqual(sum(a.values()),96)

    def test_sealed_values(self):
        self.assertEqual(len(self.policy['grid']),27)
        self.assertNotIn('held',self.d)
        self.assertEqual(len(self.policy['alarm']),12)
        self.assertAlmostEqual(float(WEIGHTS.sum()),1.)
        with self.assertRaises(AssertionError):
            matching(self.d['picks'],['p03']*8)


if __name__=='__main__':
    unittest.main()
