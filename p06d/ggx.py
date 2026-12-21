from exam import *
import ast,ctypes as C,subprocess,re
CACHE=Path(os.environ['ASR_CACHE'])

def extract(out):
    src=Path(os.environ['ASR_CYCLES'])/'kernel/closure/bsdf_microfacet.h'
    assert hashlib.sha256(src.read_bytes()).hexdigest()=='0f37c0f42f58555c059390cf6a7d6f13d13ab936b66d164323cd08e82936e615'
    text=src.read_text().split('float bsdf_D(const float alpha2, const float cos_NH)')[1].split('\n}')[0]
    block=text.split('  if (')[0]+'  return '+text.rsplit('return ',1)[1]+'\n}'
    cpp="""#include <algorithm>
using std::min;
constexpr float M_PI_F=3.14159265358979323846f;
inline float sqr(float a){return a*a;}
float dist(float alpha2,float cos_NH)
"""+block+"""
extern "C" __declspec(dllexport) void sample(int n,float* x,float* a,float* y){
 for(int i=0;i<n;i++) y[i]=dist(a[i],x[i]);
}"""
    (out/'dist.cpp').write_text(cpp)
    subprocess.run(['cl.exe','/nologo','/O2','/fp:strict','/LD','dist.cpp'],cwd=out,check=True)
    lib=C.CDLL(str(out/'dist.dll'))
    lib.sample.argtypes=[C.c_int]+[C.c_void_p]*3
    lib.sample.restype=None
    def ref(x,a):
        x=np.ascontiguousarray(x,'f')
        a=np.ascontiguousarray(np.broadcast_to(a,x.shape),'f')
        y=np.empty_like(x)
        lib.sample(x.size,x.ctypes.data,a.ctypes.data,y.ctypes.data)
        return y
    env={'alpha2':('input','a'),'cos_NH':('input','u'),'M_PI_F':('const',float(np.float32(np.pi)))}
    def lower(n):
        if isinstance(n,ast.Name):return env[n.id]
        if isinstance(n,ast.Constant):return ('const',float(n.value))
        if isinstance(n,ast.BinOp):return ({ast.Add:'+',ast.Sub:'-',ast.Div:'/',ast.Mult:'*'}[type(n.op)],lower(n.left),lower(n.right))
        if isinstance(n,ast.Call):
            args=list(map(lower,n.args))
            if n.func.id=='sqr':return ('*',args[0],args[0])
            if n.func.id=='min':return ('min',*args)
        raise ValueError(ast.dump(n))
    for k,v in re.findall(r'const float (\w+) = (.*?);',block)+[('final',block.split('return ')[1].split(';')[0])]:
        env[k]=lower(ast.parse(v.replace('1.0f','1.0'),mode='eval').body)
    return env['final'],ref

def emit(t):
    g=graph.dag(t)
    lines=graph.glsl(g).splitlines()
    for i,n in enumerate(g):
        if n['op']=='min':
            x,y=n['args']
            lines[i]=f'float v{i}=min(v{x},v{y});'
    return '\n'.join(lines)

def fit(ref,a):
    rng=np.random.default_rng(6342)
    x=rng.random(2048)
    y=ref(x,a).astype('d')
    v=np.r_[rng.random(4096),0.,1.]
    real=ref(v,a)
    scores=[]
    for power in [1.,.5,-1.,-.5]:
        for degree in range(1,10):
            coef=np.polynomial.polynomial.polyfit(x,y**power,degree).astype('f')
            p=np.polynomial.polynomial.polyval(v.astype('f'),coef)
            if np.any(p<=0):continue
            diff=np.abs(p**(1/power)/real-1)
            scores.append(dict(max_rel=float(diff.max()),power=power,degree=degree,coef=coef.tolist()))
    pick=min(scores,key=lambda s:(s['max_rel']>1e-4,s['degree'],s['max_rel']))
    co=pick['coef']
    code='float p='+str(co[-1])+';\n'
    for c in reversed(co[:-1]):code+=f'p=p*u+({c});\n'
    code+='return '+{1.:'p',.5:'p*p',-1.:'1./p',-.5:'1./(p*p)'}[pick['power']]+';'
    return code,pick,scores

def programs(out):
    meta=json.loads((CACHE/'opt01.json').read_text())
    head=[k['inputs'] for k in meta['head']]
    assert head[1]['Roughness']=='linked' and isinstance(head[0]['Roughness'],float)
    a=float(np.float32(np.float32(head[0]['Roughness'])**2)**2)
    t,ref=extract(out)
    d={'u':(0.,1.),'a':(np.float32(1e-6),np.float32(1))}
    auto,info=search(t,d)
    assert auto!=t
    def manual(n):
        if n[0]=='min':return manual(n[1])
        if n[0] in ('const','input'):return n
        return (n[0],*map(manual,n[1:]))
    approx,pick,scores=fit(ref,a)
    rng=np.random.default_rng(91983)
    x=rng.random(131072,dtype='f')
    p=rng.uniform(1e-6,1,len(x)).astype('f')
    cpu=ref(x,p)
    for n in (t,auto):
        assert identical(cpu,evaluate(n,dict(u=x,a=p))[n]).all()
    assert search(t,dict(d,u=(-2.,2.)))[0]==t
    special=ref(BOUND,a)
    test=np.r_[x,np.float32(0),np.float32(1),np.nextafter(np.float32(1),np.float32(0))]
    diff=np.abs(np.polynomial.polynomial.polyval(test,np.array(pick['coef'],'f'))**(1/pick['power'])/ref(test,a)-1.)
    stats=dict(head=head,parameter=a,discovery=info,candidates=scores,pick=pick,
               test_max_relative=float(diff.max()),dynamic_exact=len(x),exceptional=[str(b) for b in special])
    return a,ref,dict(A=emit(t),B=emit(t),C=emit(manual(t)),D=emit(auto),E=approx),stats

if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    print(programs(Path('local'))[3]['pick'])
