"""CPU-only order, validation and P03G JSON compatibility checks."""
from itertools import permutations
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "p03g"))
import general as g


# Version G could save either orientation of an id product. It also put id
# before generated tags and sin before cos, even when alphabetically later.
LEGACY = dict(family="periodic", variable="u", alpha=1.5, terms=[
    [0.2, []],
    [-3., [["id", "v"], ["id", "u"]]],
    [0.5, [["id", "sin:u"], ["cos", "u"]]],
    [1., [["sin", "u"], ["cos", "u"]]],
    [1., [["id", "变量"]]],
])
DATA = {"u": [1., 0., -2.], "v": [4., -2., 6.],
        "sin:u": [-5., 2., 4.], "变量": [3., 1., 0.]}


def task():
    rng = np.random.default_rng(1024)
    def part():
        u, v = rng.normal(size=(2, 60))
        return dict(x=dict(u=u, v=v), y=1.7 - 1.1*u*v + .3*v - .5*u*u,
                    group=np.repeat(np.arange(3), 20))
    return {"train": part(), "validation": part()}


class Order(unittest.TestCase):
    def test_old_indices_new_product_keys(self):
        values = {"z": 3, "a": 7, "h": 2}
        basis = g.core.basis(values)
        self.assertEqual(list(basis.values()), [1, 3, 9, 7, 21, 49, 2, 6, 14, 4])
        self.assertIn(("a", "z"), basis)
        for order in permutations(values):
            self.assertEqual(g.core.basis({k: values[k] for k in order}), basis)

    def test_order_and_identity(self):
        original = json.dumps(LEGACY)
        u, v, raw, other = map(np.array, DATA.values())
        expected = .2 - 3*u*v + .5*raw*np.cos(1.5*u) + np.sin(1.5*u)*np.cos(1.5*u) + other
        for order in permutations(DATA):
            x = {k: DATA[k] for k in order}
            np.testing.assert_allclose(g.predict(LEGACY, x), expected, rtol=1e-14)
        self.assertEqual(json.dumps(LEGACY), original)
        tags = [["sin", "u"], ["id", "sin:u"]]
        self.assertEqual(g.term_key(tags), g.term_key(tags[::-1]))
        self.assertNotEqual(g.term_key(tags[:1]), g.term_key(tags[1:]))

    def test_independent_cli_legacy_reload(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "program.json").write_text(json.dumps([LEGACY]), encoding="utf-8")
            x = dict(reversed(DATA.items()))
            (directory / "input.json").write_text(json.dumps({"x": x}), encoding="utf-8")
            subprocess.run([sys.executable, "-I", "-B", g.__file__, "input.json",
                            "output.json", "--program", "program.json"], cwd=directory, check=True)
            recovered = json.loads((directory / "output.json").read_text(encoding="utf-8"))
            np.testing.assert_array_equal(recovered, g.predict(LEGACY, DATA))

    def test_rank_stability(self):
        t = task()
        original = g.search(t)
        for split in ("validation", "train"):
            t[split]["x"] = dict(reversed(t[split]["x"].items()))
            self.assertEqual(g.search(t), original)
        self.assertIn((("id", "u"), ("id", "v")), [term for _, term in original[0]["terms"]])
        self.assertEqual(len(g.search(t, max_programs=1)), 1)
        for bad in (False, 0, -1, 1.5):
            with self.assertRaises(ValueError):
                g.search(t, max_programs=bad)

    def test_missing_variables(self):
        for name in DATA:
            with self.assertRaisesRegex(ValueError, "missing"):
                g.predict(LEGACY, {k: DATA[k] for k in DATA if k != name})
        t = task()
        del t["validation"]["x"]["u"]
        with self.assertRaisesRegex(ValueError, "same variables"):
            g.search(t)

    def test_invalid_data(self):
        for bad in (None, {}, [], {"": [1]}, {42: [1]}, {"u": 2}, {"u": []},
                    {"u": [[2]]}, {"u": [1], "v": [1, 2]}, {"u": [np.nan]},
                    {"u": [np.inf]}, {"u": [1j]}, {"u": ["3"]}, {"u": [False]}):
            with self.assertRaises(ValueError):
                g.inputs(bad)
        for field, bad in (("y", [1]), ("y", np.full(60, np.nan)),
                           ("group", np.full(60, np.nan)), ("group", np.ones(60))):
            t = task()
            t["validation"][field] = bad
            with self.assertRaises(ValueError):
                g.search(t)

    def test_invalid_program(self):
        for bad in ({"alpha": np.inf}, {"family": "arbitrary"}, {"terms": []},
                    {"terms": [[np.nan, []]]}, {"terms": [[1., [["unknown", "u"]]]]},
                    {"terms": [[1., [["id", "u"]]*3]]}, {"terms": [[1., ["id", "u"]]]}):
            with self.assertRaises(ValueError):
                g.predict({**LEGACY, **bad}, DATA)
        with self.assertRaisesRegex(ValueError, "non-finite"):
            g.predict(LEGACY, {**DATA, "u": [1e300, 0., 0.]})


if __name__ == "__main__":
    unittest.main()
