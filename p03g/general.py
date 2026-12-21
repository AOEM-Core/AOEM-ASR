"""Domain-neutral scalar regression and JSON programs, using only NumPy."""
import argparse
from collections.abc import Mapping
import importlib.util
import json
from numbers import Real
from pathlib import Path

import numpy as np


CORE = Path(__file__).resolve().parents[1] / "p03f" / "structure.py"
spec = importlib.util.spec_from_file_location("structure", CORE)
core = importlib.util.module_from_spec(spec)
spec.loader.exec_module(core)

GRID = np.linspace(.25, 6, 24)
PENALTY = .003


def vector(values):
    a = np.asarray(values)
    if a.dtype.kind not in "iuf" or a.ndim != 1 or not a.size:
        raise ValueError("expected a nonempty real vector")
    a = a.astype(float, copy=False)
    if not np.isfinite(a).all():
        raise ValueError("expected finite values")
    return a


def inputs(data):
    if not isinstance(data, Mapping) or not data:
        raise ValueError("missing predictors")
    if any(not isinstance(k, str) or not k for k in data):
        raise ValueError("variable names must be nonempty strings")
    # Fix the order of columns, family enumeration and tie breaks at the API boundary.
    arrays = {k: vector(data[k]) for k in sorted(data)}
    if len({a.size for a in arrays.values()}) != 1:
        raise ValueError("predictors must be equally sized")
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


def term_key(tags):
    """Normalize both legacy JSON lists and native tuple tags without mutating them."""
    if not isinstance(tags, (list, tuple)) or len(tags) > 2:
        raise ValueError("expected a constant, unary or binary term")
    for tag in tags:
        if (not isinstance(tag, (list, tuple)) or len(tag) != 2 or
                not all(isinstance(s, str) and s for s in tag)):
            raise ValueError("expected (transform, variable) tags")
    return core.product_key(map(tuple, tags))


def scalar(value):
    if not isinstance(value, Real) or isinstance(value, bool):
        raise ValueError("expected a real scalar")
    try:
        value = float(value)
    except OverflowError as e:
        raise ValueError("scalar out of range") from e
    if not np.isfinite(value):
        raise ValueError("expected a finite scalar")
    return value


def predict(program, features):
    """Evaluate a data-only program. Accept in-memory or JSON round-tripped records."""
    x = inputs(features)
    if not isinstance(program, Mapping) or not {"family", "variable", "alpha", "terms"} <= program.keys():
        raise ValueError("incomplete program")
    family, name, alpha = program["family"], program["variable"], program["alpha"]
    if family == "plain":
        if name is not None or alpha is not None:
            raise ValueError("plain programs have no transform")
    else:
        if not isinstance(name, str) or name not in x:
            raise ValueError(f"missing transform variable {name!r}")
        alpha = scalar(alpha)
    entries = program["terms"]
    if not isinstance(entries, (list, tuple)) or not entries:
        raise ValueError("expected a nonempty term list")
    try:
        with np.errstate(over="raise", invalid="raise"):
            terms = expand(x, family, name, alpha)
            result = np.zeros_like(terms[()])
            for entry in entries:
                if not isinstance(entry, (list, tuple)) or len(entry) != 2:
                    raise ValueError("expected a weight and a term")
                key = term_key(entry[1])
                if key not in terms:
                    raise ValueError(f"missing variable or unsupported term {key!r}")
                result += scalar(entry[0]) * terms[key]
            return result
    except FloatingPointError as e:
        raise ValueError("non-finite prediction") from e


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


def search(task, *, max_programs=None):
    """Rank by grouped validation, optionally stopping after N distinct fitted programs."""
    if max_programs is not None and (type(max_programs) is not int or max_programs < 1):
        raise ValueError("max_programs must be a positive integer")
    train, dev = task["train"], task["validation"]
    x, xv = inputs(train["x"]), inputs(dev["x"])
    y, yv = (vector(d["y"]) for d in (train, dev))
    if x.keys() != xv.keys():
        raise ValueError("train and validation require the same variables")
    for xs, ys in ((x,y), (xv,yv)):
        if ys.shape != next(iter(xs.values())).shape:
            raise ValueError("invalid target")
    groups = np.asarray(dev["group"])
    if (groups.shape != yv.shape or groups.dtype.kind not in "biufUS" or
            (groups.dtype.kind == "f" and not np.isfinite(groups).all()) or len(np.unique(groups)) < 2):
        raise ValueError("validation requires at least two groups")
    def grouped(yp):
        return np.array([[np.mean(abs(yv[groups==g]-yp[groups==g]))] for g in np.unique(groups)])
    ref = grouped(np.full_like(yv, y.mean()))
    programs = []
    def ranked():
        return sorted(programs, key=lambda p: (p["score"], p["length"]))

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
                if len(programs) == max_programs:
                    return ranked()
    return ranked()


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
