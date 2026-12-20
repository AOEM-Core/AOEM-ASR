"""Build surface factors from ONLY m/a and known geometry. No validation RGB, masks or positions."""
import sys,time
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p01'))
from check import read,store,layers,digest

def angular(deg):
    a=np.deg2rad(deg)
    return np.array([1,np.cos(a),np.sin(a),np.cos(2*a),np.sin(2*a),np.cos(3*a),np.sin(3*a),np.cos(4*a)])

def control(deg,beta):
    return np.outer([1-beta,beta],angular(deg)).ravel()

def project(path,p,samples=128):
    x,y,z=p.T
    fx,fy=(x-.5)*8+319.5,(746-z)*8+239.5
    i,j=np.floor(fx).astype(int),np.floor(fy).astype(int)
    a,h=layers(path)
    assert int(h['cycles.ViewLayer.samples'])==samples
    # Edge-aware bilinear sampling in linear light. Never mix visible teeth/tongue into a lip vertex.
    w=np.zeros(len(p)); c=np.zeros((len(p),3))
    for u in range(2):
        for v in range(2):
            ix,iy=(i+u).clip(0,639),(j+v).clip(0,479)
            match=(a['Object Index.X'][iy,ix]==1)&(np.abs(1000*a['Position.Y'][iy,ix]-y)<.55)
            ww=match*np.maximum(1-abs(fx-ix),0)*np.maximum(1-abs(fy-iy),0)
            w+=ww
            c+=a['Combined'][iy,ix,:3]*ww[:,None]
    return c/np.maximum(w[:,None],1e-8),w>.15

def fill(v,known,faces):
    # Extend only along the same connected surface, never across an image-space mouth gap.
    src,dst=np.vstack([faces[:,[0,1]],faces[:,[1,2]],faces[:,[2,0]]]).T
    src,dst=np.r_[src,dst],np.r_[dst,src]
    missing=~known
    for _ in range(40):
        sel=missing[dst]&~missing[src]
        if not sel.any():break
        ids,inv,count=np.unique(dst[sel],return_inverse=True,return_counts=True)
        accum=np.zeros((len(ids),v.shape[1]))
        np.add.at(accum,inv,v[src[sel]])
        v[ids]=accum/count[:,None]
        missing[ids]=False
    return ~missing

def build(folder,out):
    out.mkdir(exist_ok=False)
    tic=time.perf_counter()
    names=[f'loop{j}_{i}' for j in range(12,18) for i in range(8)]
    closed,opened=[np.load(folder/(names[i]+'_tri.npy')) for i in [0,8]]
    full=np.load(folder/'loop12_0_vn.npy')
    x,y,z=full[:,:3].T
    nearby=(np.abs(x-.5)<60)&(y<-32)&(abs(z-746)<43)
    faces=[t[nearby[t].any(axis=1)] for t in (closed,opened)]
    ids=np.unique(np.concatenate(faces))
    tc,to=[np.searchsorted(ids,t).astype('<u4') for t in faces]
    mesh=[]
    for i,name in enumerate(names):
        t=np.load(folder/(name+'_tri.npy'))
        assert np.array_equal(t,opened if i else closed),name
        p=np.load(folder/(name+'_vn.npy'))
        assert p.shape==full.shape and np.isfinite(p).all()
        mesh.append(p[ids])
    mesh=np.stack(mesh)
    basis=[]; hashes={}; known=[]
    for index,j in [(0,12),(8,13)]:
        images=[];ok=[]
        for ang in range(0,360,45):
            name=f'b{j}_{ang}'
            meta=read(folder/(name+'.json'))
            path=folder/(name+'.exr')
            hashes[name]=digest(path)
            assert meta['split']=='basis' and meta['yaw']==0 and meta['lighting']==ang and hashes[name]==meta['exr_sha256']
            assert meta['vertex_sha256']==read(folder/(names[index]+'.json'))['vertex_sha256']
            rgb,mask=project(path,mesh[index,:,:3])
            images.append(rgb);ok.append(mask)
        basis.append(np.stack(images,axis=1))
        known.append(np.all(ok,axis=0))
    a,b=basis
    s,t=known
    a[~s]=b[~s];b[~t]=a[~t]
    v=np.concatenate([a,b],axis=1).reshape(len(ids),48)
    valid=fill(v,s|t,to)
    v[~valid]=[.029,.005,.006]*16
    # Rank 8 PCA on log radiance. Orthonormal output directions, continuous angular interpolation.
    radiance=v.reshape(-1,16,3)
    Y=np.log(np.maximum(radiance,.0001)).transpose(1,0,2).reshape(16,-1)
    mean=Y.mean(0)
    Y-=mean
    values,U=np.linalg.eigh(Y@Y.T)
    U=U[:,::-1][:,:8]
    modes=(U.T@Y).reshape(8,-1,3).transpose(1,0,2)
    D=np.stack([control(a,b) for b in [0,1] for a in range(0,360,45)])
    W=np.linalg.solve(D,U).T
    assert np.max(abs(D@W.T-U))<1e-10
    # Coefficients and basis share the same scale. m at 0 degrees is the frozen control.
    attr=np.zeros((len(ids),11,4),'<f4')
    attr[:,0,:3]=mean.reshape(-1,3);attr[:,0,3]=s|t
    attr[:,1:9,:3]=modes
    attr[:,9,:3]=radiance[:,0]
    attr[:,10,:3]=radiance[:,8]
    # Deformation weight estimated only from geometry displacements, without any target colors.
    p=mesh[:,:,:3]
    box=(np.abs(p[0,:,0]-.5)<18)&(p[0,:,1]<-78)&(abs(p[0,:,2]-746)<11)
    delta=p[:,box,2]-p[0,box,2]
    beta=np.clip((delta@delta[8])/(delta[8]@delta[8]),0,1)
    beta[0],beta[8]=0,1
    vn=np.zeros((len(names),len(ids),2,4),'<f4')
    vn[:,:,0,:3]=mesh[:,:,:3];vn[:,:,1,:3]=mesh[:,:,3:]
    for k,obj in dict(ids=ids,verts=vn,attr=attr,w=W,tri=np.r_[tc.ravel(),to.ravel()],beta=beta).items():
        assert np.isfinite(obj).all()
        np.save(out/(k+'.npy'),obj)
    store(out/'asset.json',dict(basis_sha256=hashes,closed_count=tc.size,opened_count=to.size,vertices=len(ids),
        calibrated=int((s|t).sum()),common=int((s&t).sum()),extended=int((valid&~(s|t)).sum()),
        unmapped=int((~valid).sum()),rank=8,log_energy=float(values[-8:].sum()/values.sum()),
        endpoint_beta=beta[::8].tolist(),seconds=time.perf_counter()-tic,
        source_sha256=read(folder/'plan.json')['source_sha256'],script_sha256=digest(Path(__file__))))
    print(read(out/'asset.json')['endpoint_beta'])
if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]))
