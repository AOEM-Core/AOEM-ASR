"""Re-use frozen G programs, P03E scoring and AOEM/Vulkan runtime without retraining."""
from pathlib import Path
import sys
SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE.parent/'p03g'))
from common_g import *

H = x/'H01'
previous = read(G/'lock.json')
names = list(previous['programs'])


def verify(lock):
    for folder, key in [(SOURCE, 'code'), (H, 'files')]:
        for k, h in lock[key].items():
            assert digest(folder/k) == h, k
    assert pins(names) == lock['programs'] == previous['programs']


def validate_frames(root, jobs):
    assert read(root/'complete.json') == dict(source_unchanged=True, count=len(jobs))
    plan = read(root/'plan.json')
    assert jobs == plan['tasks'] and plan['samples'] == 128
    for name, *args in jobs:
        r = read(root/(name+'.json'))
        assert args == [r[k] for k in ('start','end','fraction','yaw','lighting','seed','split','gain')]
