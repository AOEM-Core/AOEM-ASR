"""Cross-check the published aggregate experiment without image data or GPU access."""
import json
from pathlib import Path
import sys
import unittest
import numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from replay_i import replay
from replication import summary
from repeat_i import jobs, LETTERS
from risk_i import mass, BLOCK, FAST


class PublicRecords(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((HERE.parent/'reports/P03I-groups.json').read_text('utf8'))

    def test_blind_removal(self):
        before,result=replay(self.data)
        for k in ('held','regrets','rapid'):
            self.data.pop(k,None)
        after,unused=replay(self.data)
        self.assertEqual(before,after)
        self.assertIsNone(unused)
        self.assertNotIn('p03',before['rankings']['none'])
        self.assertEqual(len(result['forecast']),12)

    def test_mass(self):
        w=mass(BLOCK>=0,.5)
        self.assertAlmostEqual(w[FAST].sum(),.6875)
        self.assertAlmostEqual(w[-1],11/24)
        self.assertAlmostEqual(w.sum(),1)

    def test_independent_arithmetic(self):
        pol,result=replay(self.data)
        batch=self.data['held']
        for k,track in result['tracks'].items():
            def score(n):
                pairs=zip([22,26,21,7,8,6,10],batch[n][k],batch['p03'][k],strict=True)
                return sum(w*a/b for w,a,b in pairs)/100
            best=min(batch,key=score)
            self.assertEqual(best,track['oracle'])
            for n in batch:
                self.assertAlmostEqual(score(n),track['E'][n])
            for kind in ('automatic','deploy'):
                v=result['policies'][kind]['regret']['abcd'.index(k)]
                self.assertAlmostEqual(score(pol[kind])-score(best),v)
        self.assertEqual(result['all_alerts'],dict(tp=7,fp=1,tn=4,fn=0))

    def test_rapid_schedule_and_accounting(self):
        arc=jobs([3,6,9,12])
        self.assertEqual(len({row[0] for row in arc}),96)
        for s in LETTERS:
            seq=np.array([[r[8],r[5],r[4]] for r in arc if r[7]==s])
            self.assertEqual(len(seq),24)
            step=abs(np.diff(seq,axis=0)).max(0)
            self.assertTrue(np.all(step<=[.93,96,7.4]))
            self.assertTrue(np.all(step[:2]>[.65,58]))
        # Reindex the primary records to cross-check the replication scorer.
        extra={n:dict(zip(LETTERS,[t[s] for s in 'abcd'])) for n,t in self.data['held'].items()}
        res=summary(self.data,extra)
        _,r=replay(self.data)
        for k,v in r['policies'].items():
            score=res['scores'][v['program']]
            self.assertAlmostEqual(score['avg'],v['mean_regret'])
            self.assertAlmostEqual(score['worst'],v['worst'])
        bad={n:dict(v) for n,v in extra.items()}
        del bad['p03']['g']
        with self.assertRaises(AssertionError):
            summary(self.data,bad)


if __name__=='__main__':
    unittest.main()
