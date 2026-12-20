from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p03f'))
from common_f import *
from structure import risk
G=x/'G01'
variants.E=match_d.D=G
HERE=Path(__file__).resolve().parent
SEEDS=[101937,349918,615903]
arms=[a+str(k) for k in range(len(SEEDS)) for a in ['active','random']]
pool=['p03','exp','rational','field1','field4','field8','continuous','multiply']
