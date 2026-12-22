"""Offline bounded-loop control specialization. No material or scene identifiers."""
import re, itertools, operator, json, hashlib
import z3,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p06d'))
import discover
def choose_operand(predicate):
    # The integer predicate has already been discharged by the interval proof.
    for rhs in discover.candidates(('select',None,None,None)):
        ok,_=discover.prove('select',rhs,[('bool',0,predicate)])
        if ok:return rhs
    raise ValueError('no proven continuation')

from pathlib import Path
OPS={'==':operator.eq,'!=':operator.ne,'>':operator.gt,'<':operator.lt,'>=':operator.ge,'<=':operator.le}
LOOP=re.compile(r'\bfor\s*\(\s*int\s+(\w+)\s*=\s*(\d+)\s*;\s*\1\s*<\s*(\w+)\s*;\s*(?:\1\s*\+\+|\+\+\s*\1)\s*\)\s*\{')
def clean(s):
    return re.sub(r'//[^\n]*|/\*.*?\*/',lambda m:re.sub('[^\n]',' ',m[0]),s,flags=re.S)
def close(s,i):
    depth=1
    for m in re.finditer('[{}]',s[i:]):
        depth+=1 if m[0]=='{' else -1
        if not depth:return i+m.start()
    raise ValueError('unterminated loop')
def prove(expr):
    solver=z3.Solver()
    solver.add(z3.Not(expr))
    if solver.check()!=z3.unsat:raise ValueError(str(expr))
    return solver.sexpr()
def number(s,macros):
    return int(s) if s.isdecimal() else macros.get(s)
def specialize(src,macros,log):
    stripped=clean(src)
    edits=[]
    for m in LOOP.finditer(stripped):
        k,b,limit=m.groups()
        lo=int(b);hi=number(limit,macros)
        if hi is None or not lo<hi<2**31:continue
        end=close(stripped,m.end())
        body=stripped[m.end():end]
        if re.search(r'\b'+k+r'\s*(?:\+\+|--|[+\-*/%]?=(?!=))|(?:\+\+|--|&)\s*\b'+k+r'\b',body):continue
        # Only index comparisons whose operands are complete expressions.
        pat=r'(?<![\w.])'+k+r'\s*(==|!=|>=|<=|<|>)\s*(\w+)(?=\s*(?:\)|&&|\|\||\?))'
        guards=[]
        splits=set()
        for g in re.finditer(pat,body):
            rhs=number(g[2],macros)
            if rhs is None:continue
            if not re.search(r'(?:\(|&&|\|\||\?|:|,|(?<![=!<>])=)\s*$',body[:g.start()]):continue
            op=OPS[g[1]]
            guards.append((g,op,rhs))
            for j in [rhs,rhs+1]:
                if lo<j<hi and op(j-1,rhs)!=op(j,rhs):splits.add(j)
        if not splits:continue
        # Skip local shadowing, untracked mutation through calls and aliasing.
        if re.search(r'\b(?:float|int|uint|auto|bool)\s+'+k+r'\b',body):continue
        unknown=body
        for g,_,_ in reversed(guards):unknown=unknown[:g.start()]+'true'+unknown[g.end():]
        # Permit an index passed by value to a non-overloaded, typed helper.
        def erase_value(match):
            name,args=match.groups()
            defs=re.findall(r'\b(?:float|int|bool|float3|vec3)\s+'+name+r'\s*\(([^(){};]*)\)\s*\{',stripped)
            if len(defs)!=1:return match[0]
            params=defs[0].split(',')
            values=args.split(',')
            if len(params)!=len(values):return match[0]
            for j,(p,a) in enumerate(zip(params,values)):
                if a.strip()==k and re.fullmatch(r'\s*(?:const\s+)?int\s+\w+\s*',p):values[j]='0'
            return name+'('+','.join(values)+')'
        unknown=re.sub(r'\b(\w+)\s*\(([^(){};]*)\)',erase_value,unknown)
        if re.search(r'\b'+k+r'\b',unknown) and not all(re.fullmatch(r'\s*\d*\s*\*?\s*'+k+r'(?:\s*\+\s*\d+)?\s*',s) for s in re.findall(r'\[([^\]]*\b'+k+r'\b[^\]]*)\]',unknown)):continue
        if re.search(r'\b'+k+r'\b',re.sub(r'\[[^\]]*\]','',unknown)):continue
        if len(splits)>12:continue
        # Enumerate all contiguous partitions. Count potential evaluations on a
        # complete traversal. One boundary check is charged per extra region.
        choices=[]
        for size in range(len(splits)+1):
            for cut in itertools.combinations(sorted(splits),size):
                edges=[lo,*cut,hi]; regions=[];cost=size
                for a,b in zip(edges,edges[1:]):
                    fixed=[]
                    for g,op,c in guards:
                        if any(a<j<b and op(j-1,c)!=op(j,c) for j in [c,c+1]):
                            cost+=b-a
                        else: fixed.append((g,op,c,op(a,c)))
                    regions.append((a,b,fixed))
                choices.append((cost,edges,regions))
        cost,edges,regions=min(choices,key=lambda x:(x[0],len(x[1]),x[1]))
        if len(edges)==2:continue
        x=z3.Int(k)
        proof=[prove(z3.Sum([z3.If(z3.And(x>=a,x<b),1,0) for a,b,_ in regions])==z3.If(z3.And(x>=lo,x<hi),1,0))]
        decisions=[]
        chunks=['{\nint %s=%d;\n'%(k,lo)]
        for a,b,fixed in regions:
            segment=src[m.end():end]
            for g,op,c,val in reversed(fixed):
                proof.append(prove(z3.Implies(z3.And(x>=a,x<b),op(x,c)==val)))
                rhs=choose_operand(val)
                decisions.append(dict(interval=[a,b],guard=g[0],select_operand=rhs))
                segment=segment[:g.start()]+str(rhs==1).lower()+segment[g.end():]
            if b==a+1 and not re.search(r'\b(?:break|continue)\b',body):
                chunks.append(f'if({k}=={a}){{\n'+segment+f'\n++{k};}}\n')
                continue
            if a!=lo:
                # A break leaves k below this boundary. Continue advances k normally.
                proof.append(prove(z3.Implies(z3.And(x>=lo,x<a),x!=a)))
                chunks.append(f'if({k}=={a}) ')
            chunks.append(f'for(;{k}<{b};++{k}){{'+segment+'}\n')
        chunks.append('}')
        if any(m.start()<r and end>=l for l,r,_ in edits):continue
        edits.append((m.start(),end+1,''.join(chunks)))
        log.append(dict(index=k,line=src.count('\n',0,m.start())+1,guards=[g[0] for g,_,_ in guards],
            candidates=[dict(boundaries=e,static_guard_cost=c) for c,e,_ in choices],
            selected=edges,continuations=decisions,proof_obligations=proof))
    for l,r,t in reversed(edits):src=src[:l]+t+src[r:]
    return src
