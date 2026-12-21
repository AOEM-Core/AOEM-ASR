"""Lock multi-seed fits, then generate test splits in a clean Python process."""
from collections import Counter
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
import csd
import general_test as prior

LEGACY = ("polynomial", "nonlinear", "motion")
TRANSFER = ("scratch", "reused", "misbound", "unlimited")
CASES = LEGACY + ("limited", "outside", "noise", "aliased", "source") + TRANSFER
SEEDS = range(10)


def make(case, seed, split):
    # Matched arms share all observations. Source and target never share data.
    name = "target" if case in TRANSFER else "polynomial" if case == "limited" else case
    offset = {"train": 0, "validation": 1, "test": 2}[split]
    index = (CASES + ("target",)).index(name)
    stream = 8040100 + seed * 100 + index * 3 + offset
    if name in LEGACY:
        return prior.make(name, split, stream)
    rng = np.random.default_rng(stream)
    n = 600 if split == "test" else 384
    width = 1.8 if split == "test" else 1.4
    u = np.sort(rng.uniform(-width, width, n))
    v = rng.uniform(-width, width, n)
    x = {"u": u, "v": v}
    if name == "outside":
        y = abs(u - .31) + .7 * v
    elif name == "noise":
        y = rng.normal(size=n)
    elif name == "aliased":
        if split != "test":
            x["v"] = 2 * u
        y = 2 * u - .5 * x["v"]
    elif name == "source":
        x = {"t": u}
        y = .5 + 1.2 * np.exp(-2.25 * u**2)
    elif name == "target":
        x = {"signal": u, "gain": v}
        y = .31 * u + 1.4 * v * np.exp(-2.25 * u**2)
    else:
        raise ValueError(name)
    return dict(x={k: a.tolist() for k, a in x.items()}, y=y.tolist(),
                group=np.repeat(np.arange(6), n // 6).tolist()), y


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def protocol():
    sources = (HERE, Path(csd.__file__), Path(prior.__file__),
               Path(csd.g.__file__), csd.g.CORE)
    return dict(code={p.name: checksum(p) for p in sources},
                seeds=list(SEEDS), cases=list(CASES), python=sys.version,
                numpy=np.__version__, exact=csd.EXACT, useful=csd.USEFUL)


def freeze(root):
    root.mkdir(parents=True)
    lock = dict(protocol=protocol(), files={})
    for seed in SEEDS:
        folder = root / f"s{seed:02d}"
        folder.mkdir()
        for case in CASES:
            task = {s: make(case, seed, s)[0] for s in ("train", "validation")}
            task["format"] = csd.TASK
            if case == "limited":
                task["max_programs"] = 1
            if case in TRANSFER and case != "unlimited":
                task["max_programs"] = 6
            if case in ("reused", "misbound"):
                fragment, = csd.read(folder / "fragments.json")
                dest = "signal" if case == "reused" else "gain"
                task["imports"] = [{"as": "response", "fragment": fragment,
                                    "bind": {"t": dest}}]
            csd.save(folder / f"{case}_task.json", task)
            program = csd.fit(task)
            file = folder / f"{case}.json"
            csd.save(file, program)
            if case == "source":
                csd.save(folder / "fragments.json", csd.fragments(csd.read(file)))
        for file in sorted(folder.glob("*.json")):
            lock["files"][file.relative_to(root).as_posix()] = checksum(file)
        print("prepared", folder.name, flush=True)
    csd.save(root / "lock.json", lock)
    return checksum(root / "lock.json")


def evaluate(root, digest):
    path = root / "lock.json"
    lock = csd.read(path)
    if checksum(path) != digest or lock["protocol"] != protocol():
        raise RuntimeError("lock or environment mismatch")
    for file, expected in lock["files"].items():
        if checksum(root / file) != expected:
            raise RuntimeError("changed fit: " + file)

    report = {}
    for case in CASES:
        records = []
        for seed in SEEDS:
            folder = root / f"s{seed:02d}"
            program = csd.read(folder / f"{case}.json")
            test, clean = make(case, seed, "test")
            original = csd.predict(program, test["x"])
            test["x"] = dict(reversed(test["x"].items()))
            csd.save(folder / f"{case}_test.json", test)
            result = csd.evaluate(program, test)
            pred = csd.predict(program, test["x"])
            np.testing.assert_array_equal(pred, original)
            active = any(var == "response" for _, tags in program["model"]["terms"]
                         for op, var in tags)
            result.update(seed=seed, used_fragment=active,
                          candidates=program["evidence"]["candidates"])
            if case != "noise":
                result["clean_mae"] = float(np.mean(abs(pred - clean)))
            records.append(result)
        stats = dict(status=dict(Counter(r["status"] for r in records)),
                     used_fragment=sum(r["used_fragment"] for r in records))
        for key in ("mae", "clean_mae", "test_ratio", "candidates"):
            if key in records[0]:
                stats[key] = np.percentile([r[key] for r in records], [0, 50, 100]).tolist()
        report[case] = dict(stats=stats, runs=records)
        print(case, stats, flush=True)
    csd.save(root / "results.json", dict(lock=digest, cases=report))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("directory", type=Path)
    cli.add_argument("--evaluate", metavar="LOCK_SHA256")
    args = cli.parse_args()
    if args.evaluate:
        evaluate(args.directory, args.evaluate)
    else:
        frozen = freeze(args.directory)
        print("locked", frozen, flush=True)
        subprocess.run([sys.executable, "-I", "-B", str(HERE), str(args.directory),
                        "--evaluate", frozen], check=True)
