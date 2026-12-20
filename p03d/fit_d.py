from data_d import *
from itertools import combinations
from search import apply,code
from runtime import Surface
graph=read(D/'apfl.json')
def grammar():
    vs=['n','v','l']
    for a,b in combinations(vs[:],2):
        for sign in ['+','-']:vs.append(a+sign+b)
    return [(a,b,s,k) for a,b in combinations(vs,2) for s in [1,-1] for k in range(5)]
def term(t):
    a,b,s,k=t
    def vec(z):return z if len(z)==1 else f'unit({z})'
    z=f'clamp({s}.*dot({vec(a)},{vec(b)}),0.,1.)'
    if isinstance(k,str):return code(graph[k]['chain'],z)
    for _ in range(k):z='sq('+z+')'
    return z
def design(o,ops):
    L=o[:,6:18].reshape(-1,3,4)
    m={'n':o[:,None,:3],'v':o[:,None,3:6],'l':L[:,:,:3]}
    def vec(z):
        if z not in m:
            a=m[z[0]]+(1 if z[1]=='+' else -1)*m[z[2]]
            m[z]=a/np.maximum(1.e-6,np.linalg.norm(a,axis=2,keepdims=True))
        return m[z]
    cols=[np.ones(len(o))]
    for a,b,s,k in ops:
        d=np.clip(s*(vec(a)*vec(b)).sum(2),0,1)
        val=apply(graph[k]['chain'],d) if isinstance(k,str) else d**(2**k)
        cols.append((val*L[:,:,3]).sum(1))
    return np.stack(cols,1)
def propose(obs):
    ops=grammar()
    X=design(obs[::8],ops)
    Y=obs[::8,18:]
    weight=1+3*(Y.mean(1)>=np.percentile(Y.mean(1),90))
    G=X.T@(weight[:,None]*X)/len(Y)+np.eye(X.shape[1])*.0001
    C=X.T@(weight[:,None]*Y)/len(Y)
    states={(0,):0};beam=list(states)
    for _ in range(4):
        layer={}
        for parent in beam:
            for k in range(1,len(X[0])):
                if k in parent:continue
                ids=tuple(sorted((*parent,k)))
                if ids in layer:continue
                A=G[np.ix_(ids,ids)];B=C[list(ids)]
                w=np.maximum(0,np.linalg.solve(A,B))
                layer[ids]=float((w*(A@w-2*B)).sum())
        beam=sorted(layer,key=layer.get)[:3]
        states.update(layer)
        yield [ops[i-1] for i in beam[0][1:]],len(states)
def shader(ops,w):
    def rgb(c):return 'vec3('+','.join(f'{z:.10e}' for z in c)+')'
    expr=' + '.join(term(t)+'*'+rgb(b) for t,b in zip(ops,w[1:]))
    block="""float sq(float x){return x*x;}
vec3 unit(vec3 x){return x/max(length(x),1e-6);}
vec3 evalLight(vec3 n,vec3 v,vec3 l){return """+expr+""";}
vec3 glossy(int b,vec3 n,vec3 v,vec2 cs,float gain){
return """+rgb(w[0])+"""+1.93*gain*evalLight(n,v,rotateSun(KEY,cs))
+.68*evalLight(n,v,rotateSun(FILL,cs))+1.05*evalLight(n,v,rotateSun(RIM,cs));}
"""
    src=(repo/'p03/surface.vert').read_text()
    return src[:src.index('vec4 lobe(')]+block+src[src.index('float ambientOral'):]
class Fit:
    def __init__(self):
        d=np.load(D/'obs.npz')
        self.o=d['obs']
        self.rig=d['rig']
        self.lights=d['lamps']
        m=Surface(p2/'Surface01',p2/'Rig02',p2/'Anchor01')
        face=m.tri[m.ranges[1][0]:].reshape(-1,3)
        self.obs=[]
        for i in range(6):
            front=d[f'{i}_0']
            mapped=fill(front[:,:4],front[:,4]>0,face)
            front[~mapped,:4]=0
            self.obs.append([front,d[f'{i}_-30'],d[f'{i}_30']])
    def build(self,name,ops):
        dest=checked_dir(D/name)
        X=design(self.o,ops)
        w=nonnegative(X,self.o[:,18:])
        wet=np.zeros((6,len(self.rig[0]),4),'<f4')
        views=np.zeros_like(wet)
        for i,(front,left,right) in enumerate(self.obs):
            n=self.rig[i,:,3:]
            def pred(y):
                o=np.c_[n,np.tile(np.r_[camera(y),self.lights],(len(n),1))]
                return design(o,ops)@w
            f=pred(0)
            # Independently estimate global wet gain and local modulation, regularized near dark pixels.
            mask=(front[:,3]>.5)&(front[:,4]>0)
            gain=np.clip((f[mask]*front[mask,:3]).sum(0)/(1.e-9+(f[mask]**2).sum(0)),.4,1.8)
            local=(front[:,:3]*f+.00004*gain)/(f*f+.00004)
            scale=wet[i,:,:3]=np.clip(local,.18,2.5)
            wet[i,:,3]=front[:,3]
            views[i,:,2]=np.clip((front[:,:3]-f*scale).mean(1),-.008,.008)*front[:,4]
            for k,(yaw,a) in enumerate([(-30,left),(30,right)]):
                valid=(n@camera(yaw)>.15)&(n@camera(0)>.15)
                delta=a[:,:3]-front[:,:3]-(pred(yaw)-f)*scale
                views[i,:,k]=np.clip(delta.mean(1),-.016,.016)*valid*a[:,4]*front[:,4]
        hashes={}
        for key,arr in [('wet',wet),('views',views)]:
            assert np.isfinite(arr).all()
            (dest/key).write_bytes(arr.tobytes())
            hashes[key]=digest(dest/key)
        h=compile_shader(shader(ops,w),dest/'vert.vert')
        store(dest/'params.json',dict(ops=ops,expressions=list(map(term,ops)),weights=w.tolist(),spv=h,**hashes))
        print(name,ops,flush=True)
if __name__=='__main__':
    fit=Fit()
    programs=list(propose(fit.o))
    store(D/'proposals.json',programs)
    for k,(ops,_) in enumerate(programs):fit.build('raw'+str(k+1),ops)
    for var in ['half','key']:
        t=('n','v+l' if var=='half' else 'l',1,var)
        fit.build(var,[t])
        fit.build(var+'Mix',programs[1][0]+[t])
