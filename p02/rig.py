"""Read only D87 control knots. No render, save, key changes or framebuffer sampling."""
import bpy,numpy as np,sys,importlib.util,itertools
from pathlib import Path
sys.dont_write_bytecode=True
spec=importlib.util.spec_from_file_location('asr_cycles',Path(__file__).with_name('cycles.py'))
cy=importlib.util.module_from_spec(spec)
spec.loader.exec_module(cy)
studio,asset,out=map(Path,sys.argv[sys.argv.index('--')+1:])
out.mkdir(exist_ok=False)
src=studio/'Work/YA-001/Private/v009/YA-001_V009C_R8V_Detail87.blend'
sha=cy.digest(src)
assert sha=='30fe3eb34ab768d1e92eca5bd5960fb1df6b9305da9538d487ddd60ce79190b5'
ids=np.load(asset/'ids.npy')
bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
s=next(s for s in bpy.data.scenes if s.get('R8V_supplement'))
bpy.context.window.scene=s
c=s.objects['00 · 芽 · V09B 四组静态表情']
h=s.objects[s['F03_head']]
def get(i,j,t,normal=True):
    cy.pose(c,i,j,t)
    s.view_layers[0].update()
    ev=h.evaluated_get(bpy.context.evaluated_depsgraph_get())
    p=np.empty(len(ev.data.vertices)*3,'f')
    ev.data.vertices.foreach_get('co',p)
    m=np.array(ev.matrix_world)
    v=(1000*(p.reshape(-1,3)[ids]@m[:3,:3].T+m[:3,3])).astype('f')
    if not normal:return v
    ev.data.vertices.foreach_get('normal',p)
    n=p.reshape(-1,3)[ids]@np.linalg.inv(m[:3,:3])
    n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-10)
    return np.column_stack([v,n]).astype('f')
# D56 strength keys and D58 piecewise breakpoints from the original drivers, including narrow end transitions.
knots={(12,j):[1/64,1/16,.125,.5] for j in range(13,18)}
knots[12,16]+=[.078125]
for j in [13,15]:knots[j,16]=[.8,.8+1/7,63/64]
knots[14,15]=[.46,.71,.96]
knots[14,16]=[.11,.11+1/7,.92-.16/.67,.92-.032/.67,1-.032/1.85]
knots[15,17]=[.55-1/3.3,.55,.55+1/3.3]
knots[16,17]=[.025/1.61,(.113-.025)/.24,.925-.113/.36,.925]
states=[get(i,i,0) for i in range(12,18)]
old=np.load(asset/'verts.npy',mmap_mode='r')
assert np.max(abs(old[::8,:,0,:3]-np.asarray(states)[:,:,:3]))<.0001
routes={}; checks=[]; curves={}
for i,j in itertools.combinations(range(12,18),2):
    route=[[0,i-12]]
    for t in sorted(knots.get((i,j),[])):
        route.append([t,len(states)])
        states.append(get(i,j,t))
    route.append([1,j-12])
    routes[f'{i}_{j}']=route
    # D58 multiplies a linear delta by a piecewise-linear mouth-corner gate.
    # Sample the middle of each nonlinear span to reconstruct the quadratic term exactly.
    curve=[]
    for (a,u),(b,v) in zip(route,route[1:]):
        mid=-1
        if i>12 and (i,j) in knots:
            p=get(i,j,(a+b)/2)
            d=p[:,:3]-(states[u][:,:3]+states[v][:,:3])*.5
            if np.abs(d).max()>.0005:
                mid=len(states)
                states.append(p)
        curve.append(mid)
    curves[f'{i}_{j}']=curve
    for t in [.008,.04,.096,.185,.285,.405,.565,.725,.865,.973,.996]:
        hi=next(n for n,k in enumerate(route) if k[0]>=t)
        a,u=route[hi-1];b,v=route[hi]
        w=(t-a)/(b-a)
        p=states[u][:,:3]*(1-w)+states[v][:,:3]*w
        mid=curve[hi-1]
        if mid>=0:p+=4*w*(1-w)*(states[mid][:,:3]-.5*(states[u][:,:3]+states[v][:,:3]))
        diff=np.linalg.norm(get(i,j,t,False)-p,axis=1)
        checks.append(dict(i=i,j=j,t=t,max_mm=float(diff.max()),rms_mm=float(np.sqrt(np.mean(diff**2)))))
    print(i,j,len(states),max(r['max_mm'] for r in checks[-11:]),flush=True)
np.save(out/'rig.npy',np.stack(states))
assert cy.digest(src)==sha
cy.save(out/'rig.json',dict(source_sha256=sha,unchanged=True,routes=routes,curves=curves,checks=checks,states=len(states),
                            rig_sha256=cy.digest(out/'rig.npy'),indices_sha256=cy.digest(asset/'ids.npy')))
