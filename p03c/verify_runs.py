"""Consistency checks on locked results. Never mutate the experiment."""
from tournament import *
from collections import Counter
from player import params
def verify():
    stage=x/'Select01'
    pool=x/'Pool01'
    lock=read(stage/'lock.json')
    rule=read(stage/'rule.json')
    assert digest(x/'graph.json')==digest(x/'replay_graph.json')
    assert lock['rule']==digest(stage/'rule.json')
    assert rule['source']==digest(src/'tournament.py')
    assert lock['programs']==rule['pool']==digest(pool/'programs.json')
    assert lock['scene']==digest(x/'Base01/scene.bin')
    meta=read(x/'Base01/controls.json')
    assert sum(meta['sizes'].values())==meta['upload']==(x/'Base01/scene.bin').stat().st_size
    for row in read(x/'Base01/dispatch.json'):
        assert row['prepare']['backend_requested']=='auto' and row['prepare']['device_uuid']==meta['uuid']
        for k in ('execute','repeat'):
            assert row[k]['plan_reused'] and row[k]['intermediate_host_transfer_bytes']==0
        assert row['release']['released']
    for f in ('programs.json','population.json','shortlist.json'):
        assert digest(pool/f)==digest(x/'Replay01'/f)
    pop=read(pool/'population.json')
    assert len(pop)==len(set(tuple(d['program']) for d in pop))
    for d in pop:
        a,b=map(set,[d['parent'],d['program']])
        if d['action']=='seed':continue
        assert {'add':(1,0),'delete':(0,1),'replace':(1,1)}[d['action']]==(len(b-a),len(a-b))
    assert set(lock['table'])==set(read(pool/'programs.json'))
    assert len({r['spv'] for r in lock['table'].values()})==len(lock['table'])
    ranked=[]
    for n,r in lock['table'].items():
        assert digest(pool/n/'vert.spv')==digest(x/'Replay01'/n/'vert.spv')==r['spv']
        trial=read(stage/(n+'.json'))
        assert [rr['name'] for rr in trial['rows']]==rule['test_names']
        assert avg(trial['rows'])==r['metrics']
        assert sum(rr['empty']+rr['negative'] for rr in trial['rows'])==r['rejects']
        assert all(len(t['raw'])==222 and t['readbacks']==0 and t['control_B']==64 for t in trial['runs'])
        assert statistics.median(t['p95'] for t in trial['runs'])==r['p95']
        q=quality(r['metrics'],lock['table']['p03']['metrics'])
        assert q+rule['timing_weight']*min(rule['p95_saturation'],r['p95']/lock['median_p95'])==r['objective']
        if not r['rejects']:ranked.append((r['objective'],n))
    assert min(ranked)[1]==lock['top']
    assert min(r for r in ranked if r[1].startswith('s'))[1]==lock['search']
    blind=read(x/'BlindScores01/scores.json')
    assert blind['lock']==digest(stage/'lock.json')==read(stage/'Blind03C_bind.json')['lock']
    assert blind['plan']==digest(p3/'Blind03C/plan.json')
    assert (stage/'lock.json').stat().st_mtime_ns<(p3/'Blind03C/plan.json').stat().st_mtime_ns
    assert len(blind['tests'])==30 and len(set(t['hash'] for t in blind['tests']))==30
    for folder in ['BlindScores01','Centroid01']:
        for n,r in read(x/folder/'scores.json')['summary'].items():
            rows=read(x/folder/(n+'.json'))
            assert [a['name'] for a in rows]==[t['name'] for t in blind['tests']]
            assert avg(rows)==r['metrics'] and sum(a['negative'] for a in rows)==r['negative']
    checks=0
    for group in ['Isolate01','Isolate02']:
        runs=read(x/group/'isolation.json')
        for t in runs:
            root=x/t['package']
            assert digest(root/'manifest.json')==t['manifest']
            manifest=read(root/'manifest.json')
            assert manifest['files']['scene.bin']==lock['scene']
            assert t['control_B']==64 and t['readbacks']==0 and t['samples']==1110
            assert t['diagnostic']==manifest['checks'][str(int(t['aa']))]
            assert len(t['diagnostic'])==7
            checks+=7
    assert checks==126
    for package in ['Release01','Release02','Release03']:
        root=x/package
        for f,v in read(root/'manifest.json')['files'].items():assert digest(root/f)==v
        assert read(root/'structure.json')['lock']==blind['lock']
        assert not any(f.suffix in {'.exr','.png','.npy','.npz','.blend'} for f in root.iterdir())
    for bad in [(11,13,.2,0,0,1),(12,13,2.,0,0,1),(12,13,.5,0,float('nan'),1),(12,13,.5,0,0,3)]:
        try:params(meta,*bad)
        except ValueError:continue
        raise AssertionError(bad)
    print('PASS',len(pop),Counter(v['action'] for v in pop),len(ranked),lock['top'],lock['search'],checks)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    verify()
