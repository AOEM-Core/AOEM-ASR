"""Aggregate the two sealed batches, replay public vectors and enforce accounting."""
from pathlib import Path
import json,hashlib,statistics
from vectors import verify
from collections import Counter
root=Path(__file__).resolve().parents[1]/'reports'
def read(name):
    return json.loads((root/f'P06E-{name}.json').read_text())
def report():
    verify(read('vectors'))
    batches=[read('batch1'),read('batch2')]
    sha=hashlib.sha256((root/'P06E-formula.json').read_bytes()).hexdigest()
    assert all(b['formula_sha']==sha for b in batches)
    seen=set()
    groups={}
    for b in batches:
        for name,rows in dict(**b['transfer'],ggx=b['ggx']).items():
            for row in rows:
                assert row['seed'] not in seen
                seen.add(row['seed'])
                for mode,rec in row['arms'].items():
                    for limit in ['80','460']:
                        entry=rec[limit]
                        assert sum(entry['counts'].values())==entry['cost']<=int(limit)
            groups.setdefault(name,[]).extend(rows)
    summary={}
    for name,rows in groups.items():
        tab=summary[name]={}
        for mode in sorted(rows[0]['arms']):
            runs=[r['arms'][mode] for r in rows]
            first=[q['first_dev_cost'] for q in runs if q['first_dev_cost'] is not None]
            tab[mode]=dict(first_median=statistics.median(first) if first else None,first_hits=len(first))
            for b in ['80','460']:
                err=[q[b]['err'] for q in runs if q[b]['err'] is not None]
                tab[mode][b]=dict(passed=sum(q[b]['ok'] for q in runs),n=len(rows),
                    valid=len(err),median_error=statistics.median(err) if err else None,
                    ms=statistics.median(q[b]['ms'] for q in runs),
                    median_cost=statistics.median(q[b]['cost'] for q in runs))
    gpu=read('gpu')
    for k,v in gpu['draw'].items():
        assert len(v['times'])==4 and len(v['frames'])==7
        if k in ('strict','fit','push','precise0'):assert max(f['coverage'] for f in v['frames'])==0
    assert all(max(g['max_rel'] for g in s)<1e-4 for s in gpu['grid'].values())
    return summary
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    print(json.dumps(report(),indent=2))
