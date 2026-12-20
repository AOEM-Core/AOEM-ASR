import sys
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'p03e'))
from score_e import *
import variants
OLD=E
F=x/'F01'
variants.E=match_d.D=F
W=np.array([.22,.26,.21,.07,.08,.06,.10])
def vec(r):return np.r_[r['mae'],r['motion'][:4],r['gpu']]
def pins(names):
    return {n:[sha(data(n)),digest(paths(n)/'vert.spv')] for n in names}
