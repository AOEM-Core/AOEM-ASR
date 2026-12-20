"""CPU-only frozen-program diagnostics on pre-existing P03D calibration data."""
import argparse
import hashlib
import numpy as np,json
from pathlib import Path
def pieces(root):
    return pieces_indexed(np.load(root/'D01/obs.npz')['obs'],root)
def pieces_indexed(o,root):
    params=json.loads((root/'F01/exp/params.json').read_text())
    n,v=o[:,None,:3],o[:,None,3:6]
    lights=o[:,6:18].reshape(-1,3,4)
    l,e=lights[:,:,:3],lights[:,:,3]
    b,c,d=np.array(params['weights'])
    k1,k2=[i[1] for i in params['ops']]
    y=o[:,18:]
    dot=lambda a,b:np.sum(a*b,-1)
    nv,nl,vl=dot(n,v),dot(n,l),dot(v,l)
    t2=np.sum(np.exp(k2*(np.clip(vl-nv,0,1)-1))*e,1)[:,None]*d
    residual=b+t2-y
    v2,l2=dot(v,v),dot(l,l)
    def losses(alpha):
        h=(nv+alpha*nl)/np.sqrt(np.maximum(1e-12,v2+alpha*(2*vl+alpha*l2)))
        t1=np.sum(np.exp(k1*(np.clip(h,0,1)-1))*e,1)[:,None]*c
        return np.abs(residual+t1).mean(1)
    return o,params,losses


def groups(root,o):
    calibration=json.loads((root.parent/'Fit02/fit.json').read_text())['calibration']
    names=[k for k in calibration if k.startswith(('anchor','side','b','fill'))]
    jumps=np.flatnonzero(np.any(np.diff(o[:,3:18],axis=0)!=0,1))+1
    arcs=np.split(np.arange(len(o)),jumps)
    if len(names)!=len(arcs):raise ValueError('Cannot identify images')
    poses=np.empty(len(o),int)
    for k,idx in zip(names,arcs,strict=True):
        p=next(folder/(k+'.json') for folder in (root.parent/'Light03',root.parent/'Coat03',root.parents[1]/'P02/Run02')
               if (folder/(k+'.json')).is_file())
        r=json.loads(p.read_text(encoding='utf-8'))
        lamps=[[*np.array(s['matrix'])[:3,2],s['energy']] for s in r['suns']]
        if not (calibration[k]==r['exr_sha256'] and np.allclose(o[idx[0],6:18],np.ravel(lamps)) and
                np.isclose(o[idx[0],3],np.sin(np.deg2rad(r['yaw'])))):
            raise ValueError(k)
        poses[idx]=int(k.split('_')[0].lstrip('abcdefghijklmnopqrstuvwxyz'))
    return {'all':np.arange(len(o)), 'left':np.flatnonzero(o[:,3]<-.01),
            'front':np.flatnonzero(abs(o[:,3])<.01),'right':np.flatnonzero(o[:,3]>.01),
            'key':np.flatnonzero(o[:,9]>0),'no_key':np.flatnonzero(o[:,9]==0),
            **{c:np.flatnonzero(poses==i) for i,c in enumerate('maiouf',12)}}

def scan(o,root,idx):
    _,_,err=pieces_indexed(o[idx],root)
    grid=np.linspace(0,8,33)
    def objective(a):return float(err(a).mean())
    for step in (.25,.025,.0025,.00025):
        scores=[objective(q) for q in grid]
        a=grid[np.argmin(scores)]
        grid=np.linspace(max(0,a-step),min(8,a+step),21)
    lo,hi=grid[0],grid[-1]
    for _ in range(19):
        u,v=lo+(hi-lo)/3,hi-(hi-lo)/3
        if objective(u)<objective(v):hi=v
        else:lo=u
    r=min([lo,hi,a],key=objective)
    return dict(n=len(idx),a=a,fine=r,loss=objective(a),fine_loss=objective(r),
                comparison={str(q):objective(q) for q in (0,.5,1,2,4,8)})

def dot(x,y):
    return np.sum(x*y,axis=-1)

def unit(x):
    return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-6)

def evaluate(n,v,l,p,alpha=2.,var='default'):
    b,c,d=np.array(p['weights'])
    k1,k2=[i[1] for i in p['ops']]
    a=dot(n,unit(v+alpha*l))
    h=dot(v,l-n)
    if var=='reverse':h=dot(l,v-n)
    if var=='remove_nv':h=dot(v,l)
    if var=='shared':h=a
    first=np.exp(k1*(np.clip(a,0,1)-1))[...,None]*c
    second=np.exp(k2*(np.clip(h,0,1)-1))[...,None]*d
    if var=='no_second':return first
    if var=='no_first':return second
    return first+second

