"""Reuse the frozen AOEM tables, P05A shader generator and Vulkan bridge."""
import sys,subprocess,hashlib,time
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here.parent/'p05a')]
from fit import *
from motion import KEYS

def shader(out):
    # Instrument only the existing bridge. No second queue or dispatcher.
    cpp=(x/'AA01/aa.cpp').read_text('utf8')
    assert cpp.count('VK(vkQueueSubmit')==1
    cpp='#include <chrono>\nstatic double last_us;\n'+cpp.replace('VK(vkQueueSubmit','auto tic=std::chrono::steady_clock::now();VK(vkQueueSubmit').replace(
        'VK(vkQueueWaitIdle','last_us=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-tic).count();VK(vkQueueWaitIdle')
    cpp+='\nAPI double submit_time(){return last_us;}\n'
    (out/'clock.cpp').write_text(cpp)
    build(out,out/'clock.cpp','face')
    old=(x/'FaceShader04/face.vert').read_text()
    src=old[:old.index('void main()')].replace('vec4 extra;', 'vec4 extra; vec4 rules; vec4 more;')
    src+=(here/'optics.glsl').read_text()+'\n'+(here/'main.glsl').read_text()
    (out/'face.vert').write_text(src)
    for file in [out/'face.vert',ROOT/'p02/surface.frag']:
        dest=out/(file.suffix[1:]+'.spv')
        subprocess.run(['glslc','--target-env=vulkan1.3','-O',str(file),'-o',str(dest)],check=True)
        subprocess.run(['spirv-val','--target-env','vulkan1.3',str(dest)],check=True)

def compile_asset(src,out):
    start=time.perf_counter()
    parent=x/'FaceAsset04'
    meta=read(parent/'meta.json')
    assert meta['hash']==digest(parent/'face.bin')
    assert read(src/'plan.json')['source_sha256']==meta['source']
    assert read(src/'complete.json')==dict(count=12,source_unchanged=True)
    old=(parent/'face.bin').read_bytes()
    tail=meta['index_size']
    n=meta['N']
    data=np.frombuffer(old[:-tail],'<f4').reshape(-1,4).copy()
    startgeo=1028+8*n
    cards=[];colors=[];profiles=[]
    faces=np.frombuffer(old[-tail:],'<u4').reshape(-1,3)
    for j in range(6):
        name=f'a{j}'
        mesh=np.load(src/(name+'.npy'))
        assert mesh.shape==(n,7)
        normal=np.rint((mesh[:,3:6].clip(-1,1)+1)*511).astype('<u4')
        packed=normal[:,0]|normal[:,1]<<10|normal[:,2]<<20
        data[startgeo+j*n:startgeo+(j+1)*n]=np.column_stack([mesh[:,:3],packed.view('f')])
        a,_=layers(src/(name+'.exr'))
        index=a['Object Index.X']
        if j in (0,3,4):
            lum=a['Combined'][:,:,:3].mean(2)
            for side in [1,-1]:
                region=(index==8)&(a['Position.X']*side>0)
                row=[]
                for mask in [region&(lum<.017),region&(lum>.65)]:
                    y,u=np.where(mask)
                    assert len(u)>4
                    row.extend([.5+(u.mean()-959.5)*416/1920,806-(y.mean()-539.5)*416/1920])
                cards.append(row)
                # Robust radial color in eye coordinates, separate from card reflection.
                yy,xx=np.where(region&(lum<.62))
                r=np.hypot(.5+(xx-959.5)*416/1920-row[0],806-(yy-539.5)*416/1920-row[1])
                values=a['Combined'][yy,xx,:3]
                bins=np.minimum((4*r).astype(int),71)
                valid=np.unique(bins)
                levels=np.array([np.median(values[bins==k],0) for k in valid])
                profiles.extend(np.column_stack([np.interp(np.arange(72),valid,c) for c in levels.T]+[np.zeros(72)]))
        if j in (0,1):continue
        # Project new endpoint radiance, retaining existing m and a anchor fits.
        rgb,good=sample(src,name)
        tri=faces[meta['closed']//3:] if j==2 else faces[:meta['closed']//3]
        base=extend(rgb[:,:3],good,tri,[.18,.075,.06])
        colors.append(np.column_stack([base,mesh[:,6]]).astype('<f4'))
    a,_=layers(src/'a0.exr')
    _,valid=sample(src,'a0')
    p=np.load(src/'a0.npy')
    u=np.rint(959.5+(p[:,0]-.5)*1920/416).astype(int).clip(0,1919)
    v=np.rint(539.5+(806-p[:,2])*1920/416).astype(int).clip(0,1079)
    ind=a['Diffuse Indirect'][v,u,:3]*a['Diffuse Color'][v,u,:3]
    indirect=np.column_stack([np.where(valid[:,None],ind,0.),p[:,6]]).astype('<f4')
    # Fresh unified projection and bitwise verification against the frozen table.
    W=np.zeros((8,16));W[:4,:4]=W[4:,8:12]=np.eye(4)
    log={}
    lut=material(studio,aoem,W,log).reshape(-1,4)
    assert np.array_equal(lut,data[:1028]) and log['prepare']['device_uuid']==meta['uuid']
    store(out/'dispatch.json',log)
    data[:1028]=lut
    path=out/'face.bin'
    with path.open('xb') as f:
        for block in [data,*colors,indirect,np.asarray(cards+profiles,'<f4')]:f.write(block.tobytes())
        f.write(old[-tail:])
    meta.update(upload=path.stat().st_size,hash=digest(path),offset=len(data),build_s=time.perf_counter()-start)
    store(out/'meta.json',meta)
    print('build seconds',meta['build_s'],'bytes',meta['upload'],'centers',cards)

if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    out=checked_dir(x/sys.argv[2])
    if sys.argv[1]=='shader':shader(out)
    else:compile_asset(p3/sys.argv[1],out)
