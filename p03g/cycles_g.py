"""Extra tests. Run separately with the final parameters and binaries already frozen."""
from pathlib import Path
import sys,math,argparse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p03'))
import reference,random,secrets,json

def tests(_):
    if args.run=='Design03G':return json.loads(args.lock.read_text())['jobs']
    out=[]
    rng=random.Random(seed)
    offset=rng.uniform(.15,.85)
    shift=rng.uniform(0,math.pi)
    for q in range(24):
        i=12+q//4
        a=math.pi*(q+offset)/12
        out.append((f'g{q:02}',i,12+(i-11)%6,(q%4+offset)/4,round(28*math.sin(a+shift),5),
                    round(104*math.cos(a*2-shift),5),rng.randrange(20000,1000000),'arc',round(1+.88*math.cos(3*a+shift),5)))
    return out
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    parser=argparse.ArgumentParser()
    parser.add_argument('--studio',type=Path,required=True)
    parser.add_argument('--run',required=True)
    parser.add_argument('--samples',type=int,default=128)
    parser.add_argument('--lock',type=Path,required=True)
    parser.add_argument('--seed',type=int)
    parser.set_defaults(mode='reference')
    reference.schedule=tests
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:])
    key=reference.digest(args.lock)
    assert json.loads(args.lock.read_text())['jobs' if args.run=='Design03G' else 'top']
    seed=args.seed if args.seed is not None else secrets.randbits(63)
    reference.save(args.lock.parent/(args.run+'_bind.json'),dict(lock=key,seed=seed,script=reference.digest(Path(__file__))))
    reference.main(args)
    assert reference.digest(args.lock)==key
