from variants import *
import ctypes as C
from player import params
from calibrate import sample
rig=np.load(p2/'Rig02/rig.npy',mmap_mode='r')
rest=rig[0,:,:3]
ids=np.flatnonzero((abs(rest[:,0]-.5)<25)&(abs(rest[:,2]-746)<21)&(rest[:,1]<-62))
def frames(folder,names):
    out=[]
    for name in names:
        m=read(folder/(name+'.json'))
        path=folder/(name+'.exr')
        assert m['exr_sha256']==digest(path)
        A,_=layers(path)
        v=m['yaw']
        pose=[m[k] for k in ['start','end','fraction','yaw','lighting','gain']]
        pc,_=params(meta,*pose)
        a,b,mid=[round(pc[k]/meta['N']) for k in (4,5,3)]
        t=pc[7]
        p,q=rig[a,ids,:3],rig[b,ids,:3]
        xyz=p*(1-t)+q*t
        if mid>=0:xyz+=4*t*(1-t)*(rig[mid,ids,:3]-.5*(p+q))
        ref,ok=sample(A,xyz,v,1,np.dstack([spec(A),footprint(A)]))
        mask=ok&(ref[:,3]>.75)
        # Restrict to the same face surface in the Vulkan image as well.
        ray=camera(v)
        depth=(xyz-[.5,-87,746])@ray
        x0=319.5+8*(-ray[1]*(xyz[:,0]-.5)+ray[0]*(xyz[:,1]+87))
        y0=239.5-8*(xyz[:,2]-746)
        out.append((pose,ref[:,:3],mask,x0,y0,depth))
    return out
def evaluate(pl,ts,motion):
    pix=np.empty((480,640,4),'<f4')
    rows=[];seq=[];last=None
    for pose,y,ok,u,v,d in ts:
        pl.render(pose,mode=2,dst=pix.ctypes.data)
        face=pix[:,:,0]==1
        pl.render(pose,mode=3,dst=pix.ctypes.data)
        w=np.zeros(len(d));pred=np.zeros_like(y)
        for i,j in [(0,0),(1,0),(0,1),(1,1)]:
            a=(np.floor(u).astype(int)+i).clip(0,639)
            b=(np.floor(v).astype(int)+j).clip(0,479)
            z=(1-abs(a-u)).clip(0)*(1-abs(b-v)).clip(0)*face[b,a]*(abs(120-pix[b,a,3]-d)<.55)
            pred+=z[:,None]*pix[b,a,:3];w+=z
        pred/=np.maximum(1.e-9,w[:,None])
        mask=ok&(w>.15)
        assert mask.sum()>50 and np.isfinite(pred).all()
        hi=mask&(y.mean(1)>=np.percentile(y[mask].mean(1),90))
        rows.append([float(abs(pred[mask]-y[mask]).mean()),float(abs(pred[hi]-y[hi]).mean()),int(mask.sum())])
        if motion and last:
            prior,P,Y=last
            both=prior&mask
            assert both.sum()>40
            def stats(z):
                val=z[both].mean(1)
                bright=val>=np.quantile(val,.9)
                return np.average(rest[ids[both]][bright],axis=0,weights=val[bright]+1.e-9),np.quantile(val,.95),(val>.016).mean()
            def diff(z,a):
                c,s,f=stats(z);b,r,g=stats(a)
                return c-b,s-r,f-g
            dc,ds,df=diff(pred,P);tc,ts0,tf=diff(y,Y)
            seq.append([float(abs((pred-P-y+Y)[both]).mean()),float(np.linalg.norm(dc-tc)),float(abs(ds-ts0)),float(abs(df-tf)),int(both.sum()),int((prior^mask).sum())])
        last=(mask,pred,y)
    return dict(rows=rows,seq=seq,mae=np.mean(rows,0)[:2].tolist(),motion=np.mean(seq,0).tolist() if seq else [])
def bench(n):
    with player(n,True) as p:
        wall=[timing(p,444,74)['p95'] for _ in range(3)]
        assert p.copies==0
        q=p.lib.batch_ns;q.argtypes=[C.c_void_p,C.c_uint32]
        a=np.empty(p.count,'<f8')
        assert q(a.ctypes.data,p.count)==0 and np.all(a>0)
        times=np.quantile(a.reshape(3,-1)[:,74:]*1e-6,.95,axis=1,method='inverted_cdf')
    return dict(gpu=float(np.median(times)),times=times.tolist(),wall=wall,bytes=(paths(n)/'vert.spv').stat().st_size)
def run():
    methods=['dyadic','multiply','continuous','rational','exp','zonesLo','zonesHi','rankLo','rankHi']
    store(E/'rule.json',dict(weights=[.22,.26,.21,.07,.08,.06,.10],add=.5,methods=methods))
    assert read(E/'Design03E_bind.json')['lock']==digest(E/'design.json')
    sets={'original':frames(p3/'Light03',[f'flow{k:02}' for k in range(12)])}
    for arm in ['active','random']:sets[arm]=frames(p3/'Design03E',[arm+str(k) for k in range(6)])
    results={}
    for n in ['p03']+np.random.default_rng(456).permutation(methods).tolist():
        r=bench(n)
        with player(n) as pl:
            for k,items in sets.items():r[k]=evaluate(pl,items,k=='original')
        store(E/(n+'.json'),r)
        results[n]=r
        print(n,r['gpu'],r['original']['mae'],flush=True)
    def score(n,arm):
        def vector(r):
            base=np.array(r['original']['mae'])
            if arm!='original':base=.5*(base+np.array(r[arm]['mae']))
            return np.r_[base,r['original']['motion'][:4],r['gpu']]
        return float((vector(results[n])/vector(results['p03']))@read(E/'rule.json')['weights'])
    rank={}
    for arm in sets:
        rank[arm]=sorted([(score(n,arm),n) for n in methods])
    best=rank['active'][0][1]
    store(E/'lock.json',dict(top=best,rank=rank,rule=digest(E/'rule.json'),design=digest(E/'design.json'),
          source=digest(Path(__file__)),programs={n:[sha(data(n)),digest(paths(n)/'vert.spv')] for n in results}))
    print(rank)
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    run()
