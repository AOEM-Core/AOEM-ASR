"""Sample the live oral pieces on the same knots as the existing face rig. No blend saves."""
import sys, json, bpy
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from reference import digest,save,pose,group

def states(rig):
    poses={i-12:(i,i,0.) for i in range(12,18)}
    for pair,route in rig['routes'].items():
        i,j=map(int,pair.split('_'))
        for t,k in route[1:-1]:
            poses[k]=(i,j,t)
        for l,k in enumerate(rig['curves'][pair]):
            if k>=0:
                poses[k]=(i,j,(route[l][0]+route[l+1][0])/2)
    assert sorted(poses)==list(range(rig['states']))
    return [poses[k] for k in range(len(poses))]

def geometry(ob,dg):
    v=ob.evaluated_get(dg)
    m=v.data
    m.calc_loop_triangles()
    mat=np.asarray(v.matrix_world)
    if ob.hide_render and group(ob.name)==7:
        # Hidden at rest by a zero-scale driver. Preserve the local coordinates for inspection.
        mat=np.eye(4)
    x=np.empty(3*len(m.vertices),'f')
    n=np.empty_like(x)
    tri=np.empty(3*len(m.loop_triangles),'i')
    m.vertices.foreach_get('co',x)
    m.vertices.foreach_get('normal',n)
    m.loop_triangles.foreach_get('vertices',tri)
    xyz=(x.reshape(-1,3)@mat[:3,:3].T+mat[:3,3])*1000
    nv=n.reshape(-1,3)@np.linalg.inv(mat[:3,:3])
    nv/=np.maximum(1e-10,np.linalg.norm(nv,axis=1,keepdims=True))
    return np.c_[xyz,nv].astype('<f4'),tri.reshape(-1,3)

def main(studio,output):
    src=studio/'Work/YA-001/Private/v009/YA-001_V009C_R8V_Detail87.blend'
    folder=studio/'Scratch/YA-001/v009/ASR/P02/Rig02'
    rig=json.loads((folder/'rig.json').read_text(encoding='utf8'))
    assert digest(src)==rig['source_sha256'] and rig['unchanged']
    output.mkdir(exist_ok=False)
    bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
    s=next(s for s in bpy.data.scenes if s.get('R8V_supplement'))
    bpy.context.window.scene=s
    c=s.objects['00 · 芽 · V09B 四组静态表情']
    obs=sorted([o for o in s.objects if o.type=='MESH' and group(o.name)!=6],key=lambda o:(group(o.name)==7,o.name))
    assert len(obs)==25 and group(obs[-1].name)==7
    hidden=[]
    data=[];topology=[]
    different=0
    for idx,(i,j,t) in enumerate(states(rig)):
        pose(c,i,j,t)
        s.view_layers[0].update()
        dg=bpy.context.evaluated_depsgraph_get()
        parts=[];tri=[];codes=[]
        for ob in obs:
            if group(ob.name)==7:
                if ob.hide_render:hidden.append(idx)
            else:assert not ob.hide_render
            v,f=geometry(ob,dg)
            tri.append(f+len(codes))
            parts.append(v)
            codes.extend([group(ob.name)]*len(v))
        data.append(np.concatenate(parts))
        tri=np.concatenate(tri)
        topology.append(tri)
        if idx==0:faces,ids=tri,codes
        assert codes==ids and faces.shape==tri.shape
        different+=int(np.any(faces!=tri))
    x=np.stack(data)
    assert np.isfinite(x).all() and digest(src)==rig['source_sha256']
    changed=np.any(np.stack(topology)!=faces[None],axis=(0,2))
    assert hidden==[0]
    for name,arr in [('changed',changed),('dynamic',np.stack(topology)[:,changed]),('states',x),('faces',faces),('ids',np.array(ids,'i'))]:
        np.save(output/(name+'.npy'),arr)
    save(output/'export.json',dict(states=len(x),vertices=len(ids),triangles=len(faces),source=rig['source_sha256'],
        rig=digest(folder/'rig.json'),hidden_liner_states=hidden,objects=[o.name for o in obs],tessellation_changes=different,
        hashes={p.name:digest(p) for p in output.glob('*.npy')}))
    print('Oral controls',x.shape,'tessellation changes',different)
if __name__=='__main__':
    main(*map(Path,sys.argv[sys.argv.index('--')+1:]))
