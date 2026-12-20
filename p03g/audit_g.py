"""Replay the decision, scoring, and provenance checks without rendering or fitting."""
import json
from select_g import G,F,HERE,p3,read,digest,arms,panels,names,pins,np,SEEDS
from blind_g import validate
from metrics_g import score_trial,summary

def verify_design():
    d=read(G/'design.json')
    assert d['jobs']==read(p3/'Design03G/plan.json')['tasks']
    assert read(G/'Design03G_bind.json')['lock']==digest(G/'design.json')
    assert digest(HERE/'cycles_g.py')==read(G/'Design03G_bind.json')['script']
    assert d['programs']==read(F/'lock.json')['programs']
    for k,t in enumerate(d['trials']):
        assert t['seed']==SEEDS[k]
        assert t['active']==(np.arange(6)*8+np.argmax(np.reshape(t['info'],(6,8)),axis=1)).tolist()
        rng=np.random.default_rng(t['seed'])
        for _ in range(3):rng.permutation(6)
        for _ in range(6):
            rng.choice([-1,1],2)
            rng.uniform(.08,.92,8)
        assert t['random']==(np.arange(6)*8+rng.integers(8,size=6)).tolist()
        a,b=([j for j in d['jobs'] if j[7]==label+str(k)] for label in ['active','random'])
        assert len(a)==len(b)==12
        assert np.allclose(np.mean([[j[4],j[5],j[8]] for j in a],axis=0),[0,0,1])
        for p,q in zip(a,b):
            assert p[1:3]==q[1:3] and p[4:7]==q[4:7] and p[8]==q[8]
            for job,label in [(p,'active'),(q,'random')]:
                m=int(job[0].split('_')[-1])
                assert job[1:6]+[job[-1]]==t['pairs'][t[label][m//2]][m%2]
    print('Design matched',len(d['jobs']))

def check():
    verify_design()
    folder,jobs,lock=validate()
    assert read(G/'Nose/blind.json')['lock']==digest(G/'Nose/lock.json')
    assert digest(G/'Nose/lock.json')==lock['files']['Nose/lock.json']
    assert pins(names)==lock['programs']
    selection={n:read(G/(n+'.json')) for n in names}
    for n,r in selection.items():
        assert np.isclose(r['gpu'],np.median(r['times']))
        assert r['pin']==lock['programs'][n]
    # Persisted order pairs are JSON arrays, not Python tuples.
    repeat=json.loads(json.dumps(panels(selection),allow_nan=False))
    assert repeat==lock['rank']
    assert lock['top']==min((np.mean([repeat[a]['scores'][n]['pre'] for a in arms[::2]]),n) for n in names[1:])[1]
    stats=read(p3/'Show03G/scores.json')
    assert stats['lock']==digest(G/'lock.json')
    trials={}
    for k,s in enumerate('ghi'):
        batch={n:read(G/('blind_'+n+'.json'))[s] for n in names}
        for n,r in batch.items():
            assert len(r['rows'])==24 and len(r['seq'])==23
            assert r['gpu']==selection[n]['gpu']
            assert np.allclose(np.mean(r['rows'],axis=0)[:2],r['mae'])
            assert np.allclose(np.mean(r['seq'],axis=0),r['motion'])
        trials[s]=score_trial(batch,jobs[k*24:(k+1)*24],lock['rank'])
        assert trials[s]==stats['trials'][s]
    assert json.loads(json.dumps(summary(lock,trials),allow_nan=False))==stats['summary']
    c=G/'Candidate'
    log=read(G/'reload.json')
    manifest=read(c/'manifest.json')
    for f,h in manifest['files'].items():assert digest(c/f)==h
    assert log['diagnostic']==manifest['checks']['0']
    assert log['samples']==1110 and log['control_B']==64 and log['readbacks']==0
    assert read(c/'structure.json')['candidate']==lock['top']
    assert [digest(c/f) for f in ['scene.bin','vert.spv']]==lock['programs'][lock['top']]
    print('Verified',lock['top'],len(jobs),len(names),log['samples'])
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    check()
