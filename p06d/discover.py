"""One-operator cuts, behavior filtering, guard inference and binary32 refutation."""
import itertools,json,math,time,hashlib
from pathlib import Path
import numpy as np
import z3 as z

F=z.Float32()
ZERO=z.FPVal(0.,F)
ops={'+':np.add,'-':np.subtract,'*':np.multiply,'/':np.divide,'abs':np.abs,
     'sqrt':np.sqrt,'>':np.greater,'select':np.where,'min':np.minimum,'max':np.maximum}
LIMIT=np.finfo('f').max
BOUND=np.array([0.,-0.,1.,-1.,np.inf,-np.inf,np.nan,LIMIT,-LIMIT,1.e-45,-1.e-45,1.e-30,1.e30],dtype='f')

def nodes(t):
    out={}
    def visit(n):
        if n in out:return
        if n[0] not in ('input','const'):
            for child in n[1:]:visit(child)
        out[n]=len(out)
    visit(t)
    return out

def abstract(t):
    slots={}
    def rec(n):
        if n[0] in ('const','input'):
            return (n[0],slots.setdefault(n,len(slots)))
        return (n[0],*map(rec,n[1:]))
    return rec(t)

def evaluate(tree,inputs):
    vals={}
    with np.errstate(all='ignore'):
        for n in nodes(tree):
            op=n[0]
            if op=='input':v=inputs[n[1]]
            elif op=='const':v=np.float32(n[1])
            else:v=ops[op](*(vals[k] for k in n[1:]))
            vals[n]=v
    return vals

def identical(a,b):
    a,b=np.broadcast_arrays(a,b)
    return (a==b)&(np.signbit(a)==np.signbit(b)) | (np.isnan(a)&np.isnan(b))

def intervals(t,domain):
    # Intervals enclose finite rounded binary32 values. None denotes unknown.
    result={}
    with np.errstate(all='ignore'):
        for n in nodes(t):
            op=n[0];v=None
            if op=='input':
                lo,hi=map(np.float32,domain[n[1]])
                if not np.isfinite([lo,hi]).all() or lo>hi:raise ValueError('domain')
                v=(lo,hi)
            elif op=='const':v=(np.float32(n[1]),)*2
            elif all(result[q] is not None for q in n[1:]):
                a=[result[q] for q in n[1:]]
                if op=='select':
                    v=a[1] if a[0][0] else a[2] if not a[0][1] else None
                elif not (op=='/' and a[1][0]<=0<=a[1][1]):
                    p=[ops[op](*x) for x in itertools.product(*a)]
                    if (op=='abs' or (op=='*' and n[1]==n[2])) and a[0][0]<=0<=a[0][1]:
                        p=[np.float32(0),max(p)]
                    if np.isfinite(p).all():v=(min(p),max(p))
            result[n]=v
    return result

def guards(n,ranges):
    out=[]
    for i,k in enumerate(n[1:]):
        pair=ranges[k]
        if pair is None:continue
        lo,hi=pair
        if k[0]=='>':
            if lo==hi:out.append(('bool',i,bool(lo)))
            continue
        out.append(('finite',i))
        if lo>0:out.append(('positive',i))
        if hi<0:out.append(('negative',i))
        if hi<0 or lo>0:out.append(('nonzero',i))
        if lo>=0:out.append(('ge0',i))
        # For zero endpoints only trust signed bounds at leaves.
        if lo>0 or (k[0] in ('input','const') and lo==0 and not np.signbit(lo)):
            out.append(('plus',i))
        if hi<=1:out.append(('le1',i))
        for j,q in enumerate(n[1:]):
            if i!=j and ranges[q] is not None and q[0]!='>' and lo>ranges[q][1]:
                out.append(('gt',i,j))
            if i!=j and ranges[q] is not None and q[0]!='>' and hi<=ranges[q][0] and ranges[q][0]>0:
                out.append(('ordered',i,j))
    return out

