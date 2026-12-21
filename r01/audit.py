"""Offline resident-layout checks and P06E precision study. No asset export."""
from pathlib import Path
import sys,json
import numpy as np

def require(value):
    if not value:raise ValueError('invalid scene layout or nonfinite numeric result')

def audit(path):
    h=list(map(int,np.fromfile(path,'<u4',64)))
    require(len(h)==64 and h[0]==0x31525341 and h[62]==path.stat().st_size)
    m,l,c=h[1:4]
    words=np.memmap(path,'<f4',mode='r',offset=256)
    data=words[:h[61]*4].reshape(-1,4)
    indices=words[h[61]*4:].view('<u4')
    require(sum(h[4:10])==len(indices))
    offsets=[*h[16:60],h[15],h[60],h[61]]
    require(offsets==sorted(offsets) and h[16]==0 and h[17]==1028)
    require(h[18]-h[17]==m and h[19]-h[18]==438)
    require(np.all(np.diff(h[20:48])==m+l) and np.all(np.diff(h[47:55])==c))
    require(h[55]-h[54]==49**3 and np.all(np.diff(h[55:60]+[h[15]])==1920*1080//4))
    require((h[63] or h[60])-h[15]==2048**2//4 and h[61]-h[60]==1920*1080)
    banks=np.split(indices,np.cumsum(h[4:9]))
    for bank,lo,hi in zip(banks,[0]*4+[m,m+2*l],[m]*4+[m+2*l,m+2*l+2*c]):
        require(len(bank)%3==0 and bank.min()>=lo and bank.max()<hi)
    def curves(offsets,count):
        codes=None
        for at in offsets:
            a=data[at:at+count]
            require(np.isfinite(a).all())
            flags=a[:,3].astype(int)
            if codes is None:codes=flags
            require(np.array_equal(flags,codes))
            require(flags[0]&1==0 and flags[-1]&2==0 and np.array_equal(flags[:-1]&2,(flags[1:]&1)*2))
        return int(np.sum((codes&1)==0))
    brow_lash=curves([q+m for q in h[20:47]],l)
    strands=curves(h[47:54],c)
    missing=[]
    for k,q in enumerate(h[20:47]):
        a=data[q:q+m,:3]
        require(np.isfinite(a).all())
        index=2 if k==20 else 3 if k==22 else (h[14]>>k)&1
        missing.append(int(np.count_nonzero(np.all(a==0,axis=1)[banks[index]])))
    sizes={'header':256,'geometry_and_brow_lash':(m+l)*27*16,'scalp':c*7*16,
           'material_and_tables':h[20]*16,'display_lut':49**3*16,
           'reference':1920*1080*4*5,'cloth':2048**2*4,'shared_scratch':1920*1080*16,'indices':indices.nbytes}
    if h[63]:
        first,count,num,entries=map(int,data[h[63]])
        require(first+count<=m and count>0 and num==27)
        require(entries in (0,c) and h[60]-h[63]==1+num*count+(entries+3)//4)
        require((data[h[17]+first:h[17]+first+count,3]==8).all())
        require(np.isfinite(data[h[63]+1:h[63]+1+num*count,:3]).all())
        sizes['hair_optics']=(entries+3)//4*16
        sizes['cornea']=(1+num*count)*16
    require(sum(sizes.values())==h[62])
    skin=np.count_nonzero(data[h[17]:h[18],3].astype(int)==1)
    require(skin==4*(h[20]-h[19])-1)
    r=data[h[19]:h[20]].ravel()[:skin]
    require(np.isfinite(r).all() and r.min()>=.3 and r.max()<=.95)
    return dict(bytes=sizes,scalp_curves=strands,brow_lash_curves=brow_lash,missing_references=missing,precision=precision(r))

def precision(r):
    # Full angle grid at observed roughness quantiles, plus independent grazing/peak stress.
    model=json.loads((Path(__file__).resolve().parents[1]/'reports/P06E-formula.json').read_text())['numeric']
    x=np.unique(np.r_[np.quantile(r,np.linspace(0,1,257)),.3,.95]).astype('f')[:,None]
    u=np.unique(np.r_[np.linspace(0,1,2049),1.-np.logspace(-7,-2,257)]).astype('f')[None,:]
    a=x.astype(float)**4
    v=u.astype(float)**2
    truth=a/(np.pi*(1-v+a*v)**2)
    def summary(pred):
        rel=np.abs(pred/truth-1)
        require(np.isfinite(rel).all())
        return dict(p99=float(np.percentile(rel,99)),maximum=float(rel.max()))
    z=np.zeros_like(truth,dtype='f')
    for (i,j),value in zip(model['terms'],model['coeff']):
        term=np.float32(value)
        for arg,p in [(x,i),(u,j)]:
            if p:term=term*arg**p if p>0 else term/(arg**(-p))
        z+=term
    def conditioned(r):
        r2=r*r
        b=(1-u)*(1+u)+(r2*u)**2
        return (r2/b)**2/np.float32(np.pi)
    return dict(samples=truth.size,observed_range=[float(r.min()),float(r.max())],
                current=summary(1/(z*z)),factored=summary(conditioned(x)),
                half_storage=summary(conditioned(x.astype('e').astype('f'))))

if __name__=='__main__':
    print(json.dumps(audit(Path(sys.argv[1])),indent=2))
