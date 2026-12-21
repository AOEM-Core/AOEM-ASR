"""Project eight training views onto D87 surface vertices. No test image is opened."""
import sys,os,json,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'p03c'))
from common import studio,p3,x,read,store,checked_dir,aoem,material,layers,digest
from factor import fill
from stamp import build
import subprocess
HERE=Path(__file__).parent.resolve()


def sample(src,tag):
    p=np.load(src/(tag+'.npy'))
    a,_=layers(src/(tag+'.exr'))
    r=read(src/(tag+'.json'))
    world=np.asarray(r['camera'])
    xy=(p[:,:3]-world[:3,3]*1000)@world[:3,:2]
    px,py=np.rint(xy*[1920/416,-1920/416]+[959.5,539.5]).astype(int).T
    ix=px.clip(0,1919)
    iy=py.clip(0,1079)
    hit=(a['Object Index.X'][iy,ix]==p[:,6])
    point=np.stack([a['Position.'+k][iy,ix]*1000 for k in 'XYZ'],1)
    hit&=(np.linalg.norm(point-p[:,:3],axis=1)<.68)&(px==ix)&(iy==py)
    return np.column_stack([a['Combined'][iy,ix,:3],a['Diffuse Color'][iy,ix,:3]]),hit


def extend(rgb,known,tri,default):
    fallback=np.array(default)
    out=np.where(known[:,None],rgb,fallback).astype('f')
    fill(out,known,tri)
    return out


def anchor(src,j,tri):
    colors=[];masks=[]
    for i in range(j,j+4):
        c,m=sample(src,f'a{i}')
        colors.append(c)
        masks.append(m)
    anyhit=np.any(masks,0)
    rgb=colors[0].copy()
    for i in [2,1,0]:
        rgb[masks[i]]=colors[i][masks[i]]
    print('anchor',j,anyhit.sum(),masks[0].sum(),flush=True)
    base=extend(rgb,anyhit,tri,[.18,.075,.06,.38,.19,.16])
    slope=extend(2*(colors[0][:,:3]-colors[3][:,:3]),masks[0]&masks[3],tri,[.12,.06,.05])
    # Fit from scratch. Compare three angular bases by prediction of the positive yaw anchor.
    vals=[c[:,:3] for c in colors]
    good=np.all(masks,axis=0)
    assert good.sum()>1000
    delta=vals[1]-vals[0]+.30*slope
    losses=[]
    for q in [-1.,0.,1.]:
        losses.append(float(abs((vals[0]+.25*slope+q*delta-vals[2])[good]).mean()))
    best=int(np.argmin(losses))
    print('basis MAE',losses,'pick',best)
    target=(vals[2]-vals[0]-.25*slope)
    q=(-1,0,1)[best]
    ang=extend((delta+q*target)/(1+q*q),good,tri,[0,0,0])
    return np.column_stack([base[:,:3],np.full(len(rgb),q),base[:,3:],np.zeros(len(rgb)),
                            slope,np.zeros(len(rgb)),ang,np.zeros(len(rgb))]).astype('<f4')


def main(src,out):
    plan=read(src/'plan.json')
    assert plan['size']==[1920,1080] and read(src/'complete.json')['source_unchanged']
    tri=np.load(src/'tri.npy')
    t=time.perf_counter()
    # Eliminate vertices unused by any triangle and retain stable IDs.
    n=len(np.load(src/'a0.npy'))
    assert tri.max()<n
    A,B=[anchor(src,i,tri) for i in (0,4)]
    # Preserve visibility of surfaces hidden in the closed pose.
    tags=np.load(src/'a0.npy')[:,6]
    A[np.isin(tags,[2,3,4,5,7])]=B[np.isin(tags,[2,3,4,5,7])]
    W=np.zeros((8,16))
    W[:4,:4]=W[4:,8:12]=np.eye(4)
    log={}
    lut=material(studio,aoem,W,log)
    store(out/'dispatch.json',log)
    data=[lut,A,B]
    for i in range(9):
        mesh=np.load(src/f'b{i}.npy')
        normal=np.rint((mesh[:,3:6].clip(-1,1)+1)*511).astype('<u4')
        packed=normal[:,0]|normal[:,1]<<10|normal[:,2]<<20
        data.append(np.column_stack([mesh[:,:3],packed.view('f')]).astype('<f4'))
    scene=out/'face.bin'
    with scene.open('xb') as f:
        for a in data+[tri]:
            f.write(a.tobytes())
    m=dict(uuid=log['prepare']['device_uuid'],N=n,index_size=tri.nbytes,upload=scene.stat().st_size,
           hash=digest(scene),fit_s=time.perf_counter()-t,source=plan['source_sha256'])
    store(out/'meta.json',m)
    print(m)


def compile_at(out):
    build(out,x/'AA01/aa.cpp','face')
    for src in [HERE/'face.vert',ROOT/'p02/surface.frag']:
        dest=out/(src.suffix[1:]+'.spv')
        subprocess.run(['glslc','--target-env=vulkan1.3','-O',str(src),'-o',str(dest)],check=True)
        subprocess.run(['spirv-val','--target-env','vulkan1.3',str(dest)],check=True)


if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    if sys.argv[1]=='build':
        compile_at(checked_dir(x/sys.argv[2]))
    else:
        main(p3/sys.argv[1],checked_dir(x/sys.argv[2]))
