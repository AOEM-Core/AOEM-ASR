from ggx import *
sys.path.insert(0,str(ROOT/'p05b'))
from run import Face,motion

def compile_shader(out,name,stage,code,plain):
    file=out/(name+'.'+stage)
    spv=out/(name+'.spv')
    file.write_text(code)
    subprocess.run(['glslc','--target-env=vulkan1.3','-O0' if plain else '-O',str(file),'-o',str(spv)],check=True)
    subprocess.run(['spirv-val','--target-env','vulkan1.3',str(spv)],check=True)
    return spv.read_bytes()

def measure(lib,n,draw):
    times=np.zeros(n+32)
    for i in range(len(times)):draw(i)
    assert lib.batch_ns(times.ctypes.data,len(times))==0 and min(times)>0
    return np.percentile(times[32:]/1000,[50,95]).tolist()

def micro(out,funcs,a,truth,plain):
    src=CACHE/'Source01'
    lib=C.CDLL(str(src/'bench.dll'))
    I,P,Z=C.c_uint32,C.c_void_p,C.c_uint64
    lib.start_vk.argtypes=[I,I,P,P,Z,Z,P,Z,P,Z,P]
    lib.frame_vk.argtypes=[P,I,I,I,P]
    lib.batch_ns.argtypes=[P,I]
    lib.error_text.restype=C.c_char_p
    uuid=bytes.fromhex(json.loads((CACHE/'EyeAsset02/meta.json').read_text())['uuid'])
    quad=bytes(16)+np.arange(3,dtype='<u4').tobytes()
    vs=(src/'quad.vert.spv').read_bytes()
    values=np.empty((1024**2,4),'f')
    pc=(C.c_float*16)(a)
    results={k:[] for k in funcs}
    for key in [*results,*reversed(results)]:
        code="""#version 450
layout(location=0) flat in float inputEta;
layout(location=0) out vec4 outColor;
"""+funcs[key]+"""
void main(){
 float u=(floor(gl_FragCoord.x)+1024.*floor(gl_FragCoord.y))/1048575.;
 outColor=vec4(response(u,inputEta),0.,0.,1.);
}"""
        fs=compile_shader(out,key,'frag',code,key==plain)
        try:
            if lib.start_vk(1024,1024,uuid,quad,len(quad),16,vs,len(vs),fs,len(fs),(Z*5)()):
                raise RuntimeError(lib.error_text())
            def draw(i):assert lib.frame_vk(pc,64,0,3,None)==0
            times=measure(lib,256,draw)
            assert lib.frame_vk(pc,64,0,3,values.ctypes.data)==0
            err=abs(values[:,0]-truth)
            assert np.isfinite(err).all() and (values[:,3]==1).all()
            results[key].append(dict(gpu_us=times,sha=hashlib.sha256(fs).hexdigest(),
                max_abs=float(err.max()),max_rel=float((err/np.maximum(truth,1e-12)).max())))
        finally:lib.shutdown_vk()
    return results

def integrated(out,funcs,a):
    src=CACHE/'EyeSeal03'
    text=(src/'face.vert').read_text()
    old='float d=a2/(3.14159265*pow(1.+nh*nh*(a2-1.),2.));'
    assert text.count(old)==1 and 'a2=.0625;' in text
    for file in ['face.dll','frag.spv']:(out/file).write_bytes((src/file).read_bytes())
    text=text.replace(old,'float d=response(clamp(nh,0.,1.),a2);').replace('a2=.0625;','a2=pc.more.w;')
    hits={k:[] for k in funcs}
    values=np.empty((1080,1920,4),'f')
    ref=[]
    for key in ['B','A','C','D','E','E','D','C','A','B']:
        binary=compile_shader(out,'vert','vert',text.replace('vec3 shade(',funcs[key]+'\nvec3 shade('),key=='A')
        with Face(src,out) as f:
            def drive(i,buf=None):
                pc,first,count=f.controls(motion(i%27),0)
                pc[23]=a
                f.draw((pc,first,count),buf)
            times=measure(f.lib,108,drive)
            assert f.copies==0
            row=dict(gpu_us=times,sha=hashlib.sha256(binary).hexdigest())
            hits[key].append(row)
            if len(hits[key])==1:
                errors=[]
                for j,i in enumerate([0,3,9,13,14,19,23]):
                    drive(i,values)
                    assert np.isfinite(values).all() and (values[:,:,3]>.5).any()
                    if key=='B':ref.append(values.copy())
                    errors.append(float(abs(ref[j]-values).max()))
                row['max_vs_B']=errors
    return hits

def main(out):
    out.mkdir()
    a,ref,bodies,stats=programs(out)
    fs={k:'float response(float u,float param){float a='+('param' if k=='A' else str(a))+';\n'+v+'\n}' for k,v in bodies.items()}
    u=np.linspace(0,1,1024**2,dtype='f')
    stats['micro']=micro(out,fs,a,ref(u,a),'A')
    stats['draw']=integrated(out,fs,a)
    eligible=[k for k in 'BDE' if stats['micro'][k][0]['max_rel']<=1e-4 and max(stats['draw'][k][0]['max_vs_B'])<=1e-4]
    choice=min(eligible,key=lambda k:stats['draw'][k][0]['gpu_us'][0])
    stats['F']=dict(choice=choice,reverse_us=stats['draw'][choice][1]['gpu_us'])
    stats['functions']=fs
    t,d=training()
    p=float(d['eta'][0])
    bases=dict(A=t,B=graph.specialize(t,p),C=search(t,d)[0],D=search(t,d,bank())[0],E=t)
    shaders={k:'float response(float cosi,float param){float eta='+('param' if k=='A' else str(p))+';\n'+emit(v)+'\n}' for k,v in bases.items()}
    stats['fresnel']=micro(out,shaders,p,evaluate(t,dict(cosi=u,eta=np.float32(p)))[t],'A')
    (out/'result.json').write_text(json.dumps(stats,indent=2)+'\n',newline='\n')
    for k in ['micro','draw','fresnel']:
        print(k,{j:[i['gpu_us'][0] for i in v] for j,v in stats[k].items()})
    print(stats['F'])
if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    main(Path(sys.argv[1]))
