"""Run with a fresh output directory. The independent split is generated after locking."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import general as g


def save(path, data):
    with path.open("x", encoding="utf-8") as f:
        json.dump(data, f, allow_nan=False, indent=2)


def make(name, split, seed):
    rng = np.random.default_rng(seed)
    count = 384 if split != "test" else 600
    if name == "motion":
        a, b = (3., 5.) if split == "test" else (-3., 3.)
        t = np.sort(rng.uniform(a, b, count))
        x = {"t": t.tolist()}
        signal = .4 - .2*t + .08*t*t + 1.2*np.sin(2.65*t) + .4*np.cos(2.65*t)
        noise = .07
    else:
        lim = 1.8 if split == "test" else 1.4
        u = np.sort(rng.uniform(-lim, lim, count))
        v = rng.uniform(-lim, lim, count)
        x = {"u": u.tolist(), "v": v.tolist()}
        if name == "polynomial":
            signal = 1.7 - 1.1*u*v + .3*v - .5*u*u
            noise = 0.
        else:
            signal = 1.12*np.exp(-2.37*u*u) + .46*v - .25
            noise = .02
    data = dict(x=x, y=(signal+rng.normal(0,noise,count)).tolist(),
                group=np.repeat(np.arange(6), count//6).tolist())
    return data, signal


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def experiment(root):
    root.mkdir()
    names = ("polynomial", "nonlinear", "motion")
    sources = [Path(__file__), Path(g.__file__), g.CORE]
    lock = dict(code={p.name:digest(p) for p in sources}, tasks={},
                software=[sys.version, np.__version__], penalty=g.PENALTY,
                score="test MAE vs noisy observations, after validation selection")
    for k, name in enumerate(names):
        task = {s:make(name, s, 101+10*k+i)[0] for i,s in enumerate(("train","validation"))}
        save(root/f"{name}.json", task)
        start = time.perf_counter()
        ranked = g.search(task)
        elapsed = time.perf_counter()-start
        file = root/f"{name}_ranked.json"
        save(file, ranked)
        lock["tasks"][name] = dict(candidates=len(ranked), seconds=elapsed, sha256=digest(file))
    save(root/"lock.json",lock)
    print("locked", digest(root/"lock.json"), flush=True)

    results = {}
    for k,name in enumerate(names):
        file = root/f"{name}_ranked.json"
        if digest(file)!=lock["tasks"][name]["sha256"]:
            raise RuntimeError("program mismatch")
        ranked = json.loads(file.read_text())
        test, clean = make(name,"test",900+k)
        save(root/f"{name}_test.json",test)
        pred = np.array([g.predict(p,test["x"]) for p in ranked])
        if not np.isfinite(pred).all():
            raise ValueError("invalid prediction")
        y = np.array(test["y"])
        mae = abs(pred-y).mean(axis=1)
        baseline = next(i for i,p in enumerate(ranked) if p["family"]=="plain")
        result = dict(selected=ranked[0], mae=mae[0], clean_mae=abs(pred[0]-clean).mean(),
                      baseline_mae=mae[baseline], worst_mae=max(abs(pred[0]-y).reshape(6,-1).mean(1)),
                      regret=mae[0]-min(mae), **lock["tasks"][name])
        results[name]=result
        print(name, result)
    save(root/"results.json", results)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    experiment(parser.parse_args().directory)
