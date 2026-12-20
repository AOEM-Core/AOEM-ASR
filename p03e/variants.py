from discover import field,transform
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p03d'))
from match_d import *
import fit_d,match_d
E=x/'E01'
def design_e(o,ops):
    return np.column_stack([np.ones(len(o))]+[(transform(field(o,key),p,f)*o[:,9:18:4]).sum(1) for key,p,f in ops])
def term_e(op):
    (a,b,c,r,u,s),p,f=op
    v='nvl'
    z=f'({v[b]}+({r}.)*{v[c]})'
    if u:z='unit('+z+')'
    h=f'clamp({s}.*dot({v[a]},{z}),0.,1.)'
    if f=='exp':return f'exp({p}*({h}-1.))'
    if f=='rational':return f'(1./(1.+{p}*(1.-{h})))'
    if f=='continuous':return f'pow({h},{p})'
    def mult(k):
        if k==1:return h
        return 'sq('+mult(k//2)+')'+('*'+h if k%2 else '')
    return '('+mult(int(p))+')'
def paths(n):
    if n=='p03':return base
    return E/n
def data(n):
    if n=='p03':return (base/'scene.bin').read_bytes()
    return match_d.scene(n)
match_d.D=E
def player(n,timing=False):
    lib=x/'Stamp01/single.dll' if timing else base/'draw.dll'
    return Player(meta,data(n),lib,(paths(n)/'vert.spv').read_bytes(),(base/'frag.spv').read_bytes())
def build():
    fit=Fit()
    fit_d.D=E
    fit_d.term=term_e;fit_d.design=design_e
    for f,r in read(E/'recipes.json').items():fit.build(f,r['ops'])
def choose():
    rng=np.random.default_rng(73268)
    poses=[]
    for i in range(6):
        for j in range(12):poses.append([12+i,12+(i+1)%6,*rng.uniform([.05,-29,-150,.15],[.95,29,150,1.95]).tolist()])
    pred=[]
    pix=np.empty((480,640,4),'<f4')
    for n in ['dyadic','continuous','rational','exp','multiply']:
        with player(n) as p:
            frame=[]
            for pose in poses:
                p.render(pose,mode=3,dst=pix.ctypes.data)
                frame.append(pix[110:380:4,110:530:4,:3].copy())
            pred.append(frame)
    variance=np.var(pred,axis=0).mean(3)
    info=np.quantile(variance,.98,axis=(1,2))
    rand=[i*12+int(rng.integers(12)) for i in range(6)]
    active=[i*12+int(np.argmax(info[i*12:i*12+12])) for i in range(6)]
    jobs=[]
    for label,idx in [('active',active),('random',rand)]:
        for k,t in enumerate(idx):
            i,j,u,y,l,g=poses[t]
            jobs.append([label+str(k),i,j,u,y,l,88000+k,label,g])
    store(E/'design.json',dict(poses=poses,info=info.tolist(),random=rand,active=active,jobs=jobs))
    print(active,rand)
if __name__=='__main__':build();choose()
