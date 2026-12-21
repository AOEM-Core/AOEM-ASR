"""Data-only conformance and mutation tests. No remote services or graphics device."""
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import check


class Exchange(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = check.load()
        cls.reference = check.local(cls.data)

    def setUp(self):
        self.run_data = deepcopy(self.reference)
        self.rows = self.run_data["cases"]

    def result(self,name):
        return self.rows[name]["reply"]["result"]

    def verify(self):
        return check.verify(self.data,self.run_data)

    def reject(self):
        with self.assertRaises(ValueError):
            self.verify()

    def test_round_trip(self):
        with tempfile.TemporaryDirectory(dir=check.HERE) as tmp:
            out = Path(tmp)/"peer.json"
            check.save(out,self.run_data)
            with self.assertRaises(FileExistsError):
                check.save(out,self.run_data)
            report = check.verify(self.data,check.parse(out.read_bytes()))
            self.assertEqual(report["verified"],dict(fixed=8,binding=4,search=2,reject=13))
            self.assertEqual(report["search_path"],"not_observed")
            vector = Path(tmp)/"vector.json"
            check.save(vector,dict(self.data,tolerance=dict(atol=1.,rtol=1.)))
            with self.assertRaises(ValueError):
                check.load(vector)

    def test_floating(self):
        value = self.result("source")[0]
        margin = check.TOL["atol"]+abs(value)*check.TOL["rtol"]
        self.result("source")[0] += .5*margin
        self.verify()
        self.result("source")[0] += margin
        self.reject()

    def test_missing_case_and_discrete_types(self):
        self.rows["source"]["exit"] = False
        self.reject()
        self.rows["source"]["exit"] = 0
        del self.rows["duplicate_key"]
        self.reject()

    def test_protocol(self):
        self.run_data["suite_sha256"] = "0"*64
        self.reject()
        self.run_data["suite_sha256"] = self.data["sha256"]
        self.rows["duplicate_key"]["reply"]["error"] = "invalid_request"
        self.reject()

    def test_rejected_binding(self):
        self.result("binding")[0]["bind"]["t"] = "增益"
        self.reject()

    def test_altered_fragment(self):
        self.result("fragment")[0]["model"]["alpha"] += 1e-11
        self.reject()

    def test_independent_search(self):
        # Same function, a different term ordering, and only the active imported column.
        program = self.result("fit_target")
        program["model"]["terms"].reverse()
        program["imports"].pop()
        self.verify()
        program["model"]["terms"][0][0] += .1
        self.reject()

    def test_search_binding(self):
        self.result("fit_target")["imports"][0]["bind"]["t"] = "增益"
        self.reject()

    def test_search_budget(self):
        self.result("fit_target")["evidence"]["candidates"] = 7
        self.reject()

    def test_nonfinite_and_ambiguous_inputs(self):
        for raw in [b'NaN',b'1e400',b'{"ok":true,"ok":false}',b'\xff']:
            with self.assertRaises(ValueError):
                check.parse(raw)


if __name__=="__main__":
    unittest.main()
