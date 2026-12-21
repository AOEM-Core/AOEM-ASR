"""Three independent speeds, sampled only after the policy and programs are frozen."""
import json
import math
from pathlib import Path
import random
import secrets
import sys
from types import SimpleNamespace

FREQUENCIES = {'a': (1, 1), 'b': (2, 3), 'c': (3, 4)}


def make(seed, prefix):
    r = random.Random(seed)
    offset = r.uniform(.15, .85)
    a, b, c = [r.uniform(0, math.tau) for _ in range(3)]
    lamp, gain = FREQUENCIES[prefix]
    out = []
    for q in range(24):
        i = 12+q//4
        phase = math.pi*(q+offset)/12
        out.append([f'{prefix}{q:02}', i, 12+(i-11)%6, (q%4+offset)/4,
                    round(28*math.sin(phase+a), 5), round(116*math.cos(phase*lamp+b), 5),
                    r.randrange(20000, 1000000), 'arc'+prefix, round(1+.88*math.cos(phase*gain+c), 5)])
    return out


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'p03'))
    import reference
    root = Path(sys.argv[sys.argv.index('--')+1])
    dest = root/'Scratch/YA-001/v009/ASR/P03/Compiler/H01'
    f = dest/'lock.json'
    key = reference.digest(f)
    lock = json.loads(f.read_text())
    assert lock['top'] and reference.digest(Path(__file__)) == lock['code']['arcs_h.py']
    seeds = [secrets.randbits(63) for _ in FREQUENCIES]
    assert len(set(seeds)) == 3
    reference.save(dest/'Blind03H_bind.json', dict(lock=key, seeds=seeds))
    reference.schedule = lambda mode: sum([make(seed, s) for seed, s in zip(seeds, FREQUENCIES)], [])
    reference.main(SimpleNamespace(studio=root, run='Blind03H', samples=128, mode='reference'))
    assert reference.digest(f) == key
