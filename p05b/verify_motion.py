"""New references for post-blind blink engineering verification only."""
import sys,runpy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import motion

def probes(mode):
    return [(f'v{i}',12,11,t,y,l,80069+i,'check',g)
            for i,(t,y,l,g) in enumerate([(.18,8.,27.,.86),(.38,3.,22.,.83),
                (.57,-3.,16.,.89),(.68,-6.,7.,.93),(.86,-9.,-2.,1.12)])]

if __name__=='__main__':
    motion.schedule=probes
    runpy.run_path(str(Path(__file__).with_name('capture.py')),run_name='__main__')
