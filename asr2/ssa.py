"""SPIR-V path predicate search. Only SSAs of known exact types are decomposed."""
from functools import lru_cache
import z3 as z
import subprocess, re
from collections import defaultdict

def run(path,report):
    asm=subprocess.check_output(['spirv-dis','--raw-id',str(path)],text=True)
    lines=asm.splitlines()
    defs={};functions=[];constants={};block=None
    for i,line in enumerate(lines):
        t=line.strip().split()
        if not t or t[0].startswith(';'):continue
        if t[0].startswith('%'):
            ident=t[0];t=t[2:];defs[ident]=t
            if t[0]=='OpFunction':functions.append({})
            if t[0]=='OpLabel':
                block=ident;functions[-1][block]=(i,[])
            if t[0] in ('OpConstantTrue','OpConstantFalse'):constants[t[0]=='OpConstantTrue']=ident
        if t[0]=='OpFunctionEnd':block=None
        if block: functions[-1][block][1].append((i,t))
    def typ(k):
        return defs.get(defs[k][1],[])
    @lru_cache(None)
    def term(k):
        op,_,*args=defs[k]
        if typ(k)==['OpTypeBool']:
            if op=='OpConstantTrue':return z.BoolVal(True)
            if op=='OpConstantFalse':return z.BoolVal(False)
            if op=='OpLogicalNot':return z.Not(term(args[0]))
            if op in ('OpLogicalAnd','OpLogicalOr'):
                return (z.And if op.endswith('And') else z.Or)(*map(term,args))
            if op in ('OpIEqual','OpINotEqual','OpLogicalEqual','OpLogicalNotEqual') and all(typ(j)[:2] in (['OpTypeInt','32'],['OpTypeBool']) for j in args):
                a,b=map(term,args)
                return a!=b if 'Not' in op else a==b
            return z.Bool('p'+k[1:])
        if typ(k)[:2]==['OpTypeInt','32']:
            if op=='OpConstant':return z.BitVecVal(int(args[0],0),32)
            if op=='OpBitwiseAnd':return term(args[0])&term(args[1])
            return z.BitVec('v'+k[1:],32)
        raise ValueError(k)
    cuts=[];count=0
    for blocks in functions:
        if not blocks:continue
        root=next(iter(blocks))
        pred=defaultdict(set);guards={}
        for b,(_,ops) in blocks.items():
            _,end=ops[-1]
            if end[0]=='OpBranch':pred[end[1]].add(b)
            if end[0]=='OpSwitch':
                for d in end[2::2]:pred[d].add(b)
            if end[0]=='OpBranchConditional':
                for d in end[2:4]:pred[d].add(b)
                if end[2]!=end[3]:
                    guards[b,end[2]]=term(end[1])
                    guards[b,end[3]]=z.Not(term(end[1]))
        dom={b:set(blocks) if b!=root else {root} for b in blocks}
        while True:
            changed=False
            for b in blocks:
                if b==root:continue
                s={b}|(set.intersection(*(dom[p] for p in pred[b])) if pred[b] else set())
                if s!=dom[b]:dom[b]=s;changed=True
            if not changed:break
        for b,(_,ops) in blocks.items():
            i,end=ops[-1]
            if end[0]!='OpBranchConditional' or end[1] in constants.values():continue
            count+=1
            facts=[]
            for d in sorted(dom[b]):
                if len(pred[d])!=1:continue
                p=next(iter(pred[d]))
                if p not in dom[d] or (p,d) not in guards:continue
                facts.append(guards[p,d])
            cond=term(end[1])
            solver=z.Solver()
            solver.add(*facts)
            if solver.check()!=z.sat:continue
            for choice,key in constants.items():
                solver.push()
                solver.add(cond!=choice)
                if solver.check()==z.unsat:
                    cuts.append(dict(block=b,result=choice,proof=solver.sexpr()))
                    lines[i]=lines[i].replace(end[1]+' ',key+' ',1)
                    break
                solver.pop()
    report.update(branches=count,cuts=cuts)
    if cuts:
        ident=re.search(r'; Version: (\d+\.\d+)',asm)[1]
        raw=path.with_suffix('.asm')
        raw.write_text('\n'.join(lines)+'\n')
        subprocess.run(['spirv-as','--preserve-numeric-ids','--target-env','spv'+ident,str(raw),'-o',str(path)],check=True)
        subprocess.run(['spirv-opt','--eliminate-dead-branches','--simplify-instructions','--eliminate-dead-code-aggressive',str(path),'-o',str(path)],check=True)
