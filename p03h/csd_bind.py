"""Try all injective bindings of one CSD fragment on a new task."""
import argparse
from itertools import permutations
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import csd


def bind(task, fragment):
    """Add candidate feature columns without consulting any labels."""
    csd.require(task, csd.TASK)
    csd.require(fragment, csd.FRAGMENT)
    names = sorted(task["train"]["x"])
    sources = fragment["variables"]
    if not 1 <= len(sources) <= min(len(names), 2):
        raise ValueError("need one or two distinct source and target variables")
    items = list(task.get("imports", []))
    occupied = set(names) | {item["as"] for item in items}
    for i, targets in enumerate(permutations(names, len(sources))):
        alias = f"{fragment['id']}.{i}"
        if alias in occupied:
            raise ValueError("fragment alias already in use")
        items.append({"as": alias, "fragment": fragment, "bind": dict(zip(sources, targets))})
    return dict(task, imports=items)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("task", type=Path)
    cli.add_argument("fragments", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--index", type=int, default=0)
    args = cli.parse_args()
    fragment = csd.read(args.fragments)[args.index]
    csd.save(args.output, bind(csd.read(args.task), fragment))
