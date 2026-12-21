"""Public structural and policy checks with synthetic parameters, no private assets."""
import json
import math
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import graph_i as module


def recipe():
    return dict(ops=[[[0,1,2,2,True,1], 3.25, 'exp'], [[1,0,2,-1,False,-1], 2.5, 'exp']],
                weights=[[0,0,0], [1,1,1], [2,2,2]])


class Graph(unittest.TestCase):
    def test_literals_and_serialization(self):
        with TemporaryDirectory() as out:
            root = Path(out)
            for name, number in [('short',2), ('long',2.00001)]:
                (root/name).mkdir()
                data = recipe()
                data['ops'][0][0][3] = number
                (root/name/'params.json').write_text(json.dumps(data), encoding='utf8')
            c = module.costs(root, ['short','long','p03'])
            self.assertEqual(c['short']['graph'], c['long']['graph'])
            self.assertEqual(c['short']['graph'], 108)
            self.assertLess(c['short']['json'], c['long']['json'])
            self.assertEqual(c['p03'], {'json':0, 'graph':0})

    def test_reorder_and_sign(self):
        data = recipe()
        data['modulation'] = [[['stretch','yaw'],.04],[[],.02],[['height','yaw'],.07]]
        original = module.graph(data)
        data['ops'][1][0] = [1,2,0,-1,False,1]
        data['ops'].reverse()
        data['weights'][1:] = reversed(data['weights'][1:])
        data['modulation'][0][0].reverse()
        data['modulation'].reverse()
        self.assertEqual(module.graph(data), original)

    def test_shared_directions(self):
        data = recipe()
        self.assertEqual(sum(t[0]=='length' for t in module.graph(data)), 6)
        data['ops'] = [[[2,1,0,-2,True,-1],4,'rational'], [[2,0,1,-1,False,-1],7,'rational']]
        nodes = module.graph(data)
        self.assertEqual(sum(t[0]=='length' for t in nodes), 2)
        self.assertEqual(sum(t[0]=='reciprocal' for t in nodes), 12)
        self.assertEqual(len(nodes), 101)

    def test_integer_power_and_continuous(self):
        data = recipe()
        data['ops'][0][1:] = (7, 'multiply')
        data['ops'][1][1:] = (2, 'multiply')
        self.assertEqual(len(module.graph(data)), 102)
        for op in data['ops']:
            op[2] = 'continuous'
        self.assertEqual(len(module.graph(data)), 84)

    def test_invalid(self):
        data = recipe()
        for scale, f in [(3.1,'multiply'), (7,'not_supported'), (math.inf,'exp')]:
            data['ops'][0][1:] = scale, f
            with self.assertRaises(ValueError):
                module.graph(data)


class Ablation(unittest.TestCase):
    def test_historical_flip(self):
        risk = dict(exp=1.0169872760995746, rational=1.0170014774485783)
        c = dict(exp=dict(json=304,graph=108), rational=dict(json=285,graph=101))
        self.assertEqual([module.choose(risk, c, m)[0] for m in module.METHODS],
                         ['rational', 'exp', 'rational', 'rational'])

    def test_ties_never_chain(self):
        risk = dict(exp=1.,near=1.0008,far=1.0016)
        c = dict(exp=dict(graph=10), near=dict(graph=9), far=dict(graph=1))
        self.assertEqual(module.choose(risk, c, 'tie'), ['near','exp','far'])
        risk['near'] = 1.001
        self.assertEqual(module.choose(risk, c, 'tie'), ['near','exp','far'])
        risk['near'] = 1.0011
        self.assertEqual(module.choose(risk, c, 'tie'), ['exp','near','far'])

    def test_keep_manual_outside(self):
        for risk in [{}, dict(p03=1.,exp=1.), dict(exp=float('nan'))]:
            with self.assertRaises(ValueError):
                module.choose(risk, {}, 'none')


if __name__ == '__main__':
    unittest.main()
