"""Same proxy geometry and response as K, with local spatial statistics."""
from probes_k import XYZ, WET, VIEWS, LIGHT, RGB, SLOPE, BETA, np, params, meta


def frame(pose):
    pc,_=params(meta,*pose)
    a,b,m=[round(pc[i]/meta['N']) for i in (4,5,3)]
    u=pc[7]
    mesh=(1-u)*XYZ[a]+u*XYZ[b]
    if m>=0:
        mesh+=4*u*(1-u)*(XYZ[m]-.5*(XYZ[a]+XYZ[b]))
    y,l=np.radians(pose[3:5])
    view=np.array([np.sin(y),-np.cos(y),0.])
    gain=pose[5]
    p=mesh[:,:3]
    n=mesh[:,3:6]
    n=n/np.maximum(1e-10,np.linalg.norm(n,axis=1)[:,None])
    def blend(x):
        return (1-pose[2])*x[pose[0]-12]+pose[2]*x[pose[1]-12]
    wet=blend(WET)
    xy=np.floor(np.column_stack([p@[np.cos(y),np.sin(y),0],p[:,2]])*2).astype(int)
    xy-=xy.min(0)
    ix=xy[:,0]*(1+xy[:,1].max())+xy[:,1]
    depth=p@view
    front=np.full(ix.max()+1,-np.inf)
    np.maximum.at(front,ix,depth)
    use=(depth>=front[ix]-.55)&(n@view>.15)&(wet[:,3]>.75)
    n=n[use]
    assert len(n)>50
    side=np.clip(2*view[0],-1.,1.)
    r=blend(VIEWS)[use]
    residual=r[:,2]+r[:,:2]@np.maximum([-side,side],0.)
    def response(phi):
        c,s=np.cos(phi),np.sin(phi)
        light=LIGHT@np.array([[c,s,0],[-s,c,0],[0,0,1]])
        power=np.array([1.93*gain,.68,1.05])
        h=view+2*light
        h/=np.linalg.norm(h,axis=1)[:,None]
        a=np.exp(SLOPE[0]*(np.clip(n@h.T,0,1)-1))@power
        b=np.exp(SLOPE[1]*(np.clip(light@view-(n@view)[:,None],0,1)-1))@power
        z=wet[use,:3]*(RGB[0]+a[:,None]*RGB[1]+b[:,None]*RGB[2])
        z+=max(c,0.)**4/(1+abs(gain-1))*residual[:,None]
        val=np.maximum(z,0).mean(1)
        factor=np.clip(1+BETA*view[0]*s,.45,1.55)
        return val,factor,light[0]@view
    v,f,rel=response(l)
    pos=xy[use].astype(float)/2
    # Bound work for spatial derivatives. Nearest distinct projected bin.
    d=((pos[:64,None]-pos[None,:])**2).sum(2)
    d[d==0]=np.inf
    ix=d.argmin(1)
    features=[]
    for a in (v,v*f):
        soft=1/(1+np.exp(np.clip((.016-a)/.002,-50,50)))
        grad=abs(a[:len(ix)]-a[ix])/np.sqrt(d.min(1))
        features.append([soft.mean(),(abs(a-.016)<.002).mean(),grad.mean(),
                         *((soft@pos)/soft.sum()-pos.mean(0)),(a>.016).mean()])
    return features


def describe(jobs):
    a=np.array([frame(j[1:6]+[j[8]]) for j in jobs])
    change=np.diff(a,axis=0)
    out=[]
    for i in range(2):
        ds=change[:,i,0]
        out.extend([*a[:,i,:3].mean(0),np.maximum(ds,0).mean(),np.maximum(-ds,0).mean(),
                    np.linalg.norm(change[:,i,3:5],axis=1).mean(),abs(change[:,i,5]).mean()])
    return list(map(float,out))
