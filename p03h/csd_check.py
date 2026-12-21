"""Check CLI contracts and automatic feature binding on fresh target observations."""
import argparse
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parent))
import csd
import csd_bind
from csd_test import checksum, protocol, SEEDS


def cli(*args):
    subprocess.run([sys.executable, "-I", "-B", str(Path(csd.__file__)), *args],
                   check=True)


def rejects(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError(f"{fn.__name__} accepted invalid input")


def sample(seed, split):
    rng = np.random.default_rng(910200 + 3 * seed + split)
    n = 600 if split == 2 else 384
    width = 1.8 if split == 2 else 1.4
    a = np.sort(rng.uniform(-width, width, n))
    b = rng.uniform(-width, width, n)
    u, v = (b, a) if seed % 2 else (a, b)
    y = .31 * u + 1.4 * v * np.exp(-2.25 * u**2)
    return dict(x={"b": b.tolist(), "a": a.tolist()}, y=y.tolist(),
                group=np.repeat(np.arange(6), n // 6).tolist())


def run(source, root):
    root.mkdir(parents=True)
    lock = dict(protocol=protocol(), scripts={p.name: checksum(p) for p in
                (HERE, Path(csd_bind.__file__))}, files={})
    provenance = csd.read(source / "lock.json")
    if provenance["protocol"] != lock["protocol"]:
        raise RuntimeError("different source protocol")
    for seed in SEEDS:
        folder = root / f"s{seed:02d}"
        folder.mkdir()
        original = source / folder.name / "source.json"
        if checksum(original) != provenance["files"][folder.name + "/source.json"]:
            raise RuntimeError("source model changed")
        exports = folder / "features.json"
        cli("fragments", original, exports)
        feature, = csd.read(exports)
        base = dict(format=csd.TASK, max_programs=6,
                    train=sample(seed, 0), validation=sample(seed, 1))
        auto = csd_bind.bind(base, feature)
        for name, task in (("scratch", base), ("auto", auto)):
            path = folder / f"{name}_task.json"
            csd.save(path, task)
            cli("fit", path, folder / f"{name}.json")
        for file in sorted(folder.glob("*.json")):
            lock["files"][file.relative_to(root).as_posix()] = checksum(file)
    csd.save(root / "lock.json", lock)
    digest = checksum(root / "lock.json")
    print("locked", digest, flush=True)
    for file, expected in lock["files"].items():
        if checksum(root / file) != expected:
            raise RuntimeError("changed candidate or sample")

    runs = []
    for seed in SEEDS:
        folder = root / f"s{seed:02d}"
        sample_file = folder / "test.json"
        test = sample(seed, 2)
        test["x"] = dict(reversed(test["x"].items()))
        csd.save(sample_file, test)
        record = {}
        for name in ("scratch", "auto"):
            path = folder / f"{name}.json"
            out = folder / f"{name}_score.json"
            cli("evaluate", sample_file, out, "--program", path)
            record[name] = csd.read(out)
        path = folder / "auto.json"
        model = csd.read(path)
        active = {v for _, tags in model["model"]["terms"] for op, v in tags}
        bindings = [f["bind"]["t"] for f in model["imports"] if f["as"] in active]
        record["correct_binding"] = bindings == ["b" if seed % 2 else "a"]
        runs.append(record)
        # No answers or donor files in the input to prediction.
        csd.save(folder / "x.json", {"x": test["x"]})
        cli("predict", folder / "x.json", folder / "y.json", "--program", path)
        np.testing.assert_array_equal(csd.read(folder / "y.json"),
                                      csd.predict(model, test["x"]))
        rejects(csd.predict, model, {"a": [1.]})
        rejects(csd.predict, model, dict(test["x"], other=test["y"]))
        rejects(csd.fit, dict(csd.read(folder / "scratch_task.json"), test=test))
        item = model["imports"][0]
        for broken in ({"as": "a"}, {"bind": {"t": "c"}},
                       {"fragment": dict(item["fragment"], id="changed")}):
            rejects(csd.predict, dict(model, imports=[dict(item, **broken)]), test["x"])
    csd.save(root / "results.json", dict(lock=digest, runs=runs))
    print("correct", sum(r["correct_binding"] for r in runs))
    for name in ("scratch", "auto"):
        print(name, np.percentile([r[name]["mae"] for r in runs], [0, 50, 100]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    run(args.source, args.directory)
