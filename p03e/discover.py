"""No optical expressions, APFL chains or previous candidate scores are inputs to this search."""
import numpy as np, itertools,json,sys
from pathlib import Path
def field(o,key):
    a,b,c,r,unit,sign=key
    lamps=o[:,6:18].reshape(-1,3,4)
    v=[o[:,None,:3],o[:,None,3:6],lamps[:,:,:3]]
    w=v[b]+r*v[c]
    if unit:w=w/np.maximum(1e-6,np.linalg.norm(w,axis=-1,keepdims=True))
    return np.clip(sign*np.sum(v[a]*w,axis=-1),0,1)
def transform(h,p,f):
    if f=='rational':return 1/(1+p*(1-h))
    if f=='exp':return np.exp(p*(h-1))
    return h**p
def search(o):
    o=o[::12]
    y=o[:,18:]
    weights=1+3*(y.mean(1)>np.quantile(y.mean(1),.90))
    E=o[:,9:18:4]
    def score(X):
        G=X.T@(weights[:,None]*X)/len(X)+np.eye(X.shape[1])*.0001
        C=X.T@(weights[:,None]*y)/len(X)
        w=np.maximum(0,np.linalg.solve(G,C))
        return float(np.sum(w*(G@w-2*C)))
    fields={}
    for a,b,c in itertools.permutations(range(3)):
        for r,u,s in itertools.product([0,1,-1,2,-2],[False,True],[1,-1]):
            if r==0 and u:continue
            if r==1 and b>c:continue
            k=(a,b,c,r,u,s)
            fields[k]=field(o,k)
    recipes={}
    for f,grid in [('dyadic',[1,2,4,8,16]),('extended',[1,2,4,8,16,32,64]),('multiply',range(1,33)),('continuous',np.geomspace(1,64,14)),('rational',np.geomspace(.25,128,14)),('exp',np.geomspace(1,64,14))]:
        X=np.ones((len(y),1));ops=[];calls=0
        for step in range(2):
            def trial(key,p):
                nonlocal calls
                calls+=1
                col=(E*transform(fields[key],p,f)).sum(1)
                return score(np.column_stack((X,col))),key,float(p)
            best=min(trial(k,p) for k in fields for p in grid)
            if f in ['continuous','rational','exp']:
                lo,hi=max(grid[0],best[2]*.6),min(grid[-1],best[2]*1.6)
                for _ in range(16):
                    left=trial(best[1],(2*lo+hi)/3);right=trial(best[1],(lo+2*hi)/3)
                    if left[0]<right[0]:hi=right[2]
                    else:lo=left[2]
                    best=min(best,left,right)
            val,k,p=best
            ops.append([k,p,f])
            X=np.column_stack((X,(E*transform(fields[k],p,f)).sum(1)))
        recipes[f]=dict(ops=ops,proxy=val,calls=calls)
        print(f,ops,flush=True)
    return recipes
if __name__=='__main__':
    root=Path(sys.argv[1])
    result=search(np.load(root/'D01/obs.npz')['obs'])
    with (root/'E01/recipes.json').open('x') as fp:json.dump(result,fp,indent=2)
