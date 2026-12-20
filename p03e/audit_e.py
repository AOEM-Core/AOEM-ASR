from variants import *
def check():
    lock=read(E/'lock.json')
    assert digest(E/'lock.json')==read(E/'Blind03E_bind.json')['lock']
    assert (E/'lock.json').stat().st_mtime_ns<(p3/'Blind03E/plan.json').stat().st_mtime_ns
    assert read(p3/'Blind03E/plan.json')['source_sha256']==read(p3/'Fit02/fit.json')['source']
    assert read(E/'History/provenance.json')['bank']==360
    design=read(E/'design.json')
    rng=np.random.default_rng(73268)
    for i,row in enumerate(design['poses']):
        assert np.allclose(row[3-1:],rng.uniform([.05,-29,-150,.15],[.95,29,150,1.95]))
    assert [i*12+int(rng.integers(12)) for i in range(6)]==design['random']
    assert (np.arange(6)*12+np.argmax(np.reshape(design['info'],(6,12)),1)).tolist()==design['active']
    assert design['jobs']==read(p3/'Design03E/plan.json')['tasks']
    rule=read(E/'rule.json')
    assert np.isclose(sum(rule['weights']),1)
    def dev(n,arm):
        r=read(E/(n+'.json'))
        v=np.array(r['original']['mae'])
        if arm!='original':v=.5*(v+r[arm]['mae'])
        return np.r_[v,r['original']['motion'][:4],r['gpu']]
    for arm,order in lock['rank'].items():
        for score,n in order:assert np.isclose((dev(n,arm)/dev('p03',arm))@rule['weights'],score)
    summary=read(p3/'Show03E/scores.json')
    def vector(r):return np.r_[r['mae'],r['motion'][:4],r['gpu']]
    for n,r in summary['results'].items():
        a=read(E/('blind_'+n+'.json'))
        assert len(a['rows'])==24 and len(a['seq'])==23
        assert np.allclose(np.mean(a['rows'],0)[:2],r['mae'])
        assert np.allclose(np.mean(a['seq'],0),r['motion'])
        assert np.isclose((vector(r)/vector(summary['results']['p03']))@rule['weights'],r['score'])
        print(n,*(round(float(q),7) for q in vector(r)),round(r['score'],5),read(E/(n+'.json'))['bytes'])
    log=read(E/'reload.json')
    assert log['diagnostic']==read(E/'Candidate/manifest.json')['checks']['0']
    assert log['readbacks']==0 and log['control_B']==64 and log['samples']==1110
    print('verified',summary['arms'])
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    check()
