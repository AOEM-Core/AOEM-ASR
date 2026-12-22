"""Recover two-technique MIS and derive bounded-ratio forms offline."""
import ast,re
import machine,control
z=machine.z3

def lower(source,report):
    expr=ast.parse(re.fullmatch(r'\s*return\s+([^;]+);\s*',source)[1],mode='eval').body
    def symbolic(t,a,b):
        if isinstance(t,ast.Name):return {'a':a,'b':b}[t.id]
        if not isinstance(t,ast.BinOp):raise ValueError('unsupported MIS expression')
        x=symbolic(t.left,a,b);y=symbolic(t.right,a,b)
        if isinstance(t.op,ast.Mult):return x*y
        if isinstance(t.op,ast.Add):return x+y
        if isinstance(t.op,ast.Div):return x/y
        raise ValueError('unknown operator')
    a,b=z.Reals('pdf_a pdf_b')
    w=symbolic(expr,a,b)
    domain=z.And(a>=0,b>=0,a+b>0)
    proofs={'partition':control.prove(z.Implies(domain,w+symbolic(expr,b,a)==1))}
    import csd_bridge
    degree=csd_bridge.discover(lambda x,y:symbolic(expr,x,y),report)
    records=[]
    for first in (True,False):
        large,small=(a,b) if first else (b,a)
        side=z.And(domain,large>=small)
        ratio=small/large
        options=[('0.',0),('1.',1),('r',ratio)]
        if degree:
            term='*'.join(['r']*degree)
            numerator='1.' if first else '('+term+')'
            product=ratio
            for _ in range(degree-1):product*=ratio
            options.insert(0,(numerator+'/(1.+('+term+'))',(1 if first else product)/(1+product)))
        power=ratio
        for n in range(1,5):
            term='*'.join(['r']*n)
            options.extend([('1./(1.+('+term+'))',1/(1+power)),('('+term+')/(1.+('+term+'))',power/(1+power))])
            power=power*ratio
        for trial,(code,y) in enumerate(options,1):
            solver=z.SolverFor('QF_NRA')
            solver.add(side,w!=y)
            if solver.check()!=z.unsat:continue
            records.append(dict(formula=code,attempts=trial,proof=control.prove(z.Implies(side,w==y))))
            break
        else:raise ValueError('no equivalent MIS form')
    if degree:
        report['csd']['accepted']=all(r['attempts']==1 for r in records)
    report['mis_search']=dict(domain='finite nonnegative PDFs with positive sum, real arithmetic',proofs=proofs,choices=records)
    return ('if(a>=b){float r=b/a;return '+records[0]['formula']+';}'
            'float r=a/b;return '+records[1]['formula']+';')

def multi(source, count, report):
    """Discover a homogeneous density exponent, then prove the full simplex."""
    import csd_bridge
    tree=ast.parse(re.fullmatch(r'\s*return\s+([^;]+);\s*',source)[1],mode='eval').body
    def evaluate(t,values):
        if isinstance(t,ast.Name):return values['abc'.index(t.id)]
        if not isinstance(t,ast.BinOp):raise ValueError('unsupported density expression')
        a=evaluate(t.left,values)
        b=evaluate(t.right,values)
        if isinstance(t.op,ast.Add):return a+b
        if isinstance(t.op,ast.Mult):return a*b
        if isinstance(t.op,ast.Div):return a/b
        raise ValueError('unknown density operation')
    proposed=csd_bridge.discover(lambda a,b:evaluate(tree,[a,b]+[0.]*(count-2)),report)
    xs=list(z.Reals('a b c'))[:count]
    domain=z.And(*[x>=0 for x in xs],sum(xs)>0)
    weights=[evaluate(tree,xs[i:]+xs[:i]) for i in range(count)]
    def power(x,n):
        y=x
        for _ in range(n-1):y*=x
        return y
    for n in dict.fromkeys([proposed,1,2]):
        if not n:continue
        terms=[power(x,n) for x in xs]
        theorem=z.Implies(domain,z.And(sum(weights)==1,*[
            weights[i]*sum(terms)==terms[i] for i in range(count)]))
        solver=z.SolverFor('QF_NRA')
        solver.add(z.Not(theorem))
        if solver.check()!=z.unsat:continue
        report['proof']=control.prove(theorem)
        report['degree']=n
        report['csd']['accepted']=n==proposed
        return n
    raise ValueError('unverified MIS law')


def family(header,body,report):
    bank=report['density_laws']={}
    for name in ('balance_heuristic','balance_heuristic_3','power_heuristic_3'):
        bank[name]={}
        multi(body(header,name),3 if name.endswith('_3') else 2,bank[name])
    n=bank['power_heuristic_3']['degree']
    return 'vec3 v='+'*'.join(['q']*n)+';return v/dot(v,vec3(1));'
