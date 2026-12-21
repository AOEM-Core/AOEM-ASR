"""Reuse the frozen Cycles reference driver, with a wider camera and an evaluated mesh export."""
import sys
from pathlib import Path
from types import SimpleNamespace
import bpy,numpy as np

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'p03'))
import reference as ref


def schedule(mode):
    # Anchors sample independent angular and intensity controls at each endpoint.
    rows=[]
    for j in (12,13):
        for yaw,angle,gain in [(0,0,1),(-14,-28,.7),(14,28,1.25),(0,0,.5)]:
            rows.append((f'a{len(rows)}',j,j,0,yaw,angle,41500+len(rows),'train',gain))
    for i in range(9):
        t=i/8
        rows.append((f'b{i}',12,13,t,10-19*t,-19*np.cos(4.5*t),47500+i,'test',.94+.19*np.cos(5*t)))
    return rows


def configure(s,h):
    # Hair and lashes are a separate target. Omit transparent cornea and reflection cards.
    for ob in s.objects:
        if ob.type in ('CURVES','CURVE') or any(w in ob.name for w in ('角膜','窗光','反光','近轴柔光','连体服','薄领','发丝','睫毛')):
            ob.hide_render=True
    s.render.resolution_x,s.render.resolution_y=1920,1080


def snapshot(s,h,dest,name):
    dg=bpy.context.evaluated_depsgraph_get()
    xyz=[];faces=[];offset=0;obj=[]
    for o in sorted(s.objects,key=lambda a:a.name):
        if o.type!='MESH' or ((o.hide_render or not o.visible_camera) and ref.group(o.name)!=7):
            continue
        ev=o.evaluated_get(dg)
        mesh=ev.data
        if not mesh.polygons:
            continue
        p=np.empty((len(mesh.vertices),3),'f')
        n=np.empty_like(p)
        mesh.vertices.foreach_get('co',p.ravel())
        mesh.vertices.foreach_get('normal',n.ravel())
        m=np.asarray(ev.matrix_world)
        p=1000*(p@m[:3,:3].T+m[:3,3])
        if abs(np.linalg.det(m[:3,:3]))<1e-18:
            assert ref.group(o.name)==7 and np.ptp(p,axis=0).max()<1e-6,o.name
            n[:]=[0,-1,0]
        else:
            n=n@np.linalg.inv(m[:3,:3])
        n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-10)
        ids=np.empty((len(mesh.loop_triangles),3),'i')
        mesh.loop_triangles.foreach_get('vertices',ids.ravel())
        faces.append(ids+offset)
        obj.append([offset,len(p),o.name,o.pass_index])
        xyz.append(np.column_stack([p,n,np.full(len(p),o.pass_index)]).astype('f'))
        offset+=len(p)
    if name=='a0':
        ref.save(dest/'objects.json',obj)
        np.save(dest/'tri.npy',np.concatenate(faces))
        print('mesh',offset,flush=True)
    else:
        old=ref.json.loads((dest/'objects.json').read_text('utf8'))
        assert obj==old, list({tuple(v[1:]) for v in old}^{tuple(v[1:]) for v in obj})[:8]
    np.save(dest/(name+'.npy'),np.concatenate(xyz))


def main():
    root=Path(sys.argv[sys.argv.index('--')+1])
    src=Path(ref.__file__).read_text('utf8')
    for before,after in [('640,480','1920,1080'),('ortho_scale=.080','ortho_scale=.416'),
                         ('(.0005,-.087,.746)','(.0005,-.055,.806)'),
                         ('    assert s.camera.data.type','    configure(s,h)\n    assert s.camera.data.type'),
                         ('        s.cycles.seed=seed','        snapshot(s,h,dest,name)\n        s.cycles.seed=seed')]:
        assert before in src
        src=src.replace(before,after)
    scope=dict(__file__=str(HERE/'capture.py'),__name__='face',configure=configure,snapshot=snapshot)
    exec(compile(src,ref.__file__,'exec'),scope)
    scope['schedule']=schedule
    scope['main'](SimpleNamespace(studio=root,run=sys.argv[-1],samples=32,mode='reference'))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    main()
