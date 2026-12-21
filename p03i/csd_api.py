"""One trusted local request per process. The transport never takes file paths or code."""
import json
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "p03h"))
import csd
import csd_bind

REQUEST = "csd.request/1"
RESPONSE = "csd.response/1"
ARGS = {"describe": [], "fit": ["task"], "fragments": ["program"],
        "bind": ["fragment", "variables"], "predict": ["program", "x"],
        "evaluate": ["program", "test"]}


def fields(obj, required, optional=()):
    if not isinstance(obj, dict) or not set(required) <= obj.keys() <= set(required) | set(optional):
        raise ValueError("unexpected fields")


def names(values):
    if (not isinstance(values, list) or not values or
            not all(isinstance(k, str) and k for k in values) or len(set(values)) != len(values)):
        raise ValueError("expected distinct variable names")
    return sorted(values)


def numeric(values):
    if not isinstance(values, list) or not values or any(type(x) not in (float, int) for x in values):
        raise ValueError("expected real vector")


def inputs(x):
    if not isinstance(x, dict) or not x:
        raise ValueError("expected feature columns")
    for column in x.values():
        numeric(column)


def sample(obj, validation=False):
    fields(obj, ("x", "y"), ("group",))
    inputs(obj["x"])
    numeric(obj["y"])
    if validation or "group" in obj:
        groups = obj["group"]
        if not isinstance(groups, list) or len(groups) != len(obj["y"]):
            raise ValueError("invalid group vector")
        if not all(isinstance(g, str) for g in groups):
            numeric(groups)


def fragment(part):
    fields(part, ("format", "id", "model", "variables"))
    csd.require(part, csd.FRAGMENT)
    model = part["model"]
    variables = names(part["variables"])
    if (part["id"] != csd.fingerprint(model) or variables != part["variables"]
            or len(model["terms"]) != 1):
        raise ValueError("invalid fragment")
    weight, tags = model["terms"][0]
    if weight != 1 or sorted({k for op, k in tags}) != variables:
        raise ValueError("invalid fragment model")
    csd.g.predict(model, {k: [0.] for k in variables})


def imports(items):
    if not isinstance(items, list):
        raise ValueError("expected imports")
    for item in items:
        fields(item, ("as", "bind", "fragment"))
        fragment(item["fragment"])


def evidence(program):
    record = program["evidence"]
    fields(record, ("train_mean", "affine_rank", "affine_columns", "candidates", "max_programs"))
    csd.g.scalar(record["train_mean"])
    cols, rank = record["affine_columns"], record["affine_rank"]
    count, limit = record["candidates"], record["max_programs"]
    if (any(type(x) is not int for x in (cols, rank, count)) or cols != 1 + len(program["variables"])
            or not 1 <= rank <= cols or count < 1
            or (limit is not None and (type(limit) is not int or limit < count))
            or csd.g.scalar(program["model"]["normalized"]) < 0):
        raise ValueError("invalid evidence")


def invoke(op, args):
    fields(args, ARGS[op])
    if op == "describe":
        return dict(request=REQUEST, response=RESPONSE, operations=ARGS,
                    formats=[csd.TASK, csd.PROGRAM, csd.FRAGMENT],
                    outcomes=["recovered", "approximation", "budget_exhausted", "insufficient"])
    if op == "fit":
        task = args["task"]
        fields(task, ("format", "train", "validation"), ("imports", "max_programs"))
        csd.require(task, csd.TASK)
        sample(task["train"])
        sample(task["validation"], validation=True)
        imports(task.get("imports", []))
        return csd.fit(task)
    if op == "bind":
        fragment(args["fragment"])
        # H needs only the feature names here. No training, validation or test observations.
        stub = dict(format=csd.TASK, train={"x": dict.fromkeys(names(args["variables"]))})
        return csd_bind.bind(stub, args["fragment"])["imports"]

    p = args["program"]
    fields(p, ("format", "variables", "imports", "model", "evidence"))
    csd.require(p, csd.PROGRAM)
    variables = names(p["variables"])
    imports(p["imports"])
    evidence(p)
    if op == "fragments":
        csd.predict(p, {k: [0.] for k in variables})
        return csd.fragments(p)
    if op == "predict":
        inputs(args["x"])
        return csd.predict(p, args["x"]).tolist()
    sample(args["test"])
    return csd.evaluate(p, args["test"])


def unique(pairs):
    obj = dict(pairs)
    if len(pairs) != len(obj):
        raise ValueError("duplicate field")
    return obj


def number(text):
    x = float(text)
    if not math.isfinite(x):
        raise ValueError("non-finite number")
    return x


def respond(raw):
    def error(code):
        return json.dumps(dict(format=RESPONSE, ok=False, error=code)), 2

    try:
        req = json.loads(raw.decode("utf-8"), object_pairs_hook=unique,
                         parse_constant=number, parse_float=number)
    except (ValueError, RecursionError):
        return error("invalid_json")
    if not isinstance(req, dict) or req.keys() != {"format", "op", "args"}:
        return error("invalid_request")
    if req["format"] != REQUEST:
        return error("unsupported_version")
    op = req["op"]
    if not isinstance(op, str) or op not in ARGS:
        return error("unknown_operation")
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            result = invoke(op, req["args"])
        return json.dumps(dict(format=RESPONSE, ok=True, result=result), allow_nan=False), 0
    except (ValueError, TypeError, KeyError, IndexError, AttributeError, ArithmeticError,
            RecursionError, np.linalg.LinAlgError):
        return error("invalid_payload")


if __name__ == "__main__":
    reply, code = respond(sys.stdin.buffer.read())
    print(reply)
    sys.exit(code)
