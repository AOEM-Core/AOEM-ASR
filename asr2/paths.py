"""Extract the surface label decision tree, then synthesize a reduced dispatcher."""
import re
import control,machine
z=machine.z3

def branches(s,name):
    m=re.search(r'if\s*\(label\s*&\s*LABEL_'+name+r'\)\s*\{',s)
    if not m:raise ValueError(name)
    i=control.close(s,m.end())
    other=re.match(r'\s*else\s*\{',s[i+1:])
    if not other:raise ValueError('missing alternate for '+name)
    j=i+1+other.end()
    return s[m.end():i],s[j:control.close(s,j)]

def derive(read,events,report):
    source=read('integrator/path_state.h')
    yes,no=branches(source,'REFLECT')
    d,g=branches(yes,'DIFFUSE')
    leaves=[]
    for s in (d,g,no):
        hits=re.findall(r'const int (\w+)_bounce = INTEGRATOR_STATE\(state, path, \1_bounce\) \+ 1;',s)
        if len(hits)!=1:raise ValueError('ambiguous surface transition')
        leaves.append(hits[0])
    vocab=['diffuse','glossy','transmission']
    if sorted(leaves)!=vocab:raise ValueError(leaves)
    x=z.Int('label_class')
    truth=z.If(x==2,vocab.index(leaves[2]),z.If(x==0,vocab.index(leaves[0]),vocab.index(leaves[1])))
    active=[i for i,name in enumerate(vocab) if name in events]
    domain=z.Or(*[x==i for i in active])
    options=[(str(i),z.IntVal(i)) for i in active]+[('event',x)]
    options.append(('(event==2?%d:(event==0?%d:%d))'%(vocab.index(leaves[2]),vocab.index(leaves[0]),vocab.index(leaves[1])),truth))
    for i,(expr,f) in enumerate(options):
        solver=z.Solver()
        solver.add(domain,f!=truth)
        if solver.check()==z.unsat:
            report['event_lowering']=dict(leaves=leaves,expression=expr,trials=i+1,proof=control.prove(z.Implies(domain,f==truth)))
            return expr
    raise ValueError('no dispatch')

def seed(read,body):
    source=read('../util/hash.h')
    macro=re.search(r'#define final\(a, b, c\)\s*\\\s*\{(.*?)\}',source,re.S)[1].replace('\\','')
    code=body(source,'hash_uint2').replace('final(a, b, c);',macro)
    code=code.replace('0xdeadbeef + (2 << 2) + 13','0xdeadbeefu + (2u << 2u) + 13u')
    code=re.sub(r'rot\((\w+), (\d+)\)',r'((\1 << \2) | (\1 >> (32-\2)))',code)
    return 'uint seedPixel(uint kx,uint ky){'+code+'}'
