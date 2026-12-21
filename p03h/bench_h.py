"""Post-lock GPU sanity check only. Never used for policy selection or scoring."""
from common_h import *

if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    lock = read(H/'lock.json')
    subset = list(dict.fromkeys(lock['winners'][w] for w in ('manual','legacyG','fixed','robust','deploy')))
    assert pins(subset) == {n:lock['programs'][n] for n in subset}
    assert not (H/'recheck.json').exists()
    r = {}
    for n in subset:
        r[n] = bench(n)
        print(n, r[n]['times'], flush=True)
    store(H/'recheck.json', dict(lock=digest(H/'lock.json'), programs=r))
