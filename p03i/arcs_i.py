"""Two independent random phases. Each is sampled at two speeds after lock."""
import json
from pathlib import Path
import secrets
import sys
from types import SimpleNamespace
from design_i import track


def schedule(seeds):
    if len(set(seeds)) != 2 or len(seeds) != 2:
        raise ValueError('two different phase seeds required')
    return sum([track(s, seeds[i//2], [(2,3),(3,4)][i%2])
                for i,s in enumerate('abcd')], [])


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'p03'))
    import reference
    root = Path(sys.argv[sys.argv.index('--')+1])
    dest = root/'Scratch/YA-001/v009/ASR/P03/Compiler/I01'
    f = dest/'lock.json'
    key = reference.digest(f)
    lock = json.loads(f.read_text())
    assert lock['policy']['automatic'] and lock['policy']['deploy']
    for k,h in lock['code'].items():
        assert reference.digest(Path(__file__).parent/k) == h, k
    seeds = [secrets.randbits(63) for _ in range(2)]
    jobs = schedule(seeds)
    reference.save(dest/'Blind03I_bind.json', dict(lock=key, seeds=seeds))
    reference.schedule = lambda mode: jobs
    reference.main(SimpleNamespace(studio=root, run='Blind03I', samples=128, mode='reference'))
    assert reference.digest(f) == key
