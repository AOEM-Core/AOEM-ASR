"""Domain-neutral scalar regression and JSON programs, using only NumPy."""
import argparse
import importlib.util
import json
from pathlib import Path

import numpy as np


CORE = Path(__file__).resolve().parents[1] / "p03f" / "structure.py"
spec = importlib.util.spec_from_file_location("structure", CORE)
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)

GRID = np.linspace(.25, 6, 24)
PENALTY = .003


def inputs(data):
    if not data:
        raise ValueError("missing predictors")
    arrays = {k: np.asarray(v, dtype=float) for k, v in data.items()}
    n = len(next(iter(arrays.values())))
    if not n or any(v.shape != (n,) or not np.all(np.isfinite(v)) for v in arrays.values()):
        raise ValueError("predictors must be finite, nonempty, equally sized vectors")
    return arrays


def expand(features, family, variable, alpha):
    # Tuple tags keep generated columns distinct even with arbitrary user names.
    feats = {("id", k): x for k, x in features.items()}
    if family != "plain":
        x = features[variable]
        if family == "periodic":
            feats["sin", variable] = np.sin(alpha * x)
            feats["cos", variable] = np.cos(alpha * x)
        elif family == "gaussian":
            feats["gauss", variable] = np.exp(-alpha * x**2)
        elif family == "saturating":
            feats["tanh", variable] = np.tanh(alpha * x)
        else:
            raise ValueError(family)
    return core.basis(feats)


def predict(program, features):
    """Evaluate a data-only program. Accept in-memory or JSON round-tripped records."""
    terms = expand(inputs(features), program["family"], program["variable"], program["alpha"])
    return sum(w * terms[tuple(map(tuple, t))] for w, t in program["terms"])


def tune(loss):
    # Minimize train SSE, bracket the best grid point then refine locally.
    points = [loss(a)[0] for a in GRID]
    i = int(np.argmin(points))
    left, right = GRID[max(i-1, 0)], GRID[min(i+1, len(GRID)-1)]
    for _ in range(25):
        a, b = (2*left+right)/3, (left+2*right)/3
        if loss(a)[0] < loss(b)[0]:
            right = b
        else:
            left = a
    return float(min([GRID[i], (left+right)/2], key=lambda a: loss(a)[0]))


def search(task):
    """Fit on train only. Rank complete programs using grouped validation only."""
    train, dev = task["train"], task["validation"]
    x, xv = inputs(train["x"]), inputs(dev["x"])
    y, yv = (np.asarray(d["y"], dtype=float) for d in (train, dev))
    if x.keys() != xv.keys():
        raise ValueError("train and validation require the same variables")
    for xs, ys in ((x,y), (xv,yv)):
        if ys.shape != next(iter(xs.values())).shape or not np.isfinite(ys).all():
            raise ValueError("invalid target")
    groups = np.asarray(dev["group"])
    if groups.shape != yv.shape or len(np.unique(groups)) < 2:
        raise ValueError("validation requires at least two groups")
    def grouped(yp):
        return np.array([[np.mean(abs(yv[groups==g]-yp[groups==g]))] for g in np.unique(groups)])
    ref = grouped(np.full_like(yv, y.mean()))
    programs = []
    fitted = set()
    families = [("plain", None)]
    families.extend((k, v) for v in x for k in ("periodic", "gaussian", "saturating"))
    for family, name in families:
        for seed in ([None] if name is None else GRID):
            columns = expand(x, family, name, seed)
            matrix = np.column_stack(list(columns.values()))
            for model in core.path(matrix, y, np.ones(len(y)), min(6, matrix.shape[1])):
                tags = tuple(sorted(list(columns)[i] for i in model))
                if tags in fitted:
                    continue
                fitted.add(tags)

                def project(alpha):
                    bank = expand(x, family, name, alpha)
                    X = np.column_stack([bank[tag] for tag in tags])
                    coef = np.linalg.lstsq(X, y, rcond=None)[0]
                    return float(np.mean((X@coef-y)**2)), coef

                alpha = tune(project) if name is not None else None
                loss, coef = project(alpha)
                record = dict(family=family, variable=name, alpha=alpha,
                              terms=list(zip(coef.tolist(), tags)))
                err = grouped(predict(record, xv))
                risk, avg, leave = core.risk(err, ref, np.ones(1))
                ops = sum(len(t)==2 for t in tags) + len({f for t in tags for f in t if f[0]!="id"})
                length = len(tags) + int(alpha is not None) + ops
                record.update(score=risk+PENALTY*length, length=length, train_mse=loss,
                              validation_mae=err.mean(), validation_worst=err.max(),
                              normalized=avg, leave_out=leave)
                programs.append(record)
    return sorted(programs, key=lambda p: (p["score"], p["length"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--program", type=Path)
    args = parser.parse_args()
    data = json.loads(args.task.read_text(encoding="utf-8"))
    if args.program:
        candidate = json.loads(args.program.read_text(encoding="utf-8"))[0]
        result = predict(candidate, data["x"]).tolist()
    else:
        result = search(data)
    with args.output.open("x", encoding="utf-8") as fp:
        json.dump(result, fp, allow_nan=False)
