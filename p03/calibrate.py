"""Offline decomposition. Only calibration labels are admitted here, never validation images."""
from pathlib import Path
import numpy as np
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p02'))
from factor import read,store,layers,digest,fill,control
from runtime import Surface

def camera(yaw):
    a=np.deg2rad(yaw)
    return np.array([np.sin(a),-np.cos(a),0.])

def sample(A,p,yaw,codes,field):
    # Four neighbouring samples checked against actual class AND orthographic depth.
    ray=camera(yaw)
    x,y,z=p.T
    fx=319.5+8*(-ray[1]*(x-.5)+ray[0]*(y+87))
    fy=239.5+8*(746-z)
    depth=p@ray
    out=np.zeros((len(p),field.shape[-1]))
    w=np.zeros(len(p))
    for i in range(2):
        for j in range(2):
            ix=(np.floor(fx).astype(int)+i).clip(0,639)
            iy=(np.floor(fy).astype(int)+j).clip(0,479)
            d=1000*(ray[0]*A['Position.X'][iy,ix]+ray[1]*A['Position.Y'][iy,ix])
            good=(A['Object Index.X'][iy,ix]==codes)&(abs(d-depth)<.55)
            weight=good*np.maximum(1-abs(fx-ix),0)*np.maximum(1-abs(fy-iy),0)
            w+=weight
            out+=weight[:,None]*field[iy,ix]
    return out/np.maximum(1e-10,w[:,None]),w>.15

def spec(A):
    return ((A['Glossy Direct']+A['Glossy Indirect'])*A['Glossy Color'])[...,:3]

def footprint(A):
    x,y,z=[1000*A['Position.'+k] for k in 'XYZ']
    r,g=A['Diffuse Color'][...,:2].transpose(2,0,1)
    return (A['Object Index.X']==1)&(abs(x-.5)<23)&(y<-65)&(abs(z-746)<17)&(g<.41*r)

def lobes(n,view,lights):
    # Shared smooth material and broad/narrow half-vector lobes. Same order as surface.vert.
    f=1-np.clip(n@view,0,1)
    hv=np.zeros((len(n),4))
    for lamp in lights:
        l=np.array(lamp['matrix'])[:3,2]
        h=l+view
        h/=max(np.linalg.norm(h),1.e-8)
        nl=n@l;nh=np.clip(n@h,0,1)
        vis=np.clip(nl+.5,0,1)
        hv+=lamp['energy']*np.stack([np.maximum(nl,0),vis*nh**4,vis*nh**24,vis*nh**64],axis=1)
    return np.column_stack((np.ones(len(n)),f,f**4,hv,hv*f[:,None]))

def nonnegative(X,Y):
    # Small constrained regression over measured Cycles glossy radiance. Offline only.
    gram=X.T@X
    gram+=np.eye(len(gram))*len(X)*.0001
    cross=X.T@Y
    beta=np.zeros_like(cross)
    for _ in range(800):
        for i in range(len(beta)):
            beta[i]=np.maximum(0,beta[i]+(cross[i]-gram[i]@beta)/gram[i,i])
    return beta

def key_modes(values):
    Y=values.transpose(1,0,2).reshape(16,-1)
    mean=Y.mean(0)
    Y-=mean
    e,U=np.linalg.eigh(Y@Y.T)
    U=U[:,::-1][:,:8]
    modes=(U.T@Y).reshape(8,-1,3).transpose(1,0,2)
    D=np.stack([control(a,b) for b in (0,1) for a in range(0,360,45)])
    W=np.linalg.solve(D,U).T
    assert np.max(abs(D@W.T-U))<1.e-10
    return W,mean.reshape(-1,3),modes,float(e[-8:].sum()/e.sum())

