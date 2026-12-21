"""Offline multi-candidate ranking. No test labels."""
import sys,time,itertools
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p03l'))
from policy import np,report,truth,features,support,WEIGHTS
FIVE=['field1','exp','continuous','p03','field4']


def scores(records,names):
    a=np.array([[r['values'][n] for n in names] for r in records])
    return (a/a[:,:1])@WEIGHTS


def train():
    k=report('K-groups')
    l=report('L-before')
    tr=k['training']
    y,_,_,ph=truth(tr['tracks'],tr['cost'])
    xs=[features(t['probe'][q:q+16],a) for (_,_,t,q),a in zip(support(tr['tracks']),l['dev'],strict=True)]
    weights=[1/sum(ph==g) for g in ph]
    for prefix,r,s in [('K',k,l['cal']),('L',l,l['soft'])]:
        xs.extend(features(p['probe'],a) for p,a in zip(r['probes'],s,strict=True))
        y=np.vstack([y,scores(report(prefix+'-held'),tr['names'])])
        weights.extend([1 if prefix=='K' else .5]*8)
    return tr['names'],np.array(xs),y,np.array(weights)


def rank(data,queries,names):
    programs,x,y,w=data
    y=y[:,[programs.index(n) for n in names]]
    z=(queries[:,None]-x)/np.maximum(x.std(0),1e-7)
    dist=(z*z).mean(2)
    weight=np.exp(-.5*dist)*w
    weight/=weight.sum(1,keepdims=True)
    # One consistent conditional expected risk per candidate.
    risk=weight@y
    # Each pair uses a robust scale and its own local evidence.
    a,b=np.triu_indices(len(names),1)
    diff=y[:,a]-y[:,b]
    scale=np.maximum(np.median(abs(diff),axis=0),.002)
    votes=weight@np.tanh(diff/scale)
    result=[]
    for d,r,v in zip(dist,risk,votes):
        edges=np.zeros((len(names),len(names)),int)
        edges[a,b]=v<0
        edges[b,a]=v>0
        cycles=int(np.trace(edges@edges@edges)//3)
        order=np.lexsort((r,-edges.sum(1)))
        best=order[0]
        reject=bool(best!=r.argmin() or np.sqrt(d.min())>1.15)
        result.append(dict(risk=r.tolist(),votes=v.tolist(),cycles=cycles,
                           conflicts=int(sum(v*(r[a]-r[b])<0)),pair=names[best],
                           uniform=names[r.argmin()],reject=reject))
    return result


def infer(d):
    data=train()
    x=np.array([features(p['probe'],s) for p,s in zip(d['probes'],d['soft'],strict=True)])
    return {str(len(ns)):rank(data,x,ns) for ns in (FIVE,data[0])}
