"""Change the distribution of existing calibration rows without changing any renderer parameter."""
from physics import np, pieces, groups, Path, argparse, json

def run(root):
    o,_,loss=pieces(root)
    idx=groups(root,o)
    weights={}
    for name,keys in [('angle',['left','front','right']),('viseme',list('maiouf')),('lamp',['key','no_key'])]:
        w=np.zeros(len(o))
        for key in keys:w[idx[key]]=1/(len(keys)*len(idx[key]))
        if not (np.all(w>0) and np.isclose(w.sum(),1)):raise ValueError(name)
        weights[name]=w
    scores={}
    for k,w in weights.items():
        def obj(a):return float(loss(a)@w)
        best=min(np.linspace(0,8,33),key=obj)
        lo,hi=max(0,best-.25),min(8,best+.25)
        for _ in range(33):
            u,v=lo+(hi-lo)/3,hi-(hi-lo)/3
            if obj(u)<obj(v):hi=v
            else:lo=u
        x=min([lo,hi,best],key=obj)
        scores[k]=dict(alpha=x,loss=obj(x),base=obj(2))
    with (root/'G01/Physics/balanced.json').open('x') as f:
        json.dump(scores,f,indent=2,allow_nan=False)
    print(scores)

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('root',type=Path)
    run(a.parse_args().root)
