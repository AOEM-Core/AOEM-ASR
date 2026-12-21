"""Post-holdout engineering branch. The sealed benchmark remains unchanged."""
from study import *
from verify_motion import probes

def repair(parent,dest):
    info=read(parent/'meta.json')
    n=info['N']
    assert read(x/'Blink01/objects.json')==read(p3/'EyeTrain01/objects.json')
    assert digest(parent/'face.bin')==info['hash']
    raw=bytearray((parent/'face.bin').read_bytes())
    table=np.frombuffer(raw,'<f4',count=info['offset']*4).reshape(-1,4)
    for i in range(3):
        v=np.load(x/f'Blink01/a{i}.npy')
        j=1028+(14+i)*n
        table[j:j+n,:3]=v[:,:3]
        norm=np.rint((v[:,3:6].clip(-1,1)+1)*511).astype('<u4')
        table[j:j+n,3]=(norm[:,0]|norm[:,1]<<10|norm[:,2]<<20).view('f')
    path=dest/'face.bin'
    path.write_bytes(raw)
    info['hash']=digest(path)
    store(dest/'meta.json',info)
    for name in ('face.dll','run.py','motion.py','frag.spv'):shutil.copyfile(parent/name,dest/name)
    vert=(x/'EyeBuild02/face.vert').read_text()
    vert=vert.replace('if(s==0 && t>0.', '''float geomT=t;
    if(s==0 && e==5){
        int step=min(3,int(4.*t));
        a=data[idx+(step==0?0:5+step)*n];
        b=data[idx+(step==3?5:6+step)*n];
        geomT=4.*t-float(step);
    }
    if(s==0 && t>0.''')
    vert=vert.replace('a.xyz,b.xyz,t','a.xyz,b.xyz,geomT').replace('normal(a),normal(b),t','normal(a),normal(b),geomT')
    # Closing hides the iris. Do not interpolate its color toward an unobserved endpoint.
    vert=vert.replace('    vec3 albedo=mix','''    if(e==5 && s==0){
        if(ind.w==8.)base=data[i].rgb;
        if(ind.w==6.)base=anchor(5,id,off,n);
    }
    vec3 albedo=mix''')
    shader=dest/'face.vert'
    shader.write_text(vert)
    import subprocess
    subprocess.run(['glslc','--target-env=vulkan1.3','-O',str(shader),'-o',str(dest/'vert.spv')],check=True)
    subprocess.run(['spirv-val','--target-env','vulkan1.3',str(dest/'vert.spv')],check=True)
    store(dest/'program.json',dict(rules=read(parent/'program.json')['rules'],files={
        f.name:digest(f) for f in dest.iterdir() if f.suffix!='.vert'}))

def compare(src,dest):
    poses=[(src,f'b{i}',motion(i)) for i in [13,14,15]]
    poses+=[(p3/'EyeCheck01',tag,(j,k,t,y,l,g)) for tag,j,k,t,y,l,_,_,g in probes(None)]
    results={}
    pixels=np.empty((1080,1920,4),'f')
    for key,pack in [('before','EyeSeal02'),('after','EyeSeal03')]:
        with load(x/pack) as f:
            results[key]={}
            for folder,name,pose in poses:
                a,_=layers(folder/(name+'.exr'))
                f.draw(f.controls(pose,9),pixels)
                results[key][name]=measure(pixels[:,:,:3],a['Combined'][:,:,:3],regions(a))['eyes']
                if key=='after':
                    write_exr(dest/('fix_'+name+'.exr'),np.where(pixels[:,:,3:4]>.5,pixels[:,:,:3],[.5,.51,.61]))
    print(results)
    store(dest/'scores.json',results)

if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    if sys.argv[1]=='build':repair(x/'EyeSeal02',checked_dir(x/'EyeSeal03'))
    else:compare(p3/'EyeBlind02',checked_dir(p3/sys.argv[2]))
