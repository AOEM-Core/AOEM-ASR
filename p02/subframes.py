"""Off-grid shapes with previously unused camera/light combinations."""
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
    for q in range(24):
        i=12+q//4
        a=(q+.25)*math.pi/12
        out.append((f'sub{q}',i,12+(i-11)%6,(q%4+.25)/4,round(26*math.sin(a),4),
                    round(53*math.cos(a)-10,4),11200+q,'moving'))
    return out
cycles.schedule=subframes
p=argparse.ArgumentParser()
p.add_argument('--studio',type=Path,required=True)
p.add_argument('--run',required=True)
p.add_argument('--mode')
p.add_argument('--samples',type=int,required=True)
cycles.main(p.parse_args(sys.argv[sys.argv.index('--')+1:]))
