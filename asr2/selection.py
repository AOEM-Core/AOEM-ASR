"""Source-specialize a weighted closure decision for ASR component records."""
import re
import control
import csd_bridge
import machine


def lower(read, body, report):
    src=body(read("integrator/surface_shader.h"),"surface_shader_bsdf_bssrdf_pick")
    tokens=re.sub(r"\s+","",src)
    for t in ("sum+=sc->sample_weight;", "if(r<next_sum)",
              "next_sum=partial_sum+sc->sample_weight;",
              "(*rand_bsdf).z=(r-partial_sum)/sc->sample_weight;"):
        if t not in tokens:raise ValueError("unsupported Cycles closure picker")
    op=re.search(r"constfloatr=\(\*rand_bsdf\).z([*/])sum;",tokens)[1]
    def evaluate(u,total):
        return u*total if op=="*" else u/total
    receipt=report["closure_picker"]={}
    # Infer product degree on the diagonal. Verify the proposed lifting
    # on independent variables, including arbitrary non-unit weight sums.
    degree=csd_bridge.discover(lambda a,b:evaluate(a,a),receipt)
    z=machine.z3
    u,total,start,mass=z.Reals("draw total prefix mass")
    ref=evaluate(u,total)
    valid=z.And(total>0,u>=0,u<1,start>=0,mass>0,start+mass<=total)
    for n in dict.fromkeys([degree,2]):
        if not n:continue
        choice=u
        for _ in range(n-1):choice*=total
        selected=z.And(start<=choice,choice<start+mass)
        residual=(choice-start)/mass
        theorem=z.Implies(valid,z.And(choice==ref,
            selected==z.And(start/total<=u,u<(start+mass)/total),
            z.Implies(selected,z.And(residual>=0,residual<1))))
        solver=z.SolverFor("QF_NRA")
        solver.add(z.Not(theorem))
        if solver.check()!=z.unsat:continue
        receipt["proof"]=control.prove(theorem)
        receipt["csd"]["accepted"]=degree==n
        return "sample1(rng)"+"*info.y"*(n-1)
    raise ValueError("no proven weighted sampler")
