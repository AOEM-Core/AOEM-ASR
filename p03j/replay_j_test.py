"""Public regression checks that do not require AOEM, Blender or a graphics device."""
import sys, unittest, statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from replay_j import read_public,replay


class ReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=read_public()
        cls.sel,cls.result=replay(cls.data)

    def test_selection_without_outcomes(self):
        before={k:v for k,v in self.data.items() if k not in ('held','regret')}
        picked,empty=replay(before)
        self.assertIsNone(empty)
        self.assertEqual(self.sel,picked)
        self.assertEqual(len(picked['cv']),45)

    def test_groups(self):
        rows=self.data['training']
        self.assertEqual((len(rows),len({r['track'] for r in rows}),len({r['phase'] for r in rows})),(34,14,12))
        self.assertEqual(len(self.sel['conditional']),6)
        for p in self.sel['conditional']:
            self.assertAlmostEqual(sum(p['mass'].values()),1.)
            self.assertLessEqual(max(p['mass'].values()),.18+1e-12)
            self.assertEqual(len(p['order']),12)
            self.assertNotIn('p03',p['order'])

    def test_raw_scores_and_alerts(self):
        gaps=[]
        counts=dict(tp=0,tn=0,fp=0,fn=0)
        for row,pick,alarms in zip(self.data['held'],self.data['picks'],self.data['alarms'],strict=True):
            def score(values):
                return sum(a*w/b for a,w,b in zip(values,[22,26,21,7,8,6,10],row['p03'],strict=True))/100
            s={k:score(v) for k,v in row.items()}
            self.assertEqual(len(s),13)
            gaps.append(s[pick]-min(s.values()))
            for n,y in s.items():
                if n!='p03':
                    counts[('t' if (n in alarms)==(y>1.03) else 'f')+('p' if n in alarms else 'n')]+=1
        for k,v in counts.items():
            self.assertEqual(self.result['alerts']['conditional'][k],v)
        main=self.result['strategies']['conditional']
        self.assertAlmostEqual(main['avg'],statistics.mean(gaps))
        self.assertAlmostEqual(main['worst'],max(gaps))
        self.assertAlmostEqual(main['fast'],statistics.mean(gaps[i] for i in (1,2,3,5)))


if __name__=='__main__':
    unittest.main()
