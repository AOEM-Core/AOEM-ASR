"""Search a constrained grammar. Candidate fitness uses measured Cycles pixels, never the blind split."""
from common import *
import subprocess,itertools
fixed=['one','f','f4','nl','h4','h24','h64','f:nl','f:h4','f:h24','f:h64']

def apply(chain,a):
    for p in chain:
        if isinstance(p,str):
            k=int(p[-1]);a=k*a/(1+(k-1)*a)
        else:a=a**p
    return a

def code(chain,a):
    for p in chain:
        if isinstance(p,str):
            k=int(p[-1]);a=f'({k}.*{a}/(1.+{k-1}.*{a}))'
        else:a=f'pow({a},{p}.)'
    return a

def basis(s,graph):
    f=1-s[:,0]
    fields={'one':np.ones(len(f)),'f':f,'f2':f**2,'f4':f**4,'f5':f**5}
    expressions={'one':'1.','f':'f','f2':'f*f','f4':'pow(f,4.)','f5':'pow(f,5.)'}
    nl=s[:,1::3];h=s[:,2::3];power=s[:,3::3];vis=np.clip(nl+.5,0,1)
    u=np.maximum(0,nl)
    terms={'nl':(u,'u'),'soft':(np.clip(nl*.65+.35,0,1),'clamp(d*.65+.35,0.,1.)'),
           'keyAP':(apply(graph['key']['chain'],u),code(graph['key']['chain'],'u')),
           'halfAP':(vis*apply(graph['half']['chain'],h),'vis*'+code(graph['half']['chain'],'h'))}
    for p in (2,4,12,16,24,32,48,64,96):
        terms['h'+str(p)]=(vis*h**p,f'vis*pow(h,{p}.)')
    for b in (4,12,32):
        terms['rat'+str(b)]=(vis/(1+b*(1-h*h))**2,f'vis/pow(1.+{b}.*(1.-h*h),2.)')
    for term,(val,formula) in terms.items():
        scalar=(val*power).sum(1)
        for prefix,g,w in [('',1,''),('f:',f,'f*'),('v:',1-f,'(1.-f)*')]:
            fields[prefix+term]=g*scalar
            expressions[prefix+term]=w+'('+formula+')'
    return list(fields),np.array(list(fields.values())).T,expressions

def grow(X,y,names):
    # Calibration-space preselection only. Strict train/selection separation is at the image level.
    G=X.T@X/len(X);C=X.T@y/len(X)
    G+=np.eye(len(G))*.0001
    ids={n:i for i,n in enumerate(names)}
    records={}
    def evaluate(terms,action,parent):
        key=tuple(sorted(terms))
        if not key or key in records:return
        idx=[ids[t] for t in key]
        A=G[np.ix_(idx,idx)];B=C[idx]
        # Clipped ridge initialization and projected refinement. Finalists are refit by NNLS.
        w=np.maximum(0.,np.linalg.solve(A,B))
        for _ in range(12):
            w=np.maximum(0.,w+(B-A@w)/np.diag(A)[:,None]/len(idx))
        score=float(np.sum(w*(A@w-2*B))+len(idx)*1.e-8)
        records[key]=dict(program=list(key),score=score,action=action,parent=list(parent))
    seed=('one','nl','h24')
    evaluate(seed,'seed',())
    frontier=[seed]
    for _ in range(4):
        for old in frontier:
            for term in old:
                if term=='one':continue
                sub=set(old)-{term}
                evaluate(sub,'delete',old)
                for new in names:
                    if new not in old:evaluate(sub|{new},'replace',old)
            for new in names:
                if new not in old:evaluate(set(old)|{new},'add',old)
        frontier=sorted(records,key=lambda k:records[k]['score'])[:4]
    return sorted(records.values(),key=lambda r:r['score'])

