"""Data-free checks for the conditional evaluator."""
import sys
from pathlib import Path
import unittest
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from selector_j import CAP,GRID,fit,kernel,predict,select
from metrics_j import compare
from arcs_j import DEV,plan


def fixture():
    rng=np.random.default_rng(37)
    out=[]
    for j in range(12):
        for i in range(3 if j==0 else 1):
            z=j%2
            values={n:[v]*7 for n,v in zip(['p03','exp','field1']+list('abcdefghij'),
                                           [1.,.86+.18*z,1.04-.18*z]+[1.1]*10)}
            x=(rng.normal(0,.01,28)+z).tolist()
            out.append(dict(x=x,track=str(j),phase=str(j),values=values))
    return out


class Tests(unittest.TestCase):
    def test_cap(self):
        dev=fixture()
        x=np.array([r['x'] for r in dev])
        g=np.array([r['phase'] for r in dev])
        for kind,b,_ in GRID:
            w=kernel(x,g,x,kind,b)
            np.testing.assert_allclose(w.sum(1),1)
            self.assertGreaterEqual(w.min(),0)
            self.assertLessEqual(max(w[:,g==k].sum(1).max() for k in set(g)),CAP+1e-12)

    def test_select(self):
        dev=fixture()
        u=select(dev,[[0.]*28,[1.]*28])
        self.assertEqual([p['pick'] for p in u['conditional']],['exp','field1'])
        self.assertEqual(len(u['cv']),45)
        self.assertEqual(len(u['deleted']),24)
        self.assertEqual(fit(dev),u['cv'])
        with self.assertRaises((TypeError,ValueError)):
            predict(dev,dev,u['theta'])
        with self.assertRaises(ValueError):
            predict(dev,[[np.nan]*28],u['theta'])

    def test_accounting(self):
        d=fixture()
        v=[d[0],d[3]]*3
        a=select(d,[r['x'] for r in v])
        s=compare(a,a['conditional'][0],[r['values'] for r in v])
        self.assertAlmostEqual(s['strategies']['conditional']['avg'],0)
        self.assertAlmostEqual(s['strategies']['manual']['avg'],.14)
        self.assertAlmostEqual(s['strategies']['exp']['worst'],.18)
        self.assertEqual(s['alerts']['conditional']['tp'],66)
        self.assertEqual(s['alerts']['I']['fn'],3)

    def test_sampling(self):
        d=plan(DEV,False)
        a=plan(range(6),True)
        self.assertEqual((len(d),len(a)),(64,96))
        self.assertEqual(len(set(r[1] for r in a[::16])),6)
        self.assertEqual(len({tuple(r[1:6]) for r in a+d}),160)


if __name__=='__main__':
    unittest.main()
