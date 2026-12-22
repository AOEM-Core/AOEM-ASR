"""Derive the roulette decision boundary from the loaded Cycles probability."""
import math
import re
import control
import csd_bridge
import machine


def roulette(source, probability, report):
    z=machine.z3
    src=re.sub(r'\s+', '',source)
    if 'returnmin(sqrtf(reduce_max(fabs(throughput))),1.0f);' not in src:
        raise ValueError('unknown roulette probability')
    record=report['roulette_boundary']={}
    def inverse(u):
        lo,hi=0.,1.
        while True:
            mid=(lo+hi)/2
            if mid==lo or mid==hi:return hi
            if min(math.sqrt(mid),1.)<u:lo=mid
            else:hi=mid
    degree=csd_bridge.discover(lambda x,y:inverse(x),record)
    u,t,s=z.Reals('uniform maximum root')
    domain=z.And(u>=0,u<1,t>=0,s>=0,s*s==t)
    for n in dict.fromkeys([degree,1,2]):
        if not n:continue
        threshold=u
        for _ in range(n-1):threshold*=u
        theorem=z.Implies(domain,(u>=z.If(s>=1,1,s))==(threshold>=t))
        solver=z.SolverFor('QF_NRA')
        solver.add(z.Not(theorem))
        if solver.check()!=z.unsat:continue
        record.update(degree=n,proof=control.prove(theorem))
        record['csd']['accepted']=degree==n
        # Keep the source probability for survivor compensation.
        magnitude=re.fullmatch(r'min\(sqrt\((.*)\),\s*1\.0\)',probability)[1]
        return ('float uRR=sample1(rng);\n       float magnitudeRR='+magnitude+
                ';\n       if('+ '*'.join(['uRR']*n)+'>=magnitudeRR)break;\n'
                '       throughput/='+probability.replace(magnitude,'magnitudeRR')+';')
    raise ValueError('unverified roulette law')
