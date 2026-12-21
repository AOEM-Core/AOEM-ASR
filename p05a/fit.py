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


def frozen(name):
    file=x/'G01/exp'/name
    assert digest(file)==read(x/'G01/lock.json')['files']['exp/'+name]
    return file


def transfer(src,A,uuid):
    # Retain the complete outer-surface response, only m/a anchors are reachable.
    folder=x/'Release01'
    m=read(folder/'controls.json')
    assert digest(folder/'scene.bin')==m['scene_sha256'] and uuid==m['uuid']
    ids=np.load(p3.parent/'P02/Surface01/ids.npy')
    n=m['N']
    assert len(ids)==n
    blob=np.memmap(folder/'scene.bin','<f4','r',shape=((m['upload']-m['index_size'])//16,4))
    pos=np.load(src/'a0.npy')[ids,:3]
    assert np.allclose(pos,blob[:n,:3],atol=.001)
    radius=np.linalg.norm((pos[:,[0,2]]-[.5,746])/[32,22],axis=1)
    w=np.clip((1.4-radius)/.55,0,1)
    A[ids,7]=1+np.arange(n)
    depth=np.clip((-pos[:,1]-33)/16,0,1)
    A[ids,11]=w*w*(3-2*w)*depth*depth*(3-2*depth)
    for j in (12,13):
        faces=np.load(p3.parent/f'P02/Run02/loop{j}_0_tri.npy')
        weights=A[faces,11]
        edge=weights[weights.min(1)==0].max()
        print('blend boundary',j,edge,flush=True)
        assert edge<.05
    base=m['base']
    lut=m['lut']
    key=lut+2056+12
    extras=[np.fromfile(frozen(k),'<f4').reshape(6*n,4)[:2*n] for k in ['wet','views']]
    return m,[blob[lut:lut+2056],blob[base:base+13*n],blob[key:key+9*n],*extras]


def main(src,out):
    plan=read(src/'plan.json')
    assert plan['size']==[1920,1080] and read(src/'complete.json')['source_unchanged']
    tri=np.load(src/'tri.npy')
    t=time.perf_counter()
    # Require the same D87 head and stable vertex IDs across poses.
    n=len(np.load(src/'a0.npy'))
    assert tri.max()<n
    run=p3.parent/'P02/Run02'
    closed,opened=[np.load(run/f'loop{i}_0_tri.npy') for i in (12,13)]
    assert np.array_equal(tri[:len(closed)],closed)
    for j,i in [(12,0),(13,4)]:
        head=np.load(run/f'loop{j}_0_vn.npy')
        assert np.array_equal(head[:,:3],np.load(src/f'a{i}.npy')[:len(head),:3])
    rest=tri[len(closed):]
    assert rest.min()>=len(head)
    opened=np.concatenate([opened,rest])
    closed=tri[np.load(src/'a0.npy')[tri[:,0],6]!=7]
    tri=np.concatenate([closed,opened]).astype('<u4')
    A,B=anchor(src,0,closed),anchor(src,4,opened)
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
    m,blocks=transfer(src,A,log['prepare']['device_uuid'])
    data.extend(blocks)
    scene=out/'face.bin'
    with scene.open('xb') as f:
        for a in data+[tri]:
            f.write(a.tobytes())
    m=dict(uuid=log['prepare']['device_uuid'],N=n,transfer={k:m[k] for k in ('routes','curves','betas','N','lut','base','ranges')},closed=closed.size,index_size=tri.nbytes,upload=scene.stat().st_size,
           hash=digest(scene),fit_s=time.perf_counter()-t,source=plan['source_sha256'])
    store(out/'meta.json',m)
    print(m)


def compile_at(out):
    build(out,x/'AA01/aa.cpp','face')
    # Use the frozen mathematical shader body, relocating buffers into the full mesh.
    old=frozen('vert.vert').read_text('utf8')
    helper=old[old.index('void lookup'):old.index('float ambientOral')]
    helper=helper.replace('pc.ref.w','pc.sun.x').replace('pc.ref.x','pc.sun.z')
    expr=old[old.index('    vec4 lo,hi;'):old.index('    if(mode==2)rgb=vec3(1.')]
    expr=expr.replace('int(g.z)','offset').replace('    if(mode==1) {pixel=vec4(p02,depth);return;}','')
    code=(HERE/'face.vert').read_text('utf8').replace('// HELPERS',helper.replace('a[','data[')).replace('// RESPONSE',expr.replace('a[','data['))
    (out/'face.vert').write_text(code,encoding='utf8')
    for src in [out/'face.vert',ROOT/'p02/surface.frag']:
        dest=out/(src.suffix[1:]+'.spv')
        subprocess.run(['glslc','--target-env=vulkan1.3','-O',str(src),'-o',str(dest)],check=True)
        subprocess.run(['spirv-val','--target-env','vulkan1.3',str(dest)],check=True)


if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    if sys.argv[1]=='build':
        compile_at(checked_dir(x/sys.argv[2]))
    else:
        main(p3/sys.argv[1],checked_dir(x/sys.argv[2]))
