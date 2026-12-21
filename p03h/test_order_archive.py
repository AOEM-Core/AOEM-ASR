"""Optional replay of the original G01/General/Run01 archive in isolated interpreters."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
COMMIT = "b8557f82ae5208150e8e4e0c75e5c2fcf959ed5c"
LOCK = "db1720346b33887b89682e4b89bd5dbc0af3cb048e8991110f11e789a312e954"


def checked(data, digest):
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("G01 checksum mismatch")
    return data


def evaluate(source, archive, reverse):
    sys.path.insert(0, str(source / "p03g"))
    import general as g
    lock = json.loads(checked((archive / "lock.json").read_bytes(), LOCK))
    result = {}
    for name, task in lock["tasks"].items():
        file = archive / f"{name}_ranked.json"
        programs = json.loads(checked(file.read_bytes(), task["sha256"]))
        x = json.loads((archive / f"{name}_test.json").read_bytes())["x"]
        if reverse:
            x = dict(reversed(x.items()))
        values = g.np.stack([g.predict(p, x) for p in programs]).astype("<f8")
        if values.shape[0] != task["candidates"] or not g.np.isfinite(values).all():
            raise ValueError("unexpected predictions")
        result[name] = dict(shape=values.shape, sha256=hashlib.sha256(values.tobytes()).hexdigest())
    return result


def replay(archive):
    lock = json.loads(checked((archive / "lock.json").read_bytes(), LOCK))
    with TemporaryDirectory() as tmp:
        old = Path(tmp)
        for rel in ("p03f/structure.py", "p03g/general.py"):
            path = old / rel
            path.parent.mkdir()
            data = subprocess.check_output(["git", "show", f"{COMMIT}:{rel}"], cwd=ROOT)
            path.write_bytes(checked(data, lock["code"][path.name]))

        def run(source, reverse):
            command = [sys.executable, "-I", "-B", str(Path(__file__).resolve()),
                       "--worker", str(source), str(archive.resolve()), str(int(reverse))]
            return json.loads(subprocess.check_output(command, cwd=tmp))

        reference = run(old, False)
        for reverse in (False, True):
            if run(ROOT, reverse) != reference:
                raise ValueError("historical predictions changed")
        return reference


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "--worker":
        print(json.dumps(evaluate(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4] == "1")))
    elif len(sys.argv) == 2:
        print(json.dumps(replay(Path(sys.argv[1])), indent=2))
    else:
        raise SystemExit("usage: test_order_archive.py G01/General/Run01")
