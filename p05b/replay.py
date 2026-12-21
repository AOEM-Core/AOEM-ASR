"""Public frame summaries. No model access."""
from pathlib import Path
import json,statistics
d=json.loads((Path(__file__).resolve().parents[1]/'reports/P05B.json').read_text())
frames=d['rows']
assert len(frames)==27 and len(d['noise'])==5
for k in [*frames[0],'noise']:
    rows=[r[k] for r in frames] if k!='noise' else d['noise']
    mean=lambda field:statistics.mean(row[field] for row in rows if field in row)
    print(k,*[round(mean(field),6) for field in ['face','eyes','skin','lips','chin','lower','edge','bias']])
    if k!='noise':
        print('td, holes, IoU, half blink',round(mean('td'),6),sum(r['holes'] for r in rows),
              round(mean('iou'),6),round((rows[13]['eyes']+rows[15]['eyes'])/2,6))
print('resident',sum(d['allocation'][:3]))
