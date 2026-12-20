from match_d import *
def run():
    root=p3/'Blind03D'
    out=checked_dir(p3/'Show03D')
    binding=read(D/'Blind03D_bind.json')
    assert digest(D/'lock.json')==binding['lock'] and binding['script']==digest(Path(__file__).with_name('fresh_d.py'))
    lock=read(D/'lock.json')
    plan=read(root/'plan.json')
    assert plan['source_sha256']==read(p3/'Fit02/fit.json')['source']
    assert len(plan['tasks'])==24
    labels=[r[0] for r in plan['tasks']]
    ts=tests(root,labels)
    assert len({digest(root/(n+'.exr')) for n in labels})==24
    refs=set(read(p3/'Fit02/fit.json')['calibration'].values())
    for a,t in zip(plan['tasks'],ts):
        assert a[1:6]+[a[-1]]==t['pose']
        assert digest(root/(a[0]+'.exr')) not in refs
    summary={}
    for label,path in [('P03',base),('P03C',x/'Release02'),('P03D',D/'Candidate')]:
        with load(path) as player:
            if label=='P03D':
                assert player.meta['scene_sha256']==lock['scene']==digest(path/'scene.bin')
                assert digest(path/'vert.spv')==lock['table'][lock['best']]['spv']
            tmp=checked_dir(D/('preview'+label))
            rr=assess(player,ts,tmp)
            for f in tmp.glob('*.exr'):f.rename(out/(label+f.name))
        store(D/('new'+label+'.json'),rr)
        summary[label]={k:v for k,v in rr.items() if k not in ('rows','delta')}
        print(label,summary[label],flush=True)
    assert digest(D/'lock.json')==binding['lock']
    store(out/'scores.json',dict(lock=binding['lock'],summary=summary))
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    run()
