"""Source, numeric, and mixed discovery. Source constants and numeric predictions kept separate."""
from search import *
import sys,json,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'p06d'))
from ggx import extract,search
import sympy as sp
u,r=sp.symbols('u r',positive=True)

def symbolic(n):
    if n[0]=='input':return {'a':r**4,'u':u}[n[1]]
    if n[0]=='const':
        c=n[1]
        return sp.pi if c==float(np.float32(np.pi)) else sp.Rational(c)
    a,b=map(symbolic,n[1:])
    return {'+':lambda:a+b,'-':lambda:a-b,'*':lambda:a*b,'/':lambda:a/b}[n[0]]()

def source(t):
    v,trace=search(t,{'a':(1e-6,1.),'u':(0.,1.)})
    target=symbolic(v)
    # Verify sign of the base on the physical domain by substituting u²=1/(1+z).
    z=sp.Symbol('z',positive=True)
    answers=[]
    for p in POWERS:
        expr=sp.powdenest(target**sp.Rational(p))
        for f in expr.atoms(sp.Abs):
            arg=f.args[0]
            sign=sp.factor(arg.subs(u,1/sp.sqrt(1+z)))
            if sign.is_positive:expr=expr.subs(f,arg)
            elif sign.is_negative:expr=expr.subs(f,-arg)
        if expr.is_polynomial(u):
            answers.append((sp.degree(expr,u),p,sp.expand(expr)))
    degree,p,expr=min(answers)
    assert sp.cancel(expr**(1/sp.Rational(p))-target)==0
    return target,dict(power=p,degree=int(degree),transformed=str(expr),nodes=trace['after'])

def numeric(sample,hint=None):
    rng=np.random.default_rng(19077)
    radii=np.linspace(.30,.74,12)
    programs=[]
    for value in radii:
        x=rng.random((1,576))
        y=sample(x[0],value**4).astype(float)
        options=[]
        for d,p in itertools.product(range(1,6),POWERS):
            if hint and (d,p)!=(hint['degree'],hint['power']):continue
            try:options.append(fit(x,y,p,[(j,) for j in range(d+1)],Counter(),True))
            except ValueError:pass
        ok=[v for v in options if v['dev']<EPS]
        programs.append(min(ok,key=lambda v:(len(v['terms']),max(v['terms']),v['dev'])))
    a=programs[0]
    assert all(v['power']==a['power'] and v['terms']==a['terms'] for v in programs)
    # Learn coefficients over a general one-dimensional signed dictionary.
    learned=[]
    for degree,values in zip(a['terms'],zip(*(v['coeff'] for v in programs))):
        candidates=[]
        for size in range(1,4):
            for powers in itertools.combinations(range(-5,6),size):
                M=radii[:,None]**powers
                c=np.linalg.lstsq(M[:8],values[:8],rcond=None)[0]
                err=float(max(abs(M[8:]@c/values[8:]-1)))
                candidates.append((err>=EPS,size,err,powers,c))
        bad,size,err,powers,c=min(candidates,key=lambda v:v[:3])
        assert not bad
        learned.extend((i,degree[0],float(k)) for i,k in zip(powers,c))
    return dict(power=a['power'],terms=[list(k[:2]) for k in learned],coeff=[k[2] for k in learned],
                fitted=radii.tolist(),degrees=[d[0] for d in a['terms']])

def recognize(model):
    constants=[sp.Integer(1),sp.pi,sp.E,sp.Integer(2),sp.Integer(3)]
    library=[s*c**p for c,s,p in itertools.product(constants,[-1,1],map(sp.Rational,POWERS))]
    expr=0
    for (i,j),c in zip(model['terms'],model['coeff']):
        dist,k=min(((abs(float(b)-c),b) for b in library),key=lambda x:x[0])
        if dist>1e-4:raise ValueError('no match')
        expr+=k*r**i*u**j
    return sp.factor(expr**(1/sp.Rational(model['power'])))

def generate(folder):
    tree,sample=extract(folder)
    num=numeric(sample)
    target,hint=source(tree)
    mix=numeric(sample,hint)
    result=dict(numeric=num,source=hint,mixed=mix,raw=str(target))
    for obj in (num,mix):
        form=recognize(obj)
        obj.update(formula=str(form),real_equal=bool(sp.cancel(form-target)==0))
        assert obj['real_equal']
    return result,sample

def check(data,sample,seed):
    rng=np.random.default_rng(seed)
    result={}
    for key,X in [('held',np.array([rng.uniform(.78,.95,32768),rng.random(32768)])),
                  ('edges',np.array(list(itertools.product([.01,.03,.1,.3,.78,.95,1.],
                                        [0.,1e-8,.5,.999,np.nextafter(np.float32(1),np.float32(0)),1.]))).T)]:
        y=sample(X[1],X[0]**4)
        assert np.isfinite(y).all()
        pred=predict(data['numeric'],X)
        direct=sp.lambdify((r,u),recognize(data['numeric']),'numpy')(*X)
        result[key]={}
        for name,v in [('fitted',pred),('recognized',direct)]:
            err=abs(v/y-1)
            result[key][name]=dict(mean=float(err.mean()),maximum=float(err.max()))
    return result

if __name__=='__main__':
    out=Path(sys.argv[1])
    out.mkdir()
    data,sample=generate(out)
    print(data['numeric'],data['source'])
    (out/'formula.json').write_text(json.dumps(data,indent=2)+'\n',newline='\n')
