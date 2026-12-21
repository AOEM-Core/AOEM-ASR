"""P03H data-only scalar experiments. Requires Python, NumPy and P03G."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "p03g"))
import general as g

TASK = "csd.task/1"
PROGRAM = "csd.program/1"
FRAGMENT = "csd.fragment/1"
# Fixed predictive thresholds. Neither is evidence of symbolic uniqueness.
EXACT = 1e-6
USEFUL = .95


def read(path):
    def unique(pairs):
        obj = dict(pairs)
        if len(obj) != len(pairs):
            raise ValueError("duplicate JSON key")
        return obj

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def save(path, obj):
    data = json.dumps(obj, allow_nan=False, ensure_ascii=False, indent=2)
    with path.open("x", encoding="utf-8", newline="\n") as fp:
        fp.write(data + "\n")


def fingerprint(obj):
    data = json.dumps(obj, allow_nan=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def require(obj, schema):
    if obj.get("format") != schema:
        raise ValueError(f"expected {schema}")


def fragments(program):
    """Export unit-weight nonlinear or interaction terms on raw inputs only."""
    require(program, PROGRAM)
    model = program["model"]
    result = []
    for weight, tags in model["terms"]:
        keys = g.term_key(tags)
        variables = sorted({name for op, name in keys})
        transformed = any(op != "id" for op, name in keys)
        if not weight or not (transformed or len(keys) == 2):
            continue
        if not set(variables) <= set(program["variables"]):
            continue  # Derived dependencies would require a nested program.
        unit = dict(terms=[[1., keys]], family="plain", variable=None, alpha=None)
        if transformed:
            unit.update({k: model[k] for k in ("family", "variable", "alpha")})
        result.append(dict(format=FRAGMENT, id=fingerprint(unit), model=unit,
                           variables=variables))
    return result


def augment(raw, variables, imports):
    if sorted(raw) != variables:
        raise ValueError("raw variable identity changed")
    inputs = g.inputs(raw)
    features = inputs.copy()
    for item in imports:
        frag, binding, alias = item["fragment"], item["bind"], item["as"]
        require(frag, FRAGMENT)
        model = frag["model"]
        if frag["id"] != fingerprint(model):
            raise ValueError("changed fragment")
        if not isinstance(alias, str) or not alias or alias in features:
            raise ValueError("derived variable collision")
        if sorted(binding) != frag["variables"] or not set(binding.values()) <= set(raw):
            raise ValueError("incomplete or unknown binding")
        mapped = {source: inputs[target] for source, target in binding.items()}
        features[alias] = g.predict(model, mapped)
    return features


def fit(task):
    require(task, TASK)
    if set(task) - {"format", "train", "validation", "imports", "max_programs"}:
        raise ValueError("fit accepts train and validation data only")
    imports = task.get("imports", [])
    budget = task.get("max_programs")
    variables = sorted(task["train"]["x"])
    learning = {}
    for split in ("train", "validation"):
        sample = task[split]
        x = augment(sample["x"], variables, imports)
        learning[split] = dict(sample, x=x)
    ranked = g.search(learning, max_programs=budget)
    raw = g.inputs(task["train"]["x"])
    y = np.asarray(task["train"]["y"], dtype=float)
    design = np.column_stack([np.ones_like(y), *raw.values()])
    evidence = dict(train_mean=float(y.mean()),
                    affine_rank=int(np.linalg.matrix_rank(design)),
                    affine_columns=design.shape[1],
                    candidates=len(ranked), max_programs=budget)
    return dict(format=PROGRAM, variables=variables, imports=imports,
                model=ranked[0], evidence=evidence)


def predict(program, raw):
    require(program, PROGRAM)
    x = augment(raw, program["variables"], program["imports"])
    output = g.predict(program["model"], x)
    if not np.isfinite(output).all():
        raise ValueError("nonfinite prediction")
    return output


def evaluate(program, test):
    """Report evidence on new observations. Never refit or reselect here."""
    pred = predict(program, test["x"])
    y = g.vector(test["y"])
    if y.shape != pred.shape:
        raise ValueError("invalid independent targets")
    stats = program["evidence"]
    mae = float(np.mean(abs(pred - y)))
    baseline = float(np.mean(abs(stats["train_mean"] - y)))
    val_ratio = program["model"]["normalized"]
    test_ratio = mae / max(1e-10, baseline)
    worst = max(val_ratio, test_ratio)
    if stats["affine_rank"] < stats["affine_columns"]:
        status, reason = "insufficient", "affine_rank_deficient"
    elif baseline <= 1e-10 or np.ptp(y) <= 1e-10:
        status, reason = "insufficient", "uninformative_baseline"
    elif worst <= EXACT:
        status, reason = "recovered", "predictive_tolerance"
    elif stats["max_programs"] == stats["candidates"]:
        status, reason = "budget_exhausted", "program_limit"
    elif worst <= USEFUL:
        status, reason = "approximation", "partial_predictive_gain"
    else:
        status, reason = "insufficient", "weak_predictive_gain"
    return dict(status=status, reason=reason, mae=mae, baseline=baseline,
                validation_ratio=val_ratio, test_ratio=test_ratio)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("action", choices=["fit", "fragments", "predict", "evaluate"])
    cli.add_argument("input", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--program", type=Path)
    args = cli.parse_args()
    if (args.action in {"predict", "evaluate"}) != (args.program is not None):
        cli.error("--program is required exclusively for predict or evaluate")
    sample = read(args.input)
    if args.action == "fit":
        out = fit(sample)
    elif args.action == "fragments":
        out = fragments(sample)
    elif args.action == "predict":
        out = predict(read(args.program), sample["x"]).tolist()
    else:
        out = evaluate(read(args.program), sample)
    save(args.output, out)


if __name__ == "__main__":
    main()
