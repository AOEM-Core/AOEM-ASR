"""Finite-domain reachability for the ASR2 material dispatch.
A closure cannot change across the corners of one face. Continuous parameters
are conservatively bounded over ALL bindings, not sampled camera paths.
"""
import machine, control

z=machine.z3

def plan(classes,blocks,report):
    mats=[b for k,b in blocks if k==4] if blocks is not None else []
    ledger=report['dispatch']={}
    def channel(name,i,j):
        x=z.Real(name)
        values=[float(m[i,j]) for m in mats]
        if name=='metallic' and any(m[7,3] for m in mats):values.extend([0.,1.])
        lo,hi=(min(values),max(values)) if values else (0.,1.)
        if not (0<=lo<=hi<=1):raise ValueError(name)
        return x,z.And(x>=lo,x<=hi)
    m,mc=channel('metallic',0,1)
    t,tc=channel('transmission',0,2)
    s,sc=channel('subsurface',1,3)
    a,ac=channel('alpha',6,3)
    k=z.Int('closure')
    domain=z.And(z.Or(*[k==i for i in classes]),mc,tc,sc,ac)
    def possible(name,expr):
        solver=z.Solver()
        solver.add(domain,expr)
        if solver.check()!=z.unsat:
            ledger[name]={'kept':True}
            return True
        ledger[name]={'kept':False,'proof':control.prove(z.Implies(domain,z.Not(expr))),
                      'selection':control.choose_operand(False)}
        return False
    principled=z.And(k==4,a>0)
    diffuse=z.And(principled,t<1,m<1)
    events=[name for name,pred in (
      ('diffuse',z.Or(k==0,diffuse)),
      ('glossy',z.Or(k==1,k==2,k>=5,principled)),
      ('transmission',z.Or(k==2,z.And(principled,t>0,m<1)))) if possible(name,pred)]
    return events,possible('walk',z.And(diffuse,s>0)),possible('cutout',z.And(k==4,a<1))
