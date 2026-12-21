"""Public replay. Compute decisions before reading any L labels."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from policy import report,transfer,truth,parts,predict,ARMS,ZONES,speed,support,np,WEIGHTS
from replay_k import matching,choose,forecast,baselines
from transfer_public_k import summary
from arcs import plan


def verify():
    d=report('L-before')
    tr=report('K-groups')['training']
    jobs=plan(d['seeds'])
    for a,b in zip(jobs[::32],jobs[16::32],strict=True):
        assert a[1:5]==b[1:5]
    for i,r in enumerate(d['probes']):
        p=np.array(r['probe'])
        ctrl=np.array([j[4:6]+[j[8]] for j in jobs[16*i:16*i+16]])
        np.testing.assert_allclose(np.arctan2(*p[:,:2].T),np.radians(ctrl[:,1]),atol=1.e-7)
        np.testing.assert_allclose(p[:,2],ctrl[:,2])
        np.testing.assert_allclose(p[:,3],np.sin(np.radians(ctrl[:,0])))
        assert abs(speed(p)-2-i%2)<1.e-5
    matching(forecast(tr,[dict(probe=r['probe']) for r in d['probes']],choose(tr)),d['pred'])
    matching(baselines(report('J-groups'),[r['x'] for r in d['probes']]),d['refs'])
    pred=predict(d['dev'],d['cal'],dict(probes=d['probes'],soft=d['soft'],pred=d['pred']))
    matching(pred,d['policy'])
    assert d['picks']==[p['pick'] for p in pred['rows']]
    assert d['transfer']==transfer(report('K-transfer'))
    print('preselection OK')
    return d


def history(d):
    tr=report('K-groups')['training']
    y,_,_,ph=truth(tr['tracks'],tr['cost'])
    fast=np.array(d['policy']['rates'])>2.5
    def stat(scores,f):
        diff=scores[:,3]-scores[:,1]
        r=100*(np.where(f,scores[:,3],scores[:,1])-scores.min(1))
        print('speed regret mean/max',r.mean(),r.max(),'field wins medium/fast',
              [(int((diff[m]<0).sum()),int(m.sum())) for m in (~f,f)])
    stat(y,fast)
    for key in sorted(set(ph)):
        m=ph==key
        if len(set(fast[m]))==2:
            print(key,'field-exp pp',*[round(100*np.mean(y[b,3]-y[b,1]),5) for b in (m&~fast,m&fast)])
    stat(scores_for(report('K-held')),np.array([speed(r['probe'])>2.5 for r in report('K-groups')['probes']]))


def scores_for(held):
    names=report('K-groups')['training']['names']
    a=np.array([[r['values'][n] for n in names] for r in held])
    assert a.shape==(8,13,7) and (a>=0).all() and (a[:,0]>0).all()
    return (a/a[:,0:1])@WEIGHTS


def results(d,held):
    y=scores_for(held)
    names=report('K-groups')['training']['names']
    delta=y[:,3]-y[:,1]
    actual=np.array([parts(r) for r in held])
    np.testing.assert_allclose(actual.sum(1),delta,atol=1e-14)
    fast=np.arange(8)%2==1
    k,l,refs=d['pred'],d['policy']['rows'],d['refs']
    def col(a,b):
        return [v[b] for v in a]
    picks={'I/exp':col(refs,'old'),'field':['field1']*8,'speed':['exp','field1']*4,
           'K':col(k,'raw'),'Kguard':col(k,'pick'),'L':col(l,'raw'),'Lcost':col(l,'pick')}
    assert picks['I/exp']==['exp']*8
    for name,row in picks.items():
        move=np.array(row)=='field1'
        regret=100*(np.where(move,y[:,3],y[:,1])-y.min(1))
        print(name,'mean/worst/fast/medium',np.round([regret.mean(),regret.max(),regret[fast].mean(),
              regret[~fast].mean()],5),'good/bad',sum(move&(delta<0)),sum(move&(delta>0)))
    for label,rows in [('K',k),('L',l)]:
        for j,est in enumerate([col(rows,'gap'),[p['parts'][5] if label=='K' else p['coverage'] for p in rows]]):
            v=(delta,actual[:,5])[j]
            print(label,('gap','cover')[j],sum(np.sign(est)==np.sign(v)),100*abs(est-v).mean())
    bad=y[:,1:]>1.03
    for name,rows,key in [('I',refs,'old_alert'),('J',refs,'j_alert'),('direct',k,'uncalibrated'),('margin',k,'alerts')]:
        alarm=np.array([[n in p[key] for n in names[1:]] for p in rows])
        tp,fp,fn=[int(m.sum()) for m in (alarm&bad,alarm&~bad,~alarm&bad)]
        print(name,tp,fp,fn,tp/max(1,tp+fn),tp/max(1,tp+fp),4*fn+fp)
    print('trend',np.sum(np.sign(col(k,'trend'))==np.sign(col(held,'signal'))))
    print('Brier',np.mean((np.asarray(col(l,'p_field'))-(delta<0))**2))
    segments=[]
    for i,p in enumerate(l):
        top=y[i].argmin()
        index=names.index(p['pick'])
        flags=set(k[i]['uncalibrated'])
        real={n for n,b in zip(names[1:],bad[i]) if b}
        regret=100*(y[i,index]-y[i,top])
        print(i+1, names[top],p['pick'],np.round([100*delta[i],100*p['gap'],regret,p['radius'],
              p['p_field'],100*p['switch_loss'],100*p['stay_loss']],4))
        segments.append(dict(raw=p['raw'],pick=p['pick'],reject=p['pick']!=p['raw'],pred=100*p['gap'],
                             actual=100*delta[i],regret=regret,scores=dict(zip(names,y[i])),winner=names[top],
                             fp=sorted(flags-real),fn=sorted(real-flags),truth=np.sign(held[i]['signal']).astype(int).tolist(),
                             direction=np.sign(k[i]['trend']).astype(int).tolist()))
    return segments


def regions(d):
    data=report('L-transfer')
    assert data['arms']==ARMS and data['format']=='asr.p03l.transfer/1'
    for z in ZONES:
        small=summary(data[z]['64'])
        scratch=summary(data[z]['324'])['a']
        mat=np.array([r['tracks'] for r in data[z]['64']])
        selected=mat[np.arange(6),[ARMS.index(n) for n in d['transfer'][z]]].mean(0)
        print(z,'A64/K/L/gain/wins',scratch.mean(),small['tracks'].mean(),selected.mean(),
              100*(1-selected.mean()/scratch.mean()),sum(selected<scratch))
        if z=='chin':
            print('lip-refitL',np.round(mat[0,1]-mat[0,3],7),'arm means',small['terms'])


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    d=verify()
    history(d)
    if '--before' not in sys.argv:
        results(d,report('L-held'))
        regions(d)
