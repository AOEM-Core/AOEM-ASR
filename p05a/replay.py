"""Recompute the public regional and temporal means without private assets."""
import json
import statistics
from pathlib import Path

if not __debug__:
    raise RuntimeError('Run with assertions')

report=json.loads((Path(__file__).resolve().parents[1]/'reports/P05A.json').read_text('utf8'))
for label,d in report.items():
    assert len(d['frames'])==9 and len(d['timing'])==6
    print(label,'init',d['init_ms'],'resident',sum(d['allocations'][:3]))
    for mode,timing in d['timing'].items():
        frames=[r[mode] for r in d['frames']]
        assert all(r['interior_missing']==0 and r['iou']>.998 for r in frames)
        assert ['td' in r for r in frames]==[False]+[True]*8
        avg={k:round(statistics.mean(r[k] for r in frames if k in r),6) for k in frames[-1]}
        print(mode,*[round(v,5) for v in timing['cpu']+timing['gpu']],avg)
        if label=='depth' and mode!='full':
            assert frames==[r[mode] for r in report['first']['frames']]
