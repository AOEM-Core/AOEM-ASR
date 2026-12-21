"""Optional local compatibility replay against archived H01 programs."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from csd_api_test import API, call, request

LOCKS = {"Run01": "03a1c52ee76d74e7b8f41e7fc645a76000edeb87998e41a7dd2eef3d757e69bd",
         "Bind01": "99042fa53dd6d2c79dc33f4724d94d0611d15b136df46246c808d8049f99b9d5"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify(root):
    lock = read(root / "lock.json")
    report = read(root / "results.json")
    if not digest(root / "lock.json") == LOCKS[root.name] == report["lock"]:
        raise ValueError("expected archived P03H experiment")
    for file, expected in lock["files"].items():
        if digest(root / file) != expected:
            raise ValueError("source file changed")
    return report


def replay(root):
    old = verify(root / "Run01")
    bound = verify(root / "Bind01")
    outcomes = Counter()
    metrics = {"status", "reason", "mae", "baseline", "test_ratio", "validation_ratio"}

    def evaluate(program, sample, expected):
        sample["x"] = dict(reversed(sample["x"].items()))
        score = call(request("evaluate", program=program, test=sample))
        if score != {field:expected[field] for field in metrics}:
            raise AssertionError("evaluation changed")
        outcomes[score["status"]] += 1

    for i, scores in enumerate(bound["runs"]):
        folder = f"s{i:02d}"
        source, target = root/"Run01"/folder, root/"Bind01"/folder
        for name, data in old["cases"].items():
            evaluate(read(source/(name+".json")), read(source/(name+"_test.json")),
                     data["runs"][i])
        sample = read(target/"test.json")
        for name in ("auto", "scratch"):
            evaluate(read(target/(name+".json")), sample, scores[name])
        model = read(target/"auto.json")
        part, = call(request("fragments", program=read(source/"source.json")))
        bindings = call(request("bind", fragment=part, variables=list(sample["x"])))
        if bindings != model["imports"]:
            raise AssertionError("import identifiers or bindings changed")
        prediction = call(request("predict", program=model, x=sample["x"]))
        if prediction != read(target/"y.json"):
            raise AssertionError("prediction changed")
        print(folder, sum(outcomes.values()), flush=True)
    if sum(outcomes.values()) != 140 or len(bound["runs"]) != 10:
        raise AssertionError("archive incomplete")
    return dict(locks=LOCKS, python=sys.version, numpy=np.__version__, api=digest(API),
                outcomes=outcomes, binding_replays=10, predictions=6000)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = replay(args.archive)
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, indent=2)
    print(result)