def main(prev,src,oral,out,coat):
    out.mkdir(exist_ok=False)
    mesh=Surface(prev/'Surface01',prev/'Rig02',prev/'Anchor01')
    rig=np.load(prev/'Rig02/rig.npy',mmap_mode='r')
    face=mesh.tri[mesh.ranges[1][0]:].reshape(-1,3)
    exp=read(oral/'export.json')
    assert exp['source']==mesh.asset['source_sha256']==read(src/'plan.json')['source_sha256']
    assert exp['rig']==digest(prev/'Rig02/rig.json')
    for file,h in exp['hashes'].items():assert digest(oral/file)==h
    body=np.load(oral/'states.npy')
    ids=np.load(oral/'ids.npy')
    faces=np.load(oral/'faces.npy')
    assert len(body)==len(rig)
    stats=dict(source=exp['source'],oral=digest(oral/'export.json'),assets={},calibration={})
    X=[];Y=[]
    def open_cal(folder,name,split):
        assert split in ('anchor','side','basis','isolate','gap')
        meta=read(folder/(name+'.json'))
        file=folder/(name+'.exr')
        assert meta['split']==split and meta['exr_sha256']==digest(file)
        if split=='basis':assert mesh.asset['basis_sha256'][name]==meta['exr_sha256']
        stats['calibration'][name]=meta['exr_sha256']
        A,h=layers(file)
        assert int(h['cycles.ViewLayer.samples'])==128
        region=footprint(A)
        n=np.stack([A['Normal.'+k][region] for k in 'XYZ'],axis=1)[::3]
        valid=np.linalg.norm(n,axis=1)>.99
        v=camera(meta['yaw'])
        valid&=n@v>.12
        X.append(lobes(n[valid],v,meta['suns']))
        Y.append(spec(A)[region][::3][valid])
        return A,meta

    # Separate contributions from the key light. Compute per-channel fractions in linear light.
    ratios=[];flags=[]
    for index in (0,1):
        samples=[];seen=[]
        for a in range(0,360,45):
            name=str(12+index)+'_'+str(a)
            p=rig[index,:,:3]
            A,meta=open_cal(prev/'Run02','b'+name,'basis')
            on,ok=sample(A,p,0,1,A['Combined'][...,:3])
            A,off_meta=open_cal(src,'fill'+name,'isolate')
            assert off_meta['vertex_sha256']==meta['vertex_sha256'] and off_meta['gain']==0
            off,valid=sample(A,p,0,1,A['Combined'][...,:3])
            samples.append(np.clip((on-off)/np.maximum(on,.001),0,1))
            seen.append(ok&valid)
        ratios.append(np.stack(samples,axis=1))
        flags.append(np.all(seen,axis=0))
    a,b=ratios
    u,v=flags
    a[~u]=b[~u];b[~v]=a[~v]
    value=np.concatenate([a,b],axis=1).reshape(len(a),48)
    known=fill(value,u|v,face)
    value[~known]=.25
    W,mean,modes,stats['key_retained_variance']=key_modes(value.reshape(-1,16,3))
    attr=np.zeros((mesh.vertices,9,4),'<f4')
    attr[:,0,:3]=mean
    attr[:,1:,:3]=modes

    # Material footprint and spatial specular variations. Projected on the surface at each endpoint.
    measured=[];valid=[]
    oral_rgb=np.zeros((26,len(ids),3))
    weight=np.zeros((26,len(ids)))
    sides={}
    first_ids=np.where(ids==7,6,ids) # Light03 assigned ID 6 to every other object, including the liner.
    for i in range(6):
        for yaw in (0,-30,30):
            name='side'+str(i+12)+'_'+str(yaw) if yaw else 'anchor'+str(i+12)
            folder=coat if yaw and i not in (1,2,3) else src
            A,meta=open_cal(folder,name,'side' if yaw else 'anchor')
            if yaw:sides[i,yaw]=sample(A,rig[i,:,:3],yaw,1,spec(A))
            if not yaw:
                G=spec(A)
                x,y,z=[1000*A['Position.'+k] for k in 'XYZ']
                r,g=A['Diffuse Color'][...,:2].transpose(2,0,1)
                wet=np.clip((.495-g/np.maximum(.001,r))/.10,0,1)
                wet*=np.clip(25-abs(x-.5),0,1)*np.clip(19-abs(z-746),0,1)*(y<-65)
                table,vis=sample(A,rig[i,:,:3],0,1,np.dstack((G,wet)))
                mapped=fill(table,vis,face)
                table[~mapped]=0
                measured.append(table)
                valid.append(vis)
                lamps=meta['suns']
            labels=first_ids if folder==src and not (A['Object Index.X']==7).any() else ids
            rgb,ok=sample(A,body[i,:,:3],yaw,labels,A['Combined'][...,:3])
            w=ok*(1 if yaw else 4)
            oral_rgb[i]+=rgb*w[:,None]
            weight[i]+=w

    for i in range(13,18):
        for step,q in enumerate((1,4,8,32)):
            A,meta=open_cal(coat,f'gap{i}_{q}','gap')
            u=6+4*(i-13)+step
            idx=next(k for t,k in mesh.routes[f'12_{i}'] if t==q/64)
            rgb,ok=sample(A,body[idx,:,:3],0,ids,A['Combined'][...,:3])
            oral_rgb[u]=rgb*ok[:,None]
            weight[u]=ok
    X=np.concatenate(X);Y=np.concatenate(Y)
    B=nonnegative(X,Y)
    stats.update(samples=len(X),gloss_fit_mae=float(abs(X@B-Y).mean()),lobes=B.tolist())
    # Use the measured frontal response once. View changes replace its directional part.
    wet=np.zeros((6,mesh.vertices,4),'<f4')
    for i,data in enumerate(measured):
        den=lobes(rig[i,:,3:],camera(0),lamps)@B
        wet[i,:,:3]=np.clip(.25+.75*data[:,:3]/np.maximum(.001,den),.18,2.5)
        wet[i,:,3]=data[:,3]
    # Signed change of the measured natural gloss at +/-30 degrees, relative to the analytical prediction.
    # The shader attenuates this correction as the current light moves away from the calibrated light.
    views=np.zeros((6,mesh.vertices,4),'<f4')
    for i in range(6):
        for side,yaw in enumerate((-30,30)):
            measured_side,seen=sides[i,yaw]
            normal=rig[i,:,3:]
            analytic=(lobes(normal,camera(yaw),lamps)-lobes(normal,camera(0),lamps))@B
            residual=measured_side-measured[i][:,:3]-analytic*wet[i,:,:3]
            visible=seen&valid[i]&(normal@camera(yaw)>.15)&(normal@camera(0)>.15)
            # Achromatic residual. Keep the RGB spectral ratio from the broad lobe.
            views[i,:,side]=np.clip(residual.mean(1),-.016,.016)*visible
        views[i,:,2]=np.clip(measured[i][:,:3].mean(1)-(lobes(rig[i,:,3:],camera(0),lamps)@B*wet[i,:,:3]).mean(1),-.008,.008)*valid[i]
    # Share fallback values only on the same oral surface. Unobserved pieces stay shaded.
    defaults=np.array([[0,0,0],[0,0,0],[.14,.105,.092],[.105,.027,.031],
                       [.12,.035,.038],[.019,.004,.005],[0,0,0],[.057,.012,.014]])[ids]
    common=oral_rgb.sum(0)/np.maximum(weight.sum(0)[:,None],1)
    vis=fill(common,weight.sum(0)>0,faces)
    common[~vis]=defaults[~vis]
    oral_attr=np.zeros((26,len(ids),4),'<f4')
    oral_attr[:,:,3]=ids
    for i in range(26):
        rgb=oral_rgb[i]/np.maximum(1,weight[i,:,None])
        ok=fill(rgb,weight[i]>0,faces)
        rgb[~ok]=common[~ok]
        oral_attr[i,:,:3]=rgb
    stats['oral_direct_vertices']=(weight>0).sum(1).tolist()
    coeff=np.column_stack((B,np.zeros(len(B)))).astype('<f4')
    for key,data in dict(mix=W,views=views,key=attr,wet=wet,coeff=coeff,interior=oral_attr).items():
        assert np.isfinite(data).all()
        path=out/(key+'.npy')
        np.save(path,data)
        stats['assets'][path.name]=digest(path)
    store(out/'fit.json',stats)
    print('Fitted',len(stats['calibration']),len(X),stats['gloss_fit_mae'],stats['key_retained_variance'])

if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
