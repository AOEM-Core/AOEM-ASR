"""Local silhouette diagnostic and endpoint-preserving radial motion experiment."""
import subprocess,shutil
from ablate import *
from run import Face

def diagnostic(out):
    out.mkdir()
    cache=Path(os.environ['ASR_CACHE'])
    src=cache/'EyeSeal03'
    m=json.loads((src/'meta.json').read_text())
    n=m['N']
    a=np.memmap(src/'face.bin',mode='r',dtype='f',shape=(m['offset']+5*n,4))
    pos=a[1028+8*n:1028+9*n,:3]
    eyes=pos[a[m['offset']+4*n:,3]==8]
    def center(q):
        c=np.linalg.lstsq(np.c_[2*q,np.ones(len(q))],(q*q).sum(1),rcond=None)[0][:3]
        return 'vec3('+','.join(map(str,c))+')'
    centers='p.x>0.?'+center(eyes[eyes[:,0]>0])+':'+center(eyes[eyes[:,0]<0])
    text=(src/'face.vert').read_text()
    block="""
    vec3 center=POSITION;
    if(s==0 && e>=3 && t>0. && t<1. && ind.w!=8.){
        float ra=length(a.xyz-center),rb=length(b.xyz-center);
        float w=1.-smoothstep(15.,19.,max(ra,rb));
        p+=pc.more.w*w*normalize(p-center)*(mix(ra,rb,geomT)-length(p-center));
    }
    gl_Position=vec4(dot(p.xy-vec2(.5,-55.),pc.view.xy)/208.,(806.-p.z)/117.,.5-dot(v,p)*.002,1.);
    pixel=vec4(float(ind.w==8.),0.,0.,1.);
}
"""
    (out/'lid.vert').write_text(text.split('    if(ind.w==8.')[0]+block.replace('POSITION',centers))
    for file in ('frag.spv','face.dll'):shutil.copyfile(src/file,out/file)
    subprocess.run(['glslc','--target-env=vulkan1.3','-O','lid.vert','-o','vert.spv'],cwd=out,check=True)
    subprocess.run(['spirv-val','--target-env','vulkan1.3','vert.spv'],cwd=out,check=True)
    buf=np.empty((1080,1920,4),'f')
    rows=[]
    with Face(src,out) as f:
        for i in range(17):
            a,_=layers(p3/'EyeBlind02'/f'b{i}.exr')
            mask=a['Object Index.X']==8
            counts=[]
            for weight in (0.,.5,1.):
                pc,start,count=f.controls(motion(i),0)
                pc[23]=weight
                f.draw((pc,start,count),buf)
                hit=buf[:,:,0]>.5
                counts.append([int((hit&~mask).sum()),int((~hit&mask).sum())])
            if motion(i)[2] in (0.,1.):assert counts[0]==counts[-1]
            rows.append([i,int(mask.sum()),counts])
    for ids in [range(13),range(13,16)]:
        print(np.sum([rows[i][-1] for i in ids],axis=0))
    (out/'lid.json').write_text(json.dumps(rows)+'\n',newline='\n')

if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    diagnostic(Path(sys.argv[1]))
