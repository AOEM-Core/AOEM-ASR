"""Independent checks of all published segment results and the cost of rejecting a switch."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from replay_k import read,compare,matching
import numpy as np


def audit():
    d=read('P03K-groups')
    answers=read('P03K-held')
    r=compare(d['pred'],d['refs'],answers,d['probes'])
    names=d['training']['names']
    assert len(answers)==8
    y=[]
    for a in answers:
        assert len(a['signal'])==15 and np.isfinite(a['signal']).all()
        row=np.array([a['values'][n] for n in names])
        assert row.shape==(13,7) and np.isfinite(row).all() and (row>=0).all()
        np.testing.assert_array_equal(row[:,-1],d['training']['cost'])
        y.append((row/row[0])@np.array([22,26,21,7,8,6,10])/100)
    y=np.array(y)
    sign=np.sign(y[:,3]-y[:,1])
    for name,s in r['strategies'].items():
        target=np.array([names.index(k) for k in s['picks']])
        picked=y[np.arange(8),target]
        gap=picked-y.min(1)
        matching([s['avg'],s['fast'],s['worst']],[float(gap.mean()),float(np.delete(gap,[0,4]).mean()),float(gap.max())])
        assert s['good']==int((picked<y[:,1]).sum())
        assert s['bad']==int(((target!=1)&(picked>=y[:,1])).sum())
        if name in ('guard','pair','J'):
            diff=picked-y[:,1]
            omit=100*(diff.sum()-diff)/7
            print(name,'mean difference vs I (pp)',100*diff.mean(),'if omitting one blind segment',omit.min(),omit.max())
    assert r['pair']['pair']['hits']==int((sign==np.sign([p['gap'] for p in d['pred']])).sum())
    errors=[]
    for i,(a,p) in enumerate(zip(answers,d['pred'],strict=True)):
        true=np.array(a['signal'])
        predicted=np.array(p['trend'])
        for j in np.where(np.sign(true)!=np.sign(predicted))[0]:
            errors.append((i+1,int(j+2),float(true[j]),float(predicted[j])))
    assert len(errors)==120-r['trend']['learned']['hits']
    print('direction misses (segment, arriving frame, actual, estimated)',errors)
    for name in ('I','J','direct','guard'):
        truth={(i,k) for i in range(8) for j,k in enumerate(names) if j and y[i,j]>1.03}
        rows,key={'I':('refs','old_alert'),'J':('refs','j_alert'),
                  'guard':('pred','alerts'),'direct':('pred','uncalibrated')}[name]
        flagged={(i,k) for i,p in enumerate(d[rows]) for k in p[key]}
        assert r['alarms'][name]==dict(tp=len(truth&flagged),fp=len(flagged-truth),fn=len(truth-flagged),
                                     tn=96-len(truth|flagged))
    print('Verified',len(y)*len(names),'scores, 120 transitions and 96 alarm events per method')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    audit()
