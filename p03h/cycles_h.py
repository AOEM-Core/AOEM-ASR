"""Capture the development set once into a new run."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'p03'))
import reference


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    root = Path(sys.argv[sys.argv.index('--')+1])
    dest = root/'Scratch/YA-001/v009/ASR/P03/Compiler/H01'
    f = dest/'design.json'
    key = reference.digest(f)
    reference.save(dest/'Design03H_bind.json', dict(lock=key, script=reference.digest(Path(__file__))))
    reference.schedule = lambda mode: json.loads(f.read_text())['jobs']
    reference.main(SimpleNamespace(studio=root, run='Design03H', samples=128, mode='reference'))
    assert reference.digest(f) == key
