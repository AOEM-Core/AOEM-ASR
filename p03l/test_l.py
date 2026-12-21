"""Public pre-blind tests without scene files."""
from pathlib import Path
import sys,unittest,copy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from replay import report,predict,transfer,plan,parts,speed,np,matching


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d=report('L-before')

    def test_phase(self):
        seeds=self.d['seeds']
        self.assertEqual(plan(seeds),plan(seeds))
        with self.assertRaises(AssertionError):
            plan([seeds[0]]*4)
        for i,p in enumerate(self.d['probes']):
            self.assertAlmostEqual(speed(p['probe']),2+i%2,places=6)

    def test_hard_score(self):
        v=[1]*7
        row={'values':dict(p03=v,exp=v,field1=[1]*5+[2,1])}
        np.testing.assert_allclose(parts(row),[0]*5+[.06,0])

    def test_unrelated_decisions(self):
        d=self.d
        pred=copy.deepcopy(d['pred'])
        for row in pred:
            row.update(alerts=[],uncalibrated=[],votes=0,pick='field1',reject=True)
        target=dict(pred=pred,probes=d['probes'],soft=d['soft'])
        matching(predict(d['dev'],d['cal'],target),d['policy'])

    def test_soft_influence(self):
        d=self.d
        target=dict(pred=d['pred'],probes=d['probes'],soft=copy.deepcopy(d['soft']))
        target['soft'][0][0]+=.08
        a=predict(d['dev'],d['cal'],target)['rows']
        self.assertNotAlmostEqual(a[0]['coverage'],d['policy']['rows'][0]['coverage'])
        matching(a[1:],d['policy']['rows'][1:])

    def test_reject_cost(self):
        d=self.d
        target=dict(pred=copy.deepcopy(d['pred']),probes=d['probes'],soft=d['soft'])
        # Stress calibration in isolation with large positive residuals.
        from unittest.mock import patch
        held=report('K-held')
        for h in held:
            v=h['values']
            v['field1']=[10*a for a in v['p03']]
        with patch('policy.report',side_effect=lambda name: held if name=='K-held' else report(name)):
            a=predict(d['dev'],d['cal'],target)['rows']
        self.assertTrue(any(p['raw']=='field1' for p in a))
        self.assertTrue(all(p['pick']=='exp' for p in a))

    def test_scratch(self):
        data=report('K-transfer')
        data['chin']['64'][0]['tracks'][4]=[0.]*8
        self.assertEqual(transfer(data)['chin'][0],'A')


if __name__=='__main__':
    unittest.main()
