"""Locked additional test, chosen before observing results for six-anchor residuals."""
import sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import importlib.util,argparse,math
spec=importlib.util.spec_from_file_location('asr_cycles',Path(__file__).with_name('cycles.py'))
cycles=importlib.util.module_from_spec(spec)
spec.loader.exec_module(cycles)
def subframes(mode):
    out=[]
    for i in range(12,18):
        out.append((f'blind{i}',i,i,0,-17,36,14600+i,'newpose'))
        out.append((f'cross{i}',i,12+(i-11)%6,.4375,19,-51,14800+i,'moving'))
    return out
cycles.schedule=subframes
p=argparse.ArgumentParser()
p.add_argument('--studio',type=Path,required=True)
p.add_argument('--run',required=True)
p.add_argument('--mode')
p.add_argument('--samples',type=int,required=True)
cycles.main(p.parse_args(sys.argv[sys.argv.index('--')+1:]))
