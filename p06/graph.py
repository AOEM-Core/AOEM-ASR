"""Restricted scalar front end. Refuse unknown control flow or unproven specialization."""
import ast,re,operator
import numpy as np
from pathlib import Path

OPS={ast.Add:'+',ast.Sub:'-',ast.Mult:'*',ast.Div:'/'}
EVAL={'+':operator.add,'-':operator.sub,'*':operator.mul,'/':operator.truediv,
      'abs':np.abs,'sqrt':np.sqrt,'>':operator.gt,'select':np.where}

def parse(source):
    match=re.search(r'ccl_device float fresnel_dielectric_cos\(const float cosi, const float eta\)\s*\{(.*?)\n\}',source,re.S)
    if not match:raise ValueError('signature')
    env={s:('input',s) for s in ['cosi','eta']}
    def lower(x):
        if isinstance(x,ast.Name):return env[x.id]
        if isinstance(x,ast.Constant):return ('const',float(x.value))
        if isinstance(x,ast.BinOp):return (OPS[type(x.op)],lower(x.left),lower(x.right))
        if isinstance(x,ast.Call) and len(x.args)==1 and not x.keywords:
            return ({'fabsf':'abs','sqrtf':'sqrt'}[x.func.id],lower(x.args[0]))
        raise ValueError('expression')
    cond=yes=no=None
    for line in match[1].splitlines():
        s=line.split('//')[0].strip()
        if not s:continue
        if no is not None:raise ValueError(s)
        if s=='if (g > 0) {' and cond is None:
            cond=('>',env['g'],('const',0.))
        elif s=='}' and yes is not None:continue
        else:
            m=re.fullmatch(r'(?:(?:const )?float )?(?:(\w+) = |(return) )(.+);',s)
            if not m:raise ValueError(s)
            node=lower(ast.parse(re.sub(r'(?<=\d)f\b','',m[3]),mode='eval').body)
            if m[1]:env[m[1]]=node
            elif yes is None:yes=node
            else:no=node
    if None in [cond,yes,no]:raise ValueError('incomplete')
    return ('select',cond,yes,no),match[0].replace('ccl_device ','',1)

def dag(root):
    graph=[];cache={}
    def visit(n):
        if n in cache:return cache[n]
        op=n[0]
        args=list(n[1:]) if op in ['input','const'] else [visit(v) for v in n[1:]]
        graph.append(dict(op=op,args=args,type='bool' if op=='>' else 'float'))
        cache[n]=len(graph)-1
        return len(graph)-1
    visit(root)
    return graph

def specialize(root,eta):
    # Scope restricted to cosine of front-facing unit vectors, in [0,1].
    if not 1<eta<=2:raise ValueError('front-facing dielectric only')
    def fold(n):
        op=n[0]
        if op=='input':return ('const',eta) if n[1]=='eta' else n
        if op=='const':return n
        args=tuple(fold(v) for v in n[1:])
        if op=='abs' and args[0]==('input','cosi'):return args[0]
        if all(v[0]=='const' for v in args):
            return ('const',float(EVAL[op](*[np.float32(v[1]) for v in args])))
        if op=='select':
            cmp,yes,no=args
            g=cmp[1]
            if (cmp[0]=='>' and cmp[2]==('const',0.) and g[0]=='+' and
                g[1][0]=='const' and g[1][1]>0 and g[2]==('*',('input','cosi'),('input','cosi'))):
                return yes
            raise ValueError('TIR branch not proven unreachable')
        return (op,*args)
    return fold(root)

def run(nodes,**inputs):
    values=[]
    for n in nodes:
        k=n['op'];a=n['args']
        if k=='input':v=inputs[a[0]]
        elif k=='const':v=np.float32(a[0])
        else:v=EVAL[k](*[values[i] for i in a])
        values.append(v)
    return values[-1]

def glsl(nodes):
    code=[]
    for i,n in enumerate(nodes):
        op=n['op'];a=n['args']
        ids=['v'+str(j) for j in a]
        if op in ('input','const'):e=str(a[0])
        elif op=='select':e=ids[0]+'?'+ids[1]+':'+ids[2]
        elif len(ids)==1:e=op+'('+ids[0]+')'
        else:e=op.join(ids)
        code.append(f"{n['type']} v{i}={e};")
    return '\n'.join(code)+f'\nreturn v{len(nodes)-1};'
