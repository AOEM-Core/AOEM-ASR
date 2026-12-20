"""Extra tests. Run separately with the final parameters and binaries already frozen."""
from pathlib import Path
import sys,math,argparse
sys.path.insert(0,str(Path(__file__).resolve().parent))
import reference

def tests(_):
    out=[]
    for q in range(12):
        out.append((f'azimuth{q:02}',13,13,0.,-18,15+q*30,32010+q,'azimuth',1.24))
    for q in range(24):
        i=12+q//4
        phase=(2*(q%4)+1)/8
        angle=q*math.pi/12
        out.append((f'check{q:02}',i,12+(i-11)%6,phase,round(30*math.cos(angle),5),
                    round(95*math.sin(angle+.21),5),32100+q,'stress',round(1+.86*math.cos(angle*2),5)))
    return out
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    parser=argparse.ArgumentParser()
    parser.add_argument('--studio',type=Path,required=True)
    parser.add_argument('--run',required=True)
    parser.add_argument('--samples',type=int,default=128)
    parser.set_defaults(mode='reference')
    reference.schedule=tests
    reference.main(parser.parse_args(sys.argv[sys.argv.index('--')+1:]))
