"""Derive and minimize finite surface path control from Cycles event predicates."""
from pathlib import Path
import re,sys,hashlib,collections
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'local'/'d_deps'))
import control,z3
def derive(kernel,limits,events):
    path=kernel/'integrator/path_state.h'
    source=control.clean(path.read_text())
    guards=dict(re.findall(r'if \((\w*bounce) >= kernel_data.integrator\.(\w+)\)\s*\{\s*flag \|= PATH_RAY_TERMINATE_AFTER_TRANSPARENT;',source))
    if not re.search(r'if \(bounce <= kernel_data.integrator.min_bounce\)\s*\{\s*return 1\.0f;',source):raise ValueError('RR policy')
    columns=['bounce']+[event+'_bounce' for event in events]
    maxima=[limits[guards[c]] for c in columns]
    if not all(type(x)==int and 0<x<2**31 for x in maxima):raise ValueError('invalid kernel limits')
    # Counter <= total is inductive since an event increments total and at most one class.
    v,d=z3.Ints('count total')
    proofs=[];active=[0]
    for j in range(1,len(columns)):
        proofs.append(control.prove(z3.Implies(z3.And(v>=0,v<=d),z3.And(v<=d+1,v+1<=d+1))))
        if maxima[j]>=maxima[0]:
            proofs.append(control.prove(z3.Implies(z3.And(v<=d,v>=maxima[j]),d>=maxima[0])))
        else:active.append(j)
    start=(0,)*len(active)
    todo=collections.deque([start]);queued={start};states={}
    while todo:
        q=todo.popleft()
        edges=[]
        for i in range(1,len(columns)):
            r=tuple(value+int(axis in (0,i)) for axis,value in zip(active,q))
            if any(value>=maxima[axis] for axis,value in zip(active,r)):
                edges.append(None)
            else:
                edges.append(r)
                if r not in queued:queued.add(r);todo.append(r)
        states[q]=(q[0]>limits['min_bounce'],edges)
    # The graph is acyclic in total depth. Merge states only when RR and
    # every event's already-minimized continuation agree.
    groups={};mapping={None:-1};rows=[]
    for q in reversed(states):
        rr,edges=states[q]
        signature=(rr,tuple(mapping[e] for e in edges))
        if signature not in groups:
            groups[signature]=len(rows)
            rows.append([int(rr),*signature[1]])
        mapping[q]=groups[signature]
    return dict(input_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),events=events,guards=guards,
        counters=[columns[j] for j in active],proofs=proofs,reachable=len(states),initial=mapping[start],rows=rows)

def synthesize(rows,initial,events):
    """Search a bounded exact grammar on the quotient machine, with a table fallback."""
    s=z3.Int('state');e=z3.Int('kind')
    ids=[['diffuse','glossy','transmission'].index(name) for name in events]
    if not ids:return None,{}
    points=[(i,j,int(row[j+1])) for i,row in enumerate(rows) for j in ids]
    rr=[int(row[0]) for row in rows]
    choices=[('state',s),('kind',e)]
    for k in sorted({y-i for i,j,y in points}|{y for i,j,y in points}):
        choices.extend([(str(k),z3.IntVal(k)),(f'(state+({k}))',s+k)])
    # Counterexamples reject a formula. No numerical tolerance or fit.
    def select(options,examples):
        trials=0
        for text,formula in options:
            trials+=1
            if any(not z3.is_true(z3.simplify(z3.substitute(formula,(s,z3.IntVal(i)),(e,z3.IntVal(j)))==value)) for i,j,value in examples):continue
            theorem=z3.And(*[z3.Implies(z3.And(s==i,e==j),formula==value) for i,j,value in examples])
            return dict(formula=text,proof=control.prove(theorem),trials=trials)
        return dict(formula=None,trials=trials)
    step=select(choices,points)
    flags=[('false',z3.BoolVal(False)),('true',z3.BoolVal(True))]
    for i in range(len(rows)):
        flags.extend([(f'state<{i}',s<i),(f'state>={i}',s>=i)])
    rr_guard=select(flags,[(i,0,bool(x)) for i,x in enumerate(rr)])
    record={'next':step,'roulette':rr_guard,'states':len(rows),'event_ids':ids,'initial':initial}
    if not step['formula'] or not rr_guard['formula']:return None,record
    return (step['formula'].replace('kind','event'),rr_guard['formula']),record
