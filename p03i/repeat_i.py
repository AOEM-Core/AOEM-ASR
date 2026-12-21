"""One independent four-phase replication. No refit or adaptation to primary results."""
import sys
import json
from pathlib import Path
import secrets
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from design_i import track

LETTERS = 'efgh'
RUN = 'Rapid03I'


def jobs(seeds):
    assert len(seeds)==len(set(seeds))==4
    return sum([track(k,s,(3,4)) for k,s in zip(LETTERS,seeds)],[])


def main():
    sys.path.insert(0,str(HERE.parent/'p03'))
    import reference
    studio = Path(sys.argv[sys.argv.index('--')+1])
    root = studio/'Scratch/YA-001/v009/ASR/P03'
    folder = root/'Compiler/I01'
    assert not (root/RUN).exists()
    lock = json.loads((folder/'lock.json').read_text())
    public = json.loads((HERE.parent/'reports/P03I-groups.json').read_text())
    assert public['lock']==reference.digest(folder/'lock.json')
    primary = root/'Show03I/scores.json'
    assert public['lock']==json.loads(primary.read_text())['lock']
    for k,h in lock['code'].items():
        assert reference.digest(HERE/k)==h
    scripts = {k:reference.digest(HERE/k) for k in ('repeat_i.py','score_repeat.py','replication.py')}
    seeds = [secrets.randbits(63) for _ in LETTERS]
    items = jobs(seeds)
    reference.save(folder/(RUN+'_bind.json'),dict(lock=public['lock'], seeds=seeds, code=scripts,
                                                  primary=reference.digest(primary)))
    reference.schedule = lambda mode: items
    reference.main(SimpleNamespace(studio=studio,run=RUN,samples=128,mode='reference'))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    main()