def prove(op,rhs,conditions):
    # Universally quantify the cut inputs by looking for any falsifying assignment.
    xs=[z.FP('u'+str(i),F) for i in range(3 if op=='select' else 1 if op in ('abs','sqrt') else 2)]
    if op=='select':xs[0]=z.Bool('condition')
    first=xs[0];second=xs[-1]
    funcs={'abs':z.fpAbs,'sqrt':lambda v:z.fpSqrt(z.RNE(),v),'>':z.fpGT,
           'select':z.If,'min':z.fpMin,'max':z.fpMax,'+':lambda a,b:a+b,
           '-':lambda a,b:a-b,'*':lambda a,b:a*b,'/':lambda a,b:a/b}
    lhs=funcs[op](*xs)
    target=xs[rhs] if type(rhs)==int else z.BoolVal(rhs) if type(rhs)==bool else z.FPVal(float(rhs),F)
    solver=z.Solver();solver.set(timeout=400)
    for tag,i,*rest in conditions:
        u=xs[i]
        if tag=='bool':solver.add(u==rest[0]);continue
        if tag=='ordered':
            v=xs[rest[0]]
            solver.add(u<=v,v>ZERO)
            continue
        if tag=='gt':solver.add(z.fpGT(u,xs[rest[0]]));continue
        solver.add({'positive':u>ZERO,'negative':u<ZERO,'nonzero':z.Not(z.fpIsZero(u)),
                    'ge0':u>=ZERO,'le1':u<=z.FPVal(1.,F),'plus':z.And(u>=ZERO,z.Not(z.fpIsNegative(u))),
                    'finite':z.And(z.Not(z.fpIsNaN(u)),z.Not(z.fpIsInf(u)))}[tag])
    solver.add(lhs!=target)
    state=solver.check()
    if state==z.unsat:return True,None
    if state==z.unknown:return False,'unknown'
    return False,[str(solver.model().eval(v,model_completion=True)) for v in xs]

def candidates(n):
    if n[0]=='>':return [True,False]
    return list(range(int(n[0]=='select'),len(n)-1))+['0','1','-1']

def search(t,domain,bank=None):
    tic=time.perf_counter()
    rng=np.random.default_rng(813)
    obs=evaluate(t,{k:rng.uniform(a,b,96).astype('f') for k,(a,b) in domain.items()})
    bounds=intervals(t,domain)
    mapping={};accepted={};fail=[];trials=redundant=0
    for n in nodes(t):
        op=n[0]
        if op in ('input','const'):
            mapping[n]=n;continue
        mapping[n]=(op,*(mapping[k] for k in n[1:]))
        known=guards(n,bounds)
        if bank is not None:
            options=[(r['rhs'],r) for r in bank if r['op']==op and all(tuple(g) in known for g in r['if'])]
        else:options=[(rhs,None) for rhs in candidates(n)]
        for rhs,rule in options:
            trials+=1
            other=obs[n[rhs+1]] if type(rhs)==int else np.float32(rhs)
            if not identical(obs[n],other).all():continue
            if rule is None:
                for condition in [(),*((g,) for g in known)]:
                    ok,ce=prove(op,rhs,condition)
                    if ok:
                        rule=dict(op=op,rhs=rhs,**{'if':condition},type='Bool' if op=='>' else 'Float32',
                                  method='cut enumeration + guards',proof='Z3 UNSAT, RNE, signed zero distinct, NaN payload ignored',
                                  dependencies=[],source='Cycles training cut',cost=None)
                        break
                    fail.append(dict(op=op,rhs=rhs,guard=condition,witness=ce))
                if not rule:continue
            key=json.dumps(rule,sort_keys=True)
            redundant+=key in accepted
            accepted[key]=rule
            mapping[n]=mapping[n[rhs+1]] if type(rhs)==int else ('const',rhs)
            break
    return mapping[t],dict(rules=list(accepted.values()),counterexamples=fail,duplicate=redundant,
        trials=trials,ms=(time.perf_counter()-tic)*1000,before=len(mapping),after=len(nodes(mapping[t])))

def load(file,sha):
    data=file.read_bytes()
    if hashlib.sha256(data).hexdigest()!=sha:raise ValueError('digest')
    bank=json.loads(data)
    assert bank['format']=='ASR-MRB-0.1'
    for r in bank['rules']:
        if not prove(r['op'],r['rhs'],r['if'])[0]:raise ValueError('proof replay')
    return bank['rules']
