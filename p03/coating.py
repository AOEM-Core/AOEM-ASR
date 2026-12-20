"""Material calibration only. Do not mix these references with holdout."""
from pathlib import Path
import sys,math,argparse
sys.path.insert(0,str(Path(__file__).resolve().parent))
import reference

def tests(_):
    out=[]
    for i in (12,16,17):
        for v in (-30,30):
            out.append((f'side{i}_{v}',i,i,0.,v,0,33000+len(out),'side',1.))
    for i in range(13,18):
        for q in (1,4,8,32):
            out.append((f'gap{i}_{q}',12,i,q/64,0,0,33000+len(out),'gap',1.))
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
