"""Private offline search process. No scene or shader text crosses this interface."""
import hashlib
import json
import os
from pathlib import Path
import subprocess


def discover(weight, report):
    exe = os.environ.get("ASR_CSD_EXE")
    if not exe:
        report["csd"] = {"invoked": False}
        return None
    path = Path(exe).resolve(strict=True)
    points = []
    for i in range(64):
        x = ((37*i) % 64 + 1)/64
        points.append([x, weight(x, 1.) / weight(1., x)])
    payload = json.dumps(points, allow_nan=False).encode()
    result = subprocess.run([str(path)], input=payload, stdout=subprocess.PIPE,
                            check=True, timeout=120)
    data = json.loads(result.stdout)
    receipt = report["csd"] = dict(invoked=True, fits=data["fits"],
        executable=hashlib.sha256(path.read_bytes()).hexdigest(),
        input=hashlib.sha256(payload).hexdigest(),
        response=hashlib.sha256(result.stdout).hexdigest(), accepted=False)
    program = data["program"]
    if not program or program["version"] != 1 or program["keys"] != [1]:
        return None
    # Strip the fitted outer affine transform. The caller must prove the
    # resulting structure exactly against both original Cycles branches.
    terms = program["formula"]["terms"]
    if len(terms) != 1:
        return None
    def degree(body, depth=0):
        if depth > 8:
            return 0
        if body == {"input": 0}:
            return 1
        if set(body) != {"binary"}:
            return 0
        op, left, right = body["binary"]
        if op != "multiply":
            return 0
        a,b = degree(left,depth+1),degree(right,depth+1)
        return a+b if a and b else 0
    n = degree(terms[0]["body"])
    if 1 <= n <= 8:
        receipt["degree"] = n
        return n
    return None
