"""Resident geometry and texture probe. Diagnostic output is outside timing."""
from family import *
from bench import CACHE,compile_shader,Face,motion,measure,micro
from ggx import emit
import hashlib,shutil,subprocess

def expressions(t,model):
    strict,_=search(t,{'u':(0.,1.),'a':(1e-6,1.)})
    start='float response(float u,float r){float a=(r*r)*(r*r);\n'
    base=start+emit(t)+'\n}'
    simplified=start+emit(strict)+'\n}'
    parts=[]
    for (i,j),v in zip(model['terms'],model['coeff']):
        term='('+str(v)+')'
        for name,p in [('r',i),('u',j)]:
            if p:term+=('*' if p>0 else '/')+'('+'*'.join([name]*abs(p))+')'
        parts.append(term)
    assert model['power']==-.5
    approx=start+'if(r<0.30||r>0.95){'+emit(t)+'}\nfloat z='+'+'.join(parts)+';return 1./(z*z);}'
    return dict(raw=base,opt=base,strict=simplified,fit=approx)

def scene(src,out,rough):
    meta=json.loads((src/'meta.json').read_text())
    buf=(src/'face.bin').read_bytes()
    assert hashlib.sha256(buf).hexdigest()==meta['hash']
    tail=meta['index_size']
    assert len(rough)==371731 and np.isfinite(rough).all() and rough.min()>.03 and rough.max()<=1
    start=(len(buf)-tail)//16
    assert 16*start==len(buf)-tail
    obj=np.frombuffer(buf,'<f4',count=meta['N']*4,offset=16*(meta['offset']+4*meta['N'])).reshape(-1,4)
    assert np.array_equal(obj[:,3]==1,np.arange(len(obj))<len(rough))
    extra=np.zeros((len(obj),4),'<f4')
    extra[:,0]=.556
    extra[:len(rough),0]=rough
    appended=buf[:-tail]+extra.tobytes()+buf[-tail:]
    meta['hash']=hashlib.sha256(appended).hexdigest()
    (out/'face.bin').write_bytes(appended)
    (out/'meta.json').write_text(json.dumps(meta))
    return start

def audit(out,rough):
    out.mkdir()
    t,sample=extract(out)
    model=json.loads((ROOT/'reports/P06E-formula.json').read_text())['numeric']
    shaders=expressions(t,model)
    src=CACHE/'EyeSeal03'
    offset=scene(src,out,rough)
    old=json.loads((ROOT/'reports/P06D-gpu.json').read_text())
    a=old['parameter']
    saved=old['functions']
    codes=dict(literal=saved['B'],push0=saved['A'],push=saved['A'],literal0=saved['B'],precise=saved['A'],precise0=saved['A'],**shaders)
    base=(src/'face.vert').read_text()
    for file in ('face.dll','frag.spv'):shutil.copyfile(src/file,out/file)
    stats={}
    for key,fn in codes.items():
        new=key in shaders
        code=base.replace('vec3 shade(',fn+'\nvec3 shade(')
        arg='data['+str(offset)+'+gl_VertexIndex].x' if new else 'pc.more.w'
        code=code.replace('a2=.0625;','a2='+arg+';').replace('float d=a2/(3.14159265*pow(1.+nh*nh*(a2-1.),2.));','float d=response(clamp(nh,0.,1.),a2);')
        if key.startswith('precise'):
            code=code.replace('vec3 p=mix(a.xyz','precise vec3 p=mix(a.xyz').replace('gl_Position=vec4','precise vec4 projected=vec4').replace('    int q=int(pc.sun','    gl_Position=projected;\n    int q=int(pc.sun')
        spv=compile_shader(out,key,'vert',code,key in ('raw','push0','literal0','precise0'))
        stats[key]=dict(times=[],sha=hashlib.sha256(spv).hexdigest())
    asm=subprocess.check_output(['spirv-dis',str(out/'push.spv')],text=True)
    assert any('MemberDecorate' in l and ' 5 Offset 80' in l for l in asm.splitlines())
    refs={}
    pixels=np.empty((1080,1920,4),'f')
    def execute(key,diag=False):
        new=key in shaders
        baseline='opt' if new else 'precise' if key.startswith('precise') else 'literal'
        shutil.copyfile(out/(key+'.spv'),out/'vert.spv')
        row=stats[key]
        with Face(out if new else src,out) as f:
            def draw(i,buf=None,value=a):
                pc,first,count=f.controls(motion(i%27),0)
                pc[23]=value
                f.draw((pc,first,count),buf)
            if not diag:
                row['times'].append(measure(f.lib,108,draw))
                assert not f.copies
                return
            row['frames']=[]
            for i in [0,3,9,13,14,19,23]:
                draw(i,pixels)
                assert np.isfinite(pixels).all()
                if key==baseline:refs[baseline,i]=pixels.copy()
                ref=refs[baseline,i]
                delta=abs(pixels-ref)
                hit=(pixels[:,:,3]==1)&(ref[:,:,3]==1)
                row['frames'].append(dict(frame=i,alpha=float(delta[:,:,3].max()),
                    coverage=int(np.count_nonzero(delta[:,:,3])),rgb=float(delta[:,:,:3].max()),
                    interior=float(delta[:,:,:3][hit].max()),mae=float(delta[:,:,:3][hit].mean())))
            if not new:
                draw(0,pixels)
                original=pixels.copy()
                draw(0,pixels,.25)
                row['parameter_response']=float(abs(pixels-original).max())
    for k in ['literal','push0','push','literal0','precise','precise0','opt','raw','strict','fit']:execute(k,True)
    refs.clear()
    rng=np.random.default_rng(53491)
    for i in range(4):
        for k in rng.permutation(list(codes)):execute(k)
    # Paired grid. No baked answers supplied to the fragment program.
    grid={k:fn+'\nfloat evaluate(float ignored,float param){float x=floor(gl_FragCoord.x)/1023.;float y=floor(gl_FragCoord.y)/1023.;return response(x,.30+.65*y);}' for k,fn in shaders.items()}
    grid={k:v.replace('response(','kernelD(').replace('evaluate(','response(') for k,v in grid.items()}
    q=np.arange(1024,dtype='f')/1023
    radii=np.repeat(.30+.65*q,1024)
    truth=sample(np.tile(q,1024),(radii*radii)**2)
    results=micro(out,grid,0.,truth,'raw')
    print({k:([round(r[0],2) for r in v['times']],max(f['alpha'] for f in v['frames']),max(f['interior'] for f in v['frames'])) for k,v in stats.items()})
    print({k:v[0]['max_rel'] for k,v in results.items()})
    report=dict(draw=stats,grid=results,range=[float(rough.min()),float(rough.max())],frames=108,warmup=32)
    (out/'gpu.json').write_text(json.dumps(report,indent=2)+'\n',newline='\n')

if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    audit(Path(sys.argv[1]),np.load(sys.argv[2],allow_pickle=False))