def ablation(o,p):
    lamps=o[:,6:18].reshape(-1,3,4)
    n,v,l=o[:,None,:3],o[:,None,3:6],lamps[:,:,:3]
    result={}
    for var in ['default','no_first','no_second','reverse','remove_nv','shared','half']:
        x=evaluate(n,v,l,p,1 if var=='half' else 2,var)
        y=np.array(p['weights'][0])+(x*lamps[:,:,3:4]).sum(1)
        result[var]=float(np.abs(o[:,18:]-y).mean())
    return result

def rotation(d):
    a=np.deg2rad(d)
    return np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]])

def field(psi,phi):
    return 1-.4416529305854967*np.sin(np.deg2rad(psi))*np.sin(np.deg2rad(phi))

def properties(p):
    rng=np.random.default_rng(20307001)
    v,l=unit(rng.normal(size=(2,65536,3)))
    v[:,2]=abs(v[:,2]); l[:,2]=abs(l[:,2])
    n=np.array([0.,0.,1.])
    R=rotation(73)
    direct=evaluate(n,v,l,p)
    reverse=evaluate(n,l,v,p)
    gap=np.abs(direct-reverse)
    rotated=evaluate(n@R.T,v@R.T,l@R.T,p)
    errors={}
    for alpha in [1.,2.,2.02625]:
        one=evaluate(n,v,l,p,alpha,'no_second')
        two=evaluate(n,l,v,p,alpha,'no_second')
        errors[str(alpha)]=np.abs(one-two).max()
    # Midpoint quadrature in cos(theta), azimuth. Normal-incidence view through grazing.
    mu,phi=np.meshgrid((np.arange(128)+.5)/128,2*np.pi*(np.arange(256)+.5)/256)
    z=mu.ravel()
    y=phi.ravel()
    omega=np.stack([np.sqrt(1-z*z)*np.cos(y),np.sqrt(1-z*z)*np.sin(y),z],axis=-1)
    hemis={}
    for theta in (0,15,30,45,60,75,89,90):
        t=np.deg2rad(theta)
        vf=np.array([np.sin(t),0,np.cos(t)])
        f=evaluate(n,vf,omega,p)
        hemis[theta]=(2*np.pi*(f*z[:,None]).mean(axis=0)).tolist()
    # Test exact opposite and almost opposite light for normalizer and local sensitivity.
    stress={}
    grazing=np.array([1.,0.,0.],dtype='f')
    for alpha in (0,1,2,2.02625,8):
        near=unit(np.array([[-1.,0.,q] for q in (0.,1e-8,1e-7,1e-6,1e-5)],dtype='f'))
        r=evaluate(n.astype('f'),grazing,near,p,alpha)
        if not np.all(np.isfinite(r)):raise ValueError(alpha)
        stress[str(alpha)]=dict(first=r[0].tolist(),max_delta=float(abs(r-r[0]).max()))
    psi,phi=np.meshgrid(np.arange(-30,31),np.arange(-180,181))
    m=field(psi,phi)
    total=np.array(p['weights'][0])+direct
    return dict(reciprocity_max=gap.max(),reciprocity_mae=gap.mean(),first_max=errors,
                hemi=hemis,stress=stress,rotation_max=np.abs(direct-rotated).max(),
                raw_field_rotation=np.abs(m-field(psi+73,phi+73)).max(),
                local_field_rotation=np.abs(m-field(psi+73-73,phi+73-73)).max(),
                field_bounds=[m.min(),m.max()],
                backface=evaluate(n,n,-n,p).tolist(),
                power_max=np.abs((2*total-p['weights'][0])-(p['weights'][0]+2*direct)).max())

def run(root):
    o,p,err=pieces(root)
    masks=groups(root,o)
    scans={k:scan(o,root,v) for k,v in masks.items()}
    ab=ablation(o,p)
    if not np.isclose(ab['default'],err(2).mean(),rtol=1e-12,atol=1e-14):raise ValueError('formula mismatch')
    prop=properties(p)
    paths=[root/'F01/exp/params.json',root/'D01/obs.npz',Path(__file__)]
    digests={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in paths}
    dest=root/'G01/Physics'
    dest.mkdir(exist_ok=False)
    with (dest/'result.json').open('x') as f:
        json.dump(dict(hash=digests,scans=scans,ablation=ab,properties=prop),f,allow_nan=False,indent=2)
    for k,v in scans.items():print(k,v['n'],v['a'],v['fine'],v['comparison']['2'],v['loss'])
    print(ab,prop)

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('root',type=Path)
    run(a.parse_args().root)
