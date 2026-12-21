"""Independent arithmetic checks, with a historical leave-one-out rejection diagnostic."""
import sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from policy import report,features,np,truth,support,parts,ARMS,ZONES
from replay import scores_for
from arcs import plan


def cost(d,held=None):
    old=report('K-groups')
    tr=old['training']
    dev=[r['probe'][i:i+16] for _,_,r,i in support(tr['tracks'])]
    test=[r['probe'] for r in old['probes']+d['probes']]
    x=np.array([features(p,s) for p,s in zip(dev+test,d['dev']+d['cal']+d['soft'],strict=True)])
    x=(x-x[:40].mean(0))/np.maximum(1.e-8,x[:40].std(0))
    cal=x[40:48]
    errors=np.array(d['policy']['residuals'])
    delta=np.array([parts(r).sum() for r in report('K-held')])
    estimates=list(delta-errors)+[p['gap'] for p in d['policy']['rows']]
    for group in range(2):
        if group and held is None:
            break
        actual=delta if not group else np.array([parts(r).sum() for r in held])
        raw=[]; final=[]; refused=[]
        for i in range(8):
            q=x[40+8*group+i]
            select=np.ones(8,bool)
            if not group:
                select[i]=False
            r=min(math.dist(q,v) for v in x[:40])/math.sqrt(len(q))
            weights=np.array([math.exp(-math.dist(q,v)**2/(2*len(q))) for v in cal[select]])
            w=(weights/weights.sum()+r/select.sum())/(1+r)
            pred=estimates[i+8*group]
            # Positive stay-minus-switch advantage iff corrected expected gap is negative.
            move=pred<0 and pred+w@errors[select]<0
            if group:
                record=d['policy']['rows'][i]
                assert math.isclose(record['radius'],r,abs_tol=1e-10)
                assert math.isclose(record['switch_loss']-record['stay_loss'],pred+w@errors[select],abs_tol=1e-10)
                assert move==(record['pick']=='field1')
            if pred<0 and not move:
                refused.append((i+1,float(actual[i]*100)))
            raw.append(max(0,actual[i] if pred<0 else -actual[i]))
            final.append(max(0,actual[i] if move else -actual[i]))
        print(('K LOO','L blind')[group],'raw and cost binary regret pp',100*np.mean(raw),100*np.mean(final),'vetoes',refused)


def audit(d,held):
    expected=scores_for(held)
    weights=[22,26,21,7,8,6,10]
    names=report('K-groups')['training']['names']
    for i,h in enumerate(held):
        base=h['values']['p03']
        for j,n in enumerate(names):
            value=math.fsum(a*b/c for a,b,c in zip(weights,h['values'][n],base,strict=True))/100
            assert math.isclose(value,expected[i,j],abs_tol=1e-12)
    for label,picks in [('exp',['exp']*8),('speed',['exp','field1']*4),('main',d['picks'])]:
        diff=[100*(row[names.index(n)]-min(row)) for row,n in zip(expected,picks,strict=True)]
        print(label,'paired means',np.round(np.mean(np.reshape(diff,(4,2)),1),5))
    rows=d['policy']['rows']
    limit=max(d['policy']['domain'])
    far=np.array([p['radius']>limit for p in rows])
    delta=expected[:,3]-expected[:,1]
    ok=np.sign([p['gap'] for p in rows])==np.sign(delta)
    print('distance diagnostic',limit,'outside',sum(far),sum(far&ok),'inside',sum(~far),sum(~far&ok))
    for key,est in [('K',[p['parts'][5] for p in d['pred']]),('L',[p['coverage'] for p in rows])]:
        cover=np.array([parts(h)[5] for h in held])
        print(key,'coverage estimate vs actual pp',np.round(100*np.column_stack([est,cover]),4))
    for z in ZONES:
        old=report('K-transfer')[z]['64']
        new=report('L-transfer')[z]['64']
        assert all(a['dev']==b['dev'] for a,b in zip(old,new,strict=True))
        for i,(a,b) in enumerate(zip(old,new,strict=True)):
            pick=ARMS.index(d['transfer'][z][i])
            assert sum(a['tracks'][pick])<=min(map(sum,a['tracks']))+1e-10
            assert b['ns']==a['ns']
    print('104 scores / four transfer regions OK')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    d=report('L-before')
    jobs=plan(d['seeds'])
    assert len({tuple(j[1:6]) for j in jobs})==128
    for i in range(0,128,32):
        for a,b in zip(jobs[i:i+16],jobs[i+16:i+32],strict=True):
            assert a[1:5]==b[1:5] and a[6]==b[6]
            assert a[5]!=b[5] and a[8]!=b[8]
    if '--before' in sys.argv:
        cost(d)
    else:
        held=report('L-held')
        cost(d,held)
        audit(d,held)
