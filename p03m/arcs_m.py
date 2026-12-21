"""Four matched pairs. Only angular and intensity frequencies differ within a pair."""
import sys, random, math, json
from pathlib import Path
from types import SimpleNamespace
HERE=Path(__file__).resolve().parent


def plan(seeds):
    assert len(set(seeds))==len(seeds)==4
    rows=[]
    for i in range(8):
        rng=random.Random(seeds[i//2])
        u=rng.uniform(.08,.92)
        a,b,c=[rng.uniform(0,math.tau) for _ in range(3)]
        rate=2+i%2
        for q in range(16):
            j=((2,5,0,4)[i//2]+q//4)%6
            t=math.tau*(q+u)/24
            rows.append([f'm{i}{q:02}',12+j,12+(j+1)%6,(q%4+u)/4,
                         round(28*math.sin(t+a),6),round(109*math.cos(rate*t+b),6),
                         rng.randrange(30000,1000000),f'm{i}',round(1+.82*math.cos((rate+1)*t+c),6)])
    return rows


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    sys.path.insert(0,str(HERE.parent/'p03'))
    import reference
    root=Path(sys.argv[sys.argv.index('--')+1])
    folder=root/'Scratch/YA-001/v009/ASR/P03/Compiler/M01'
    ref=HERE.parent/'reports/P03M-before.json'
    choices=json.loads(ref.read_text('utf8'))
    for k,h in choices['code'].items():
        assert reference.digest(HERE/k)==h
    assert reference.digest(folder/'decision.json')==choices['decision']
    assert reference.digest(folder/'controls.json')==choices['controls']
    jobs=plan(choices['seeds'])
    assert jobs==json.loads((folder/'controls.json').read_text('utf8'))['jobs']
    reference.save(folder/'blind_bind.json',dict(decision=choices['decision'],public=reference.digest(ref)))
    reference.schedule=lambda mode:jobs
    reference.main(SimpleNamespace(studio=root,run='Blind03M',samples=128,mode='reference'))
