"""Compose certified cuts, then independently challenge the composite."""
from family import ROOT
from exam import bank as frozen
from discover import search,nodes
import z3 as z
import json,itertools,time
from collections import Counter
import numpy as np

def challenge(lhs,rhs,guards):
    solver=z.Solver()
    solver.set(timeout=1000)
    solver.add(*guards,lhs!=rhs)
    state=solver.check()
    if state==z.unknown:return 'timeout' if 'timeout' in solver.reason_unknown() else 'unknown'
    return 'counterexample' if state==z.sat else 'proved'

def combine(rules):
    x,y=z.FPs('x y',z.Float32())
    positive=z.And(x>=0,z.Not(z.fpIsNegative(x)))
    X,Y=('input','x'),('input','y')
    previous=[X,Y]
    made=[]
    def expr(t):
        op=t[0]
        if op=='const':return z.BoolVal(t[1])
        if op=='input':return x if t[1]=='x' else y
        return {'abs':z.fpAbs,'>':z.fpGT,'select':z.If}[op](*map(expr,t[1:]))
    for depth in range(1,5):
        current=[]
        for t in previous:
            for n in [('abs',t),('select',('>',X,Y),t,Y)]:
                current.append(n)
                reduced,trace=search(n,{'x':(0.,1.),'y':(-2.,-1.)},rules)
                deps=[rules.index(v) for v in trace['rules']]
                if len(deps)<3:continue
                lhs,rhs=expr(n),expr(reduced)
                guards=[positive,x>y]
                if challenge(lhs,rhs,guards)!='proved':continue
                if challenge(lhs,rhs,[])!='counterexample':continue
                steps=[]
                for sub in nodes(n):
                    v,log=search(sub,{'x':(0.,1.),'y':(-2.,-1.)},rules)
                    if sub!=v:steps.append([sub[0],str(expr(v))])
                made.append(dict(lhs=str(lhs),rhs=str(rhs),dependencies=deps,steps=steps,
                                guard=['plus(x)','x>y'],proof='binary32 unsat',unguarded='counterexample'))
        previous=current
    assert made
    return made

def replay(use_cache,history):
    tic=time.perf_counter()
    counts=Counter(calls=0,timeout=0,unknown=0,counterexample=0,hit=0)
    x=z.FP('v',z.Float32())
    # Replay signed zero against new compositions; never infer correctness from a cache miss.
    w=[np.float32(v['witness'][0]) for v in history if v['op']=='abs' and v['witness']!= 'unknown']
    for depth in range(1,9):
        lhs=x
        for _ in range(depth):lhs=z.fpAbs(lhs)
        for cond in ('none','finite','ge0','plus'):
            def refutes(v):
                allowed={'none':True,'finite':np.isfinite(v),'ge0':v>=0,'plus':v>=0 and not np.signbit(v)}
                q=v
                for _ in range(depth):q=np.abs(q)
                return allowed[cond] and q.tobytes()!=v.tobytes()
            if use_cache and any(refutes(v) for v in w):
                counts['hit']+=1
                continue
            guards={'none':[],'finite':[z.Not(z.fpIsNaN(x)),z.Not(z.fpIsInf(x))],
                    'ge0':[x>=0],'plus':[x>=0,z.Not(z.fpIsNegative(x))]}[cond]
            counts['calls']+=1
            counts[challenge(lhs,x,guards)]+=1
    return dict(counts=counts,ms=(time.perf_counter()-tic)*1000)

def main():
    rules=frozen()
    old=json.loads((ROOT/'reports/P06D-bank.json').read_text())
    result=dict(format='ASR-derivations/1',parent='P06D-bank',derived=combine(rules),
                cold=replay(False,[]),cached=replay(True,old['counterexamples']))
    assert result['cold']['counts']['proved']==result['cached']['counts']['proved']==8
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
