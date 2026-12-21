"""Two-level numeric cuts. Exhaustive one-op alternatives. No bank mutation."""
from exam import *

def short(tree):
    start=time.perf_counter()
    rng=np.random.default_rng(709)
    pairs=trials=0
    good=[]
    binary={'+','-','*','/'}
    unary={'abs','sqrt'}
    def numeric(n):return n[0] in binary|unary
    def expr(t):
        if t[0]=='input':return z.FP(t[1],F)
        x,*rest=map(expr,t[1:])
        if t[0]=='abs':return z.fpAbs(x)
        if t[0]=='sqrt':return z.fpSqrt(z.RNE(),x)
        return {'+':z.fpAdd,'-':z.fpSub,'*':z.fpMul,'/':z.fpDiv}[t[0]](z.RNE(),x,*rest)
    seen=set()
    for n in nodes(tree):
        if not numeric(n):continue
        for child in n[1:]:
            if not numeric(child):continue
            v={}
            def leaf(a):return v.setdefault(a,('input','x'+str(len(v))))
            lhs=(n[0],*((child[0],*map(leaf,child[1:])) if q==child else leaf(q) for q in n[1:]))
            if lhs in seen:continue
            seen.add(lhs)
            pairs+=1
            samples={k[1]:np.r_[rng.uniform(-2,2,120).astype('f'),rng.permutation(BOUND)] for k in v.values()}
            y=evaluate(lhs,samples)[lhs]
            for op in sorted(binary|unary):
                for args in itertools.product(v.values(),repeat=2 if op in binary else 1):
                    trials+=1
                    rhs=(op,*args)
                    if not identical(y,evaluate(rhs,samples)[rhs]).all():continue
                    solver=z.Solver()
                    solver.set(timeout=1000)
                    solver.add(expr(lhs)!=expr(rhs))
                    result=solver.check()
                    good.append(dict(lhs=lhs,rhs=rhs,result=str(result)))
    return dict(cuts=pairs,trials=trials,hypotheses=good,ms=(time.perf_counter()-start)*1000)

if __name__=='__main__':
    # Independent synthetic positive control. No target pattern in enumeration.
    x=('input','v')
    test=short(('abs',('abs',x)))
    assert any(g['result']=='unsat' for g in test['hypotheses'])
    print(json.dumps(dict(control=test,source=short(training()[0])),indent=2))
