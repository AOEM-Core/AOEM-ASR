"""Compile the locally installed reference in private scratch. No Cycles code is distributed."""
import ctypes as C,sys,json,subprocess,hashlib,time
from graph import *
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'p03c'))
from common import x,checked_dir,read,store,digest
from stamp import build

def compile_cpu(out,body):
    # Compile only a pinned, locally installed kernel; no generated expression evaluation.
    (out/'ref.cpp').write_text('#include <cmath>\n'+body+'''
extern "C" __declspec(dllexport) void sample(int n,float* c,float eta,float* y){
    for(int i=0;i<n;i++) y[i]=fresnel_dielectric_cos(c[i],eta);
}''')
    subprocess.run(['cl.exe','/O2','/fp:strict','/LD','/nologo','ref.cpp'],cwd=out,check=True)

def prepare(out,cy,audit):
    meta=read(audit)
    eta=meta['ior']
    assert meta['build']=='02f0899d78e3'
    paths=['kernel/svm/fresnel.h','kernel/closure/bsdf_util.h','kernel/svm/closure.h',
           'kernel/closure/bsdf_microfacet.h','kernel/integrator/shade_surface.h','scene/shader_graph.cpp']
    hashes={p:digest(cy/p) if (cy/p).exists() else None for p in paths}
    assert 'fresnel_dielectric_cos(dot(sd->wi, normal_in), eta)' in (cy/paths[0]).read_text()
    assert hashes[paths[1]]=='ba6651bd7bba8dcea200a34828fab72a074885d542ecff634f0b67466bf0d421'
    original,body=parse((cy/paths[1]).read_text())
    graphs={'dynamic':dag(original),'literal':dag(original),'fold':dag(specialize(original,eta))}
    compile_cpu(out,body)
    build(out,here.parent/'p02/draw.cpp','bench')
    vs="""#version 450
layout(push_constant) uniform Push {vec4 control;} pc;
layout(location=0) flat out float eta;
void main(){
  eta=pc.control.x;
  gl_Position=vec4(gl_VertexIndex==1?3.:-1.,gl_VertexIndex==2?3.:-1.,.5,1.);
}"""
    files={'quad.vert':vs}
    for label,nodes in graphs.items():
        uniform='inputEta' if label=='dynamic' else str(eta)
        files[label+'.frag']="""#version 450
layout(location=0) flat in float inputEta;
layout(location=0) out vec4 outColor;
float response(float cosi,float eta){
"""+glsl(nodes)+"""
}
void main(){
  float i=floor(gl_FragCoord.x)+1024.*floor(gl_FragCoord.y);
  float u=i/1048575.;
  outColor=vec4(response(u,"""+uniform+"""),0.,0.,1.);
}"""
    for file,code in files.items():
        (out/file).write_text(code)
        spv=out/(file+'.spv')
        subprocess.run(['glslc','--target-env=vulkan1.3','-O',str(out/file),'-o',str(spv)],check=True)
        subprocess.run(['spirv-val','--target-env','vulkan1.3',str(spv)],check=True)
    store(out/'graphs.json',dict(metadata=meta,source=hashes,graphs=graphs))

def measure(out):
    report=read(out/'graphs.json')
    eta=report['metadata']['ior']
    ref=C.CDLL(str(out/'ref.dll'))
    ref.sample.argtypes=[C.c_int,C.c_void_p,C.c_float,C.c_void_p]
    ref.sample.restype=None
    u=np.arange(1024**2,dtype='f')/np.float32(1024**2-1)
    target=np.empty_like(u)
    ref.sample(len(u),u.ctypes.data,eta,target.ctypes.data)
    report['samples']=len(u)
    report['cpu']={}
    for name,g in report['graphs'].items():
        y=run(g,cosi=u,eta=np.float32(eta))
        report['cpu'][name]=float(abs(y-target).max())
        assert np.isfinite(y).all() and abs(y-target).max()<1e-6
    lib=C.CDLL(str(out/'bench.dll'))
    I,P,Z=C.c_uint32,C.c_void_p,C.c_uint64
    lib.start_vk.argtypes=[I,I,P,P,Z,Z,P,Z,P,Z,P]
    lib.frame_vk.argtypes=[P,I,I,I,P]
    lib.batch_ns.argtypes=[P,I]
    lib.error_text.restype=C.c_char_p
    uuid=bytes.fromhex(read(x/'EyeAsset02/meta.json')['uuid'])
    quad=bytes(16)+np.arange(3,dtype='<u4').tobytes()
    vs=(out/'quad.vert.spv').read_bytes()
    values=np.empty((len(u),4),'f')
    pc=(C.c_float*16)(eta)
    results={k:[] for k in report['graphs']}
    for name in [*results,*reversed(results)]:
        fs=(out/(name+'.frag.spv')).read_bytes()
        try:
            if lib.start_vk(1024,1024,uuid,quad,len(quad),16,vs,len(vs),fs,len(fs),(Z*5)()):
                raise RuntimeError(lib.error_text())
            gpu=np.zeros(544)
            for _ in gpu:
                if lib.frame_vk(pc,64,0,3,None):raise RuntimeError(lib.error_text())
            assert lib.batch_ns(gpu.ctypes.data,len(gpu))==0
            assert lib.frame_vk(pc,64,0,3,values.ctypes.data)==0
            err=abs(values[:,0]-target)
            assert np.isfinite(err).all() and err.max()<2e-6 and (values[:,3]==1).all()
            results[name].append(dict(bytes=len(fs),max=float(err.max()),mae=float(err.mean()),
                gpu_us=np.percentile(gpu[32:]/1000,[50,95]).tolist(),sha=digest(out/(name+'.frag.spv'))))
        finally:lib.shutdown_vk()
    report['results']=results
    print(report['cpu'],results)
    store(out/'report.json',report)

if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    folder=x/sys.argv[2]
    if sys.argv[1]=='build':prepare(checked_dir(folder),Path(sys.argv[3]),Path(sys.argv[4]))
    else:measure(folder)
