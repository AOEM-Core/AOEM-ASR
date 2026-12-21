"""Standalone subprocess contract tests. No local assets or third-party service required."""
from pathlib import Path
import json
import subprocess
import sys
import unittest

import numpy as np

API = Path(__file__).with_name("csd_api.py")


def request(op, **args):
    return dict(format="csd.request/1", op=op, args=args)


def call(message, error=None):
    payload = message if isinstance(message, bytes) else json.dumps(message).encode("utf-8")
    proc = subprocess.run([sys.executable, "-I", "-B", str(API)], input=payload,
                          capture_output=True, timeout=60)
    reply = json.loads(proc.stdout)
    expected = {"format": "csd.response/1", "ok": error is None}
    if error is not None:
        expected["error"] = error
    result = reply.pop("result") if error is None else None
    if reply != expected or proc.returncode != (0 if error is None else 2):
        raise AssertionError((reply, proc.returncode))
    return result


def observations(kind, seed):
    rng = np.random.default_rng(seed)
    u = np.sort(rng.uniform(-1.6, 1.6, 192))
    v = rng.uniform(-1.6, 1.6, len(u))
    if kind == "alias":
        x = {"u": u, "v": 2*u}
        y = u
    else:
        feature = np.exp(-1.75*u*u)
        if kind == "donor":
            x, y = {"t": u}, .16 + 1.2*feature
        else:
            x, y = {"增益": v, "位置": u}, -.23*u + 1.1*v*feature
    return dict(x={k:v.tolist() for k,v in x.items()}, y=y.tolist(),
                group=np.repeat(np.arange(6), 32).tolist())


def task(kind):
    return dict(format="csd.task/1", train=observations(kind, 3701),
                validation=observations(kind, 3702))


class Contract(unittest.TestCase):
    def test_round_trip(self):
        source = call(request("fit", task=task("donor")))
        part, = call(request("fragments", program=source))
        raw = task("target")
        names = list(raw["train"]["x"])
        raw["imports"] = call(request("bind", fragment=part, variables=names))
        self.assertEqual(len(raw["imports"]), 2)
        model = call(request("fit", task=dict(raw, max_programs=6)))
        active = {k for _, tags in model["model"]["terms"] for _, k in tags}
        self.assertEqual([r["bind"] for r in model["imports"] if r["as"] in active],
                         [{"t": "位置"}])
        test = observations("target", 3811)
        reverse = dict(reversed(test["x"].items()))
        pred = call(request("predict", program=model, x=reverse))
        np.testing.assert_allclose(pred, test["y"], atol=1e-8)
        self.assertEqual(pred, call(request("predict", program=model, x=test["x"])))
        report = call(request("evaluate", program=model, test=test))
        self.assertEqual(report["status"], "recovered")
        self.assertLess(report["mae"], 1e-8)

    def test_insufficient(self):
        program = call(request("fit", task=task("alias")))
        score = call(request("evaluate", program=program, test=observations("alias", 3819)))
        self.assertEqual((score["status"], score["reason"]), ("insufficient", "affine_rank_deficient"))

    def test_wire(self):
        info = call(request("describe"))
        self.assertEqual(set(info["operations"]), {"describe","fit","fragments","bind","predict","evaluate"})
        for data in (b'{"a":1,"a":2}', b'NaN', b'1e400', b'\xff', b'{}{}'):
            call(data, "invalid_json")
        call({}, "invalid_request")
        call(dict(request("describe"), format="csd.request/2"), "unsupported_version")
        call(request("run"), "unknown_operation")

    def test_rejects(self):
        fit = task("donor")
        source = call(request("fit", task=fit))
        part, = call(request("fragments", program=source))
        invalid = [
            request("fit", task=dict(fit, test={})),
            request("fit", task=dict(fit, validation=dict(fit["validation"], hidden=[]))),
            request("fit", task=dict(fit, format="csd.task/2")),
            request("fit", task=dict(fit, max_programs=True)),
            request("bind", fragment=part, variables=["u", "u"]),
            request("bind", fragment=dict(part, id="bad"), variables=["a"]),
            request("bind", fragment=part, variables=["u"], y=[1]),
            request("fragments", program=dict(source, format="csd.program/2")),
            request("predict", program=source, x={"t": [True, 0]}),
            request("predict", program=source, x={"wrong": [0]}),
            request("predict", program=source, x={"t": [1]}, y=[1]),
            request("predict", program=source, x={"t": [1], "u": [2]}),
            request("evaluate", program=source, test={"x": {"t":[0]}, "y": []}),
            request("evaluate", program=dict(source, evidence={}), test=fit["train"]),
        ]
        for msg in invalid:
            call(msg, "invalid_payload")


if __name__ == "__main__":
    unittest.main()
