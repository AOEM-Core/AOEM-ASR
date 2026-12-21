"""Offline geometry proxies from frozen normals and the known animation/light controls only."""
from local_j import *
from time import perf_counter

# Deterministic subsample. No image, learned shader or observed coverage in this estimator.
SUB=ids[::8]
SURFACE=rig[:,SUB,:].astype(float)
KEY=np.array([-.424168,-.734138,.530210])


def proxy(pose):
    pc,_=params(meta,*pose)
    a,b,m=[round(pc[k]/meta['N']) for k in (4,5,3)]
    t=pc[7]
    v=(1-t)*SURFACE[a]+t*SURFACE[b]
    if m>=0:
        v+=4*t*(1-t)*(SURFACE[m]-.5*(SURFACE[a]+SURFACE[b]))
    xyz=v[:,:3]
    n=v[:,3:6]
    n=n/np.maximum(1e-9,np.linalg.norm(n,axis=1)[:,None])
    y,l=np.radians(pose[3:5])
    view=np.array([np.sin(y),-np.cos(y),0.])
    light=np.array([[np.cos(l),-np.sin(l),0],[np.sin(l),np.cos(l),0],[0,0,1.]])@KEY
    # Coarse camera bins. Keep front-facing samples within 0.8 mm of the front depth.
    xy=np.column_stack([xyz@[np.cos(y),np.sin(y),0],xyz[:,2]])
    pix=np.floor(xy).astype(int)
    pix-=pix.min(0)
    ix=pix[:,0]*(pix[:,1].max()+1)+pix[:,1]
    z=xyz@view
    maximum=np.full(ix.max()+1,-np.inf)
    np.maximum.at(maximum,ix,z)
    visible=(z>=maximum[ix]-.8)&(n@view>.15)
    h=(view+light)/np.linalg.norm(view+light)
    bright=visible&((n@light)>0)&(pose[-1]*np.maximum(n@h,0.)**12>.25)
    assert visible.any()
    return [visible.mean(),bright.sum()/visible.sum()]


def features(poses):
    if len(poses)!=16 or any(len(row)!=6 for row in poses):
        raise ValueError('expected 16 scheduled controls of length six')
    a,b,t,y,l,g=np.asarray(poses,float).T
    yaw,phi=np.radians([y,l])
    e=(a[0]-12+t[0])*np.pi/3
    start=[np.sin(phi[0]),np.cos(phi[0]),yaw[0],g[0],np.sin(e),np.cos(e)]
    def describe(v):
        d=np.abs(np.diff(v))
        return [v.mean(),v.std(),d.mean(),d.max()]
    motion=describe(g)+describe(l/90.)+describe(y/28.)
    vis,cover=np.array([proxy(row) for row in poses]).T
    proxy_stats=[vis[0],cover[0],*describe(vis),*describe(cover)]
    return np.array(start+motion+proxy_stats).tolist()


def rows(jobs):
    assert len(jobs)%16==0
    return [features([j[1:6]+[j[8]] for j in jobs[k:k+16]]) for k in range(0,len(jobs),16)]


def history():
    records=[]
    for s in 'jkab cdefgh'.replace(' ',''):
        folder='Design03I' if s in 'jk' else 'Blind03I' if s in 'abcd' else 'Rapid03I'
        jobs=[j for j in read(p3/folder/'plan.json')['tasks'] if j[7]==s]
        assert len(jobs)==24
        block={'b':'a','d':'c'}.get(s,s)
        for start in [0,4,8]:
            records.append(dict(track=s, phase=block, offset=start, x=rows(jobs[start:start+16])[0]))
    return records


def current(jobs):
    return [dict(track=j[7],phase=j[7],offset=0,x=v) for j,v in zip(jobs[::16],rows(jobs),strict=True)]