def render_shader(ops,B,formulas,light,gate,graph):
    source=(repo/'p03/surface.vert').read_text(encoding='utf8')
    assert len(ops)==len(B)
    def coeff(row):
        return 'vec3('+','.join(f'{q:.10e}' for q in row)+')'
    amb=[];lit=[]
    for term,w in zip(ops,B):
        target=amb if term in ('one','f','f2','f4','f5') else lit
        target.append('('+formulas[term]+')*'+coeff(w))
    shader="""vec3 reflectance(vec3 n,vec3 v,vec3 l,float f){
    float d=dot(n,l), u=max(0.,d), vis=clamp(d+.5,0.,1.);
    float h=clamp(dot(n,normalize(v+l)),0.,1.);
    return """+' +\n         '.join(lit or ['vec3(0.)'])+""";
}
vec3 glossy(int b,vec3 n,vec3 v,vec2 cs,float gain) {
    float f=1.-clamp(dot(n,v),0.,1.);
    return """+' +\n         '.join(amb or ['vec3(0.)'])+"""
         +1.93*gain*reflectance(n,v,rotateSun(KEY,cs),f)
         +.68*reflectance(n,v,rotateSun(FILL,cs),f)
         +1.05*reflectance(n,v,rotateSun(RIM,cs),f);
}
"""
    s=source[:source.index('vec4 lobe(')]+shader+source[source.index('float ambientOral'):]
    # Smooth difference of norms maps all real x into [0,1] in exact arithmetic.
    if light=='soft':
        s=s.replace('vec3 frac=clamp(raw,0.,1.);','vec3 frac=.5*(1.+sqrt(raw*raw+.0004)-sqrt((1.-raw)*(1.-raw)+.0004));')
    if light in ('prior','blend'):
        v=code(graph['key']['chain'],'ku')
        mu=graph['key']['medians']; frac=f'vec3({mu[0]:.9f}+{mu[-1]-mu[0]:.9f}*{v})'
        if light=='blend':frac='mix(clamp(raw,0.,1.),'+frac+',.08)'
        s=s.replace('vec3 frac=clamp(raw,0.,1.);','float ku=clamp(dot(n,rotateSun(KEY,rot.zw)),0.,1.);\n    vec3 frac='+frac+';')
    g={'orig':'align*align/(1.+abs(gain-1.))','wide':'align/(1.+abs(gain-1.))','omit':'0.','broad':'1./(1.+abs(gain-1.))'}[gate]
    s=s.replace('align*align/(1.+abs(gain-1.))',g)
    return s

def compile_shader(src,out):
    out.write_text(src,encoding='utf8')
    subprocess.run(['glslc.exe','--target-env=vulkan1.3','-O',str(out),'-o',str(out.with_suffix('.spv'))],check=True)
    subprocess.run(['spirv-val.exe','--target-env','vulkan1.3',str(out.with_suffix('.spv'))],check=True)
    return digest(out.with_suffix('.spv'))

def run(out):
    checked_dir(out)
    graph=read(x/'graph.json')
    samples=np.load(x/'Samples/train.npz')
    names,X,expr=basis(samples['s'],graph)
    y=samples['g'].astype(np.float64)
    population=grow(X,y,names)
    store(out/'population.json',population)
    # Keep multiple sizes and force a real-device trial for both APFL proposals.
    short=[]
    for record in population:
        terms=record['program']
        if any(len(set(terms)^set(other))<2 for other in short):continue
        short.append(terms)
        if len(short)==4:break
    for limit in [3,4]:
        cut=next(r['program'] for r in population if len(r['program'])<=limit)
        if cut not in short:short.append(cut)
    for term in ['halfAP','keyAP']:
        pick=next((r['program'] for r in population if any(t.endswith(term) for t in r['program'])),['one',term])
        if pick not in short:short.append(pick)
    store(out/'shortlist.json',short)
    def fit(ops):
        return nonnegative(X[:,[names.index(t) for t in ops]],y)
    hand=np.array([[.009,.008,.008],[.001,.001,.001],[.001]*3,[.003,.0025,.002], [.001]*3,[.005]*3,[.001]*3]+[[0.]*3]*4)
    entries={}
    def add(name,ops,w,l='hard',gate='orig'):
        dest=checked_dir(out/name)
        src=render_shader(ops,w,expr,l,gate,graph)
        spv=compile_shader(src,dest/'vert.vert')
        entries[name]=dict(terms=ops,params=w.tolist(),light=l,gate=gate,spv=spv,size=(dest/'vert.spv').stat().st_size)
    add('manual',fixed,hand)
    add('fit',fixed,fit(fixed))
    for i,ops in enumerate(short):
        w=fit(ops)
        for kind in ('hard','soft'):
            add(f's{i}_{kind}',ops,w,kind)
        if i==0:
            for gate in ['wide','omit','broad']:add(f's0_{gate}',ops,w,'soft',gate)
            for k in ['prior','blend']:add('s0_'+k,ops,w,k)
    # Also measure the unmodified P03 program under identical inputs.
    original=checked_dir(out/'p03')
    spv=compile_shader((repo/'p03/surface.vert').read_text(encoding='utf8'),original/'vert.vert')
    assert spv==digest(p3/'VK02/vert.spv')
    entries['p03']=dict(terms=fixed,params=read(p3/'Fit02/fit.json')['lobes'],light='hard',gate='orig',spv=spv,size=(original/'vert.spv').stat().st_size)
    store(out/'programs.json',entries)
    print(len(population),'proposals',len(entries),'compiled',len(set(r['spv'] for r in entries.values())),'distinct binaries')
    print(short)
if __name__=='__main__':run(x/sys.argv[1])
