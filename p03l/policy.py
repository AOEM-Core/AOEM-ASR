"""Offline policy. No frame/asset dependencies."""
from pathlib import Path
import sys,json
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'p03k'))
from rank_k import truth,support,WEIGHTS
from transfer_public_k import ZONES,ARMS


def report(name):
    return json.loads((ROOT/'reports'/('P03'+name+'.json')).read_text('utf8'))


def speed(probe):
    a=np.arctan2(*np.array(probe)[:,:2].T)
    c=(a[:-2]+a[2:])@a[1:-1]/max(1e-9,2*(a[1:-1]@a[1:-1]))
    return float(np.arccos(np.clip(c,-1,1))*12/np.pi)


def features(probe,s):
    p=np.asarray(probe)
    return [speed(probe),*p[:,[0,1,2,3,21]].mean(0),*s,*np.subtract(s[7:],s[:7])]


def parts(row):
    v=row['values']
    return WEIGHTS*(np.subtract(v['field1'],v['exp']))/v['p03']


def predict(dev,cal,target):
    old=report('K-groups')
    data=old['training']
    tracks=data['tracks']
    _,terms,_,phases=truth(tracks,data['cost'])
    train=[r['probe'][i:i+16] for _,_,r,i in support(tracks)]
    cold=[v['probe'] for v in old['probes']]
    query=cold+[v['probe'] for v in target['probes']]
    X=np.array([features(p,s) for p,s in zip(train+query,dev+cal+target['soft'],strict=True)])
    n=len(train)
    X=(X-X[:n].mean(0))/np.maximum(1.e-8,X[:n].std(0))
    def distance(a,b):
        return np.mean((a[:,None]-b[None,:])**2,axis=2)
    gram=np.exp(-distance(X,X)/2)
    counts=np.array([(phases==g).sum() for g in phases])
    # Predict only the weighted hard coverage term from the developmental windows.
    cover=gram[n:,:n]@np.linalg.solve(gram[:n,:n]+.12*np.diag(counts),terms[:,5])
    preds=old['pred']+target['pred']
    gaps=np.array([p['gap']-p['parts'][5] for p in preds])+cover
    errors=np.array([parts(r).sum() for r in report('K-held')])-gaps[:8]
    # Absolute forecast error on a separate calibration split. Pool more when far.
    dist=distance(X[-8:],X[n:n+8])
    radius=np.sqrt(distance(X[-8:],X[:n]).min(1))
    rows=[]
    for i,d in enumerate(gaps[8:]):
        w=np.exp(-dist[i]/2)
        w=w/w.sum()
        pool=radius[i]/(1+radius[i])
        w=(1-pool)*w+pool/8
        outcomes=d+errors
        accept=w@np.maximum(outcomes,0)
        reject=w@np.maximum(-outcomes,0)
        rows.append(dict(gap=float(d),coverage=float(cover[i+8]),radius=float(radius[i]),
                         p_field=float(w@(outcomes<0)),switch_loss=float(accept),stay_loss=float(reject),
                         raw='field1' if d<0 else 'exp',
                         pick='field1' if d<0 and accept<reject else 'exp'))
    return dict(rows=rows,residuals=errors.tolist(),rates=[speed(p) for p in train],
                domain=[float(z) for z in np.sqrt(distance(X[n:n+8],X[:n]).min(1))])


def transfer(data):
    # K is now development. Choose the minimum observed risk including scratch.
    return {z:[ARMS[int(np.argmin(np.mean(r['tracks'],axis=1)))] for r in data[z]['64']]
            for z in ZONES}
