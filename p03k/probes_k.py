"""CPU probes of two frozen formulas. No Cycles images, targets or player calls."""
from local_k import G,read,digest,rig,ids,params,meta,np
from features_j import features

LIGHT=np.array([[-.424168,-.734138,.530210],[.696816,-.687001,.206100],[.364770,.607950,.705223]])
SUB=ids[::4]
XYZ=rig[:,SUB].astype(float)


def constants():
    exp=read(G/'exp/params.json')
    field=read(G/'field1/params.json')
    assert field['ops']==exp['ops'] and field['weights']==exp['weights']
    def load(k):
        assert exp[k]==field[k]==digest(G/'exp'/k)==digest(G/'field1'/k)
        return np.fromfile(G/'exp'/k,'<f4').reshape(6,-1,4)[:,SUB].astype(float)
    return (load('wet'),load('views'),np.array(exp['weights']),
            [op[1] for op in exp['ops']],field['modulation'][0][-1])


WET,VIEWS,RGB,SLOPE,BETA=constants()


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
    plus,fp,_=response(l+np.pi/180)
    minus,fm,_=response(l-np.pi/180)
    e=(pose[0]-12+pose[2])*np.pi/3
    z=[np.sin(l),np.cos(l),gain,view[0],rel,np.sin(e),np.cos(e),len(n)/len(SUB),*(n.mean(0))]
    for a,h,k in [(v,plus,minus),(v*f,plus*fp,minus*fm)]:
        z.extend([a.mean(),*np.quantile(a,[.95,.99]),(a>.016).mean(),(np.quantile(h,.95)-np.quantile(k,.95))/2])
    z.extend([f-1,(v*f-v).mean(),np.abs(v*f-v).mean()])
    return list(map(float,z))


def observe(jobs):
    poses=[j[1:6]+[j[8]] for j in jobs]
    return dict(x=features(poses),probe=[frame(p) for p in poses])
