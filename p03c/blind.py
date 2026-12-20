"""Post-lock evaluation. No calibration data or solver is used to make predictions."""
from tournament import *
from player import load
def run(group,trial,show):
    root=p3/group
    stage=x/'Select01'
    pool=x/'Pool01'
    out=checked_dir(x/trial)
    previews=checked_dir(p3/show)
    binding=read(stage/(group+'_bind.json'))
    key=binding['lock']
    assert digest(stage/'lock.json')==key and digest(src/'fresh.py')==binding['script']
    lock=read(stage/'lock.json')
    assert digest(stage/'rule.json')==lock['rule'] and digest(pool/'programs.json')==lock['programs']
    assert digest(src/'tournament.py')==read(stage/'rule.json')['source']
    packages={lock['top']:x/'Release01',lock['search']:x/'Release02'}
    plan=read(root/'plan.json')
    tests=[]
    tasks=[]
    for name,i,j,t,yaw,phi,seed,split,gain in plan['tasks']:
        meta=read(root/(name+'.json'))
        assert [name,i,j,t,yaw,phi,seed,split,gain]==[meta[k] for k in
              ['name','start','end','fraction','yaw','lighting','seed','split','gain']]
        row=dict(name=name,i=i,j=j,t=t,yaw=yaw,phi=phi,gain=gain,split=split,hash=meta['exr_sha256'])
        assert digest(studio/'Review/YA-001/Private/v009/ASR'/group/(name+'.png'))==meta['png_sha256']
        tasks.append(row)
        tests.append(inputs(root,row))
    assert len(tests)==30 and len(set(r['hash'] for r in tasks))==30
    assert not set(r['hash'] for r in tasks)&set(read(x/'Samples/inputs.json').values())
    bridge=p3/'VK02'
    scene=(x/'Base01/scene.bin').read_bytes()
    assert sha(scene)==lock['scene']
    summary={}
    for n in list(dict.fromkeys(lock['finalists']+['s6_soft','s7_soft','s1_hard'])):
        for aa in ([False,True] if n in packages else [False]):
            label=n+('_aa' if aa else '')
            if n in packages:
                structure=read(packages[n]/'structure.json')
                assert structure['lock']==key and structure['name']==n
                p=load(packages[n],aa)
            else:
                code=(pool/n/'vert.spv').read_bytes()
                assert sha(code)==lock['table'][n]['spv']
                p=Player(read(x/'Base01/controls.json'),scene,bridge/'draw.dll',code,(bridge/'frag.spv').read_bytes())
            with p:
                dest=checked_dir(out/label) if n in packages else None
                rows=compare(p,tests,dest)
                if dest:
                    for file in dest.glob('*.exr'):
                        file.rename(previews/(label+'_'+file.name))
            store(out/(label+'.json'),rows)
            metrics=avg(rows)
            summary[label]=dict(metrics=metrics,arc=avg(rows[:24]),shine=avg(rows[24:]),
                        quality=quality(metrics,summary['p03']['metrics']) if 'p03' in summary else None,
                        negative=sum(r['negative'] for r in rows),empty=sum(r['empty'] for r in rows))
            print(label,*(round(metrics[k],8) for k in WEIGHTS),summary[label]['negative'],summary[label]['empty'],flush=True)
    for row in summary.values():row['quality']=quality(row['metrics'],summary['p03']['metrics'])
    assert digest(stage/'lock.json')==key
    result=dict(summary=summary,lock=key,plan=digest(root/'plan.json'),tests=tasks,reference=group,show=show)
    store(out/'scores.json',result)
    store(previews/'scores.json',result)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    run(*sys.argv[1:])
