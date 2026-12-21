"""P03J schedules. Each segment is a separate 16-frame, pre-programmed control sequence."""
from pathlib import Path
from types import SimpleNamespace
import sys, random, math, json, secrets

HERE = Path(__file__).resolve().parent
DEV = (818352,749731,130512,372833)
STARTS = (1,3,5,2,0,4)


def plan(seeds, blind):
    count=6 if blind else 4
    if len(set(seeds))!=count or len(seeds)!=count:
        raise ValueError('unique phase seeds required')
    jobs=[]
    for i,seed in enumerate(seeds):
        rng=random.Random(seed)
        off=rng.uniform(.08,.92)
        a,b,c=[rng.uniform(0,math.tau) for _ in range(3)]
        # Two medium and four fast blind segments, one medium and three fast development.
        lamp,key=(2,3) if i%4==0 else (3,4)
        start=(STARTS[i]+int(not blind))%6
        ident=('b' if blind else 'd')+str(i)
        for q in range(16):
            j=(start+q//4)%6
            t=math.tau*(q+off)/24
            jobs.append([f'{ident}{q:02}',12+j,12+(j+1)%6,(q%4+off)/4,
                         round(28*math.sin(t+a),6),round(116*math.cos(lamp*t+b),6),
                         rng.randrange(30000,1000000),ident,round(1+.88*math.cos(key*t+c),6)])
    return jobs


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    sys.path.insert(0,str(HERE.parent/'p03'))
    import reference
    root=Path(sys.argv[sys.argv.index('--')+1])
    folder=root/'Scratch/YA-001/v009/ASR/P03/Compiler/J01'
    mode=sys.argv[sys.argv.index('--')+2]
    assert mode in ('dev','blind')
    blind=mode=='blind'
    name='Blind03J' if blind else 'Design03J'
    if blind:
        binding=json.loads((folder/'decision.json').read_text())
        assert reference.digest(folder/'lock.json')==binding['lock']
        assert reference.digest(folder/'controls.json')==binding['controls']
        locked=json.loads((folder/'lock.json').read_text())
        for k,h in locked['code'].items():
            assert reference.digest(HERE/k)==h
        for k,h in locked['files'].items():
            assert reference.digest(folder/k)==h
        jobs=json.loads((folder/'controls.json').read_text())['jobs']
        assert len(jobs)==96 and binding['picks']
        reference.save(folder/'blind_bind.json',dict(decision=reference.digest(folder/'decision.json')))
    else:
        jobs=plan(DEV,False)
        reference.save(folder/'dev_bind.json',dict(code=reference.digest(Path(__file__)),jobs=jobs))
    reference.schedule=lambda mode:jobs
    reference.main(SimpleNamespace(studio=root,run=name,samples=128,mode='reference'))
