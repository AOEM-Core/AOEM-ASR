"""Derive bounded counter updates from path_state.h. Prove equivalent shorter
guards on all nonnegative reachable counter tuples, not rendered samples."""
import re,itertools
import machine,control
z=machine.z3

def derive(read,limits,events,scatter,report):
    src=read('integrator/path_state.h')
    increments=dict(re.findall(r'const int (\w*bounce) = INTEGRATOR_STATE\(state, path, (\w*bounce)\) \+ 1;',src))
    tests=dict(re.findall(r'if \((\w*bounce) >= kernel_data.integrator\.(\w+)\)\s*\{\s*flag \|= PATH_RAY_TERMINATE_AFTER_TRANSPARENT;',src))
    rr=re.search(r'if \(bounce <= kernel_data.integrator\.(\w+)\)\s*\{\s*return 1\.0f;',src)[1]
    transparent=re.search(r'if \(transparent_bounce >= kernel_data.integrator\.(\w+)\)\s*\{\s*flag \|= PATH_RAY_TERMINATE_ON_NEXT_SURFACE;',src)[1]
    active=events+(['volume'] if scatter else [])
    fields=['bounce']+[a+'_bounce' for a in active]
    if any(increments.get(a)!=a for a in fields+['transparent_bounce']):raise ValueError('unknown update')
    total=z.Int('total')
    components=[z.Int(a) for a in active]
    caps=[limits[tests[a]] for a in fields]
    if any(type(c)!=int or not 0<=c<2**31 for c in caps):raise ValueError('invalid counter limit')
    domain=z.And(total==sum(components),total>=0,*[x>=0 for x in components])
    predicates=[a>=b for a,b in zip([total]+components,caps)]
    goal=z.Or(*predicates)
    candidates=0
    for size in range(len(fields)+1):
        for subset in itertools.combinations(range(len(fields)),size):
            candidates+=1
            pred=z.Or(*[predicates[i] for i in subset])
            sol=z.Solver();sol.add(domain,pred!=goal)
            if sol.check()==z.unsat:break
        else:continue
        break
    labels=['diffuse','glossy','transmission']
    lines=[];guards=[]
    for i in subset:
        if i==0:guards.append('bounce+volumes>='+str(caps[i]))
        elif active[i-1]=='volume':guards.append('volumes>='+str(caps[i]))
        else:
            k=labels.index(active[i-1])
            lines.append('surfaceCounts['+str(k)+']+=int(event=='+str(k)+');')
            guards.append('surfaceCounts[%d]>=%d'%(k,caps[i]))
    report['joint_control']={'tested':candidates,'fields':fields,'kept':[fields[i] for i in subset],
        'termination':control.prove(z.Implies(domain,pred==goal)),'rr':rr,'transparent':transparent,
        'scope':'nonnegative surface and volume counts, transparent count separate'}
    return (' || '.join(guards) or 'false'),''.join(lines),limits[rr],limits[transparent]
