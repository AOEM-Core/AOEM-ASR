"""Fresh schedules. Two medium segments, six fast segments and eight independent phases."""
import sys,json,random,math
from pathlib import Path
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent


def plan(seeds):
    if len(seeds)!=8 or len(set(seeds))!=8:
        raise ValueError('need eight unique seeds')
    rows=[]
    for i,seed in enumerate(seeds):
        rng=random.Random(seed)
        u=rng.uniform(.08,.92)
        a,b,c=[rng.uniform(0,math.tau) for _ in range(3)]
        lamp,key=(2,3) if i in (0,4) else (3,4)
        start=(2,0,4,1,5,3,0,3)[i]
        for q in range(16):
            j=(start+q//4)%6
            t=math.tau*(q+u)/24
            rows.append([f'k{i}{q:02}',12+j,12+(j+1)%6,(q%4+u)/4,
                         round(28*math.sin(t+a),6),round(116*math.cos(lamp*t+b),6),
                         rng.randrange(30000,1000000),f'k{i}',round(1+.88*math.cos(key*t+c),6)])
    return rows


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    sys.path.insert(0,str(HERE.parent/'p03'))
    import reference
    root=Path(sys.argv[sys.argv.index('--')+1])
    folder=root/'Scratch/YA-001/v009/ASR/P03/Compiler/K01'
    def read(name):
        return json.loads((folder/(name+'.json')).read_text('utf8'))
    lock=read('lock')
    choices=read('decision')
    control=read('controls')
    assert reference.digest(folder/'lock.json')==control['lock']==choices['lock']
    assert reference.digest(folder/'controls.json')==choices['controls']
    assert len(choices['picks'])==8 and control['jobs']==plan(control['seeds'])
    for path,entries in [(HERE,lock['code']),(folder,lock['files'])]:
        for k,h in entries.items():
            assert reference.digest(path/k)==h,k
    reference.save(folder/'blind_bind.json',dict(decision=reference.digest(folder/'decision.json')))
    reference.schedule=lambda mode:control['jobs']
    reference.main(SimpleNamespace(studio=root,run='Blind03K',samples=128,mode='reference'))
