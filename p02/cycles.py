"""Read-only D87 Blender experiment. Use Blender -b --factory-startup --disable-autoexec."""
import argparse, bpy, hashlib, json, math, os, sys, time, shutil
from pathlib import Path
import numpy as np
from mathutils import Vector, Matrix

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def save(path, data):
    with path.open("x",encoding="utf-8") as f:
        json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)

def schedule(mode):
    from itertools import combinations
    out=[]
    def job(name,i,j,t,group,view=0,light=0):
        out.append((name,i,j,t,view,light,9020+len(out),group))
    for i in [12,13]:
        for deg in range(0,360,45):
            job(f'b{i}_{deg}',i,i,0,'basis',light=deg)
    for i in range(12,18):
        j=12+(i-11)%6
        for q in range(8):
            job(f'loop{i}_{q}',i,j,q/8,'loop')
    for i,j in combinations(range(12,18),2):
        if j-i in (1,5):continue
        for q in [2,4,6]:
            job(f'pair{i}_{j}_{q}',i,j,q/8,'extra')
    for i in range(12,18):
        for yaw,light,group in [(-24,0,'viewL'),(27,0,'viewR'),(0,-29,'light'),(27,-29,'joint')]:
            job(f'{group}{i}',i,i,0,group,yaw,light)
    for q in range(24):
        i=12+q//4
        a=q*math.pi/12
        job(f'move{q}',i,12+(i-11)%6,(q%4+.5)/4,'moving',
            round(26*math.sin(a),4),round(53*math.cos(a)-10,4))
    return out if mode=='reference' else out[:1]+[out[29]]

def pose(c,i,j,t):
    c['D74 起点']=-1
    c['D58 起点']=c['D58 终点']=0
    c['D58 进度']=0.
    c['01 图组']=3
    c['02 格号']=i-11
    c['03 表情强度']=1.
    if t:
        if 12 in (i,j):
            c['02 格号']=max(i,j)-11
            c['03 表情强度']=float(t if i==12 else 1-t)
        else:
            c['02 格号']=2
            c['D58 起点']=min(i,j)
            c['D58 终点']=max(i,j)
            c['D58 进度']=float(t if i<j else 1-t)
    assert c['D56 · 直达闭唇 m']==1
    c.update_tag()

def main(args):
    root=args.studio.resolve()
    src=root/'Work/YA-001/Private/v009/YA-001_V009C_R8V_Detail87.blend'
    cache=root/'Scratch/YA-001/v009/face04/detail60/ue87'
    dest=root/'Scratch/YA-001/v009/ASR/P02'/args.run
    review=root/'Review/YA-001/Private/v009/ASR'/args.run
    assert args.run.isalnum() and 1<=args.samples<=1024
    assert shutil.disk_usage(root).free>12*1024**3
    if dest.exists() or review.exists():
        raise FileExistsError('Choose a new run name')
    dest.mkdir(parents=True)
    review.mkdir(parents=True)
    jobs=schedule(args.mode)
    source_hash=digest(src)
    assert source_hash=='30fe3eb34ab768d1e92eca5bd5960fb1df6b9305da9538d487ddd60ce79190b5'
    bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
    s=next(s for s in bpy.data.scenes if s.get('R8V_supplement'))
    bpy.context.window.scene=s
    c=s.objects['00 · 芽 · V09B 四组静态表情']
    h=s.objects[s['F03_head']]
    labels=json.loads(s['F03_keys'])[12:18]
    assert all(f'10_0{j+1}' in label and label.endswith(' '+letter)
               for j,(label,letter) in enumerate(zip(labels,'maiouf',strict=True)))
    missing=[i.name for i in bpy.data.images if i.source=='FILE' and not i.packed_file
             and not Path(bpy.path.abspath(i.filepath)).is_file()]
    if missing:
        raise RuntimeError(missing)
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='OPTIX'
    prefs.refresh_devices()
    for device in prefs.devices:
        device.use=device.type=='OPTIX' and '5090' in device.name
    devices=[d.name for d in prefs.devices if d.use]
    assert len(devices)==1
    s.render.engine='CYCLES'
    s.cycles.device='GPU'
    s.cycles.samples=args.samples
    s.cycles.use_adaptive_sampling=False
    s.cycles.use_denoising=True
    s.cycles.denoiser='OPENIMAGEDENOISE'
    s.cycles.denoising_input_passes='RGB_ALBEDO_NORMAL'
    s.cycles.denoising_prefilter='ACCURATE'
    s.cycles.use_animated_seed=False
    s.cycles.sample_clamp_direct=s.cycles.sample_clamp_indirect=0
    s.render.use_persistent_data=True
    s.render.use_compositing=False
    s.render.use_sequencer=False
    s.render.use_border=False
    s.render.use_motion_blur=False
    s.render.resolution_percentage=100
    s.render.resolution_x,s.render.resolution_y=640,480
    s.render.pixel_aspect_x=s.render.pixel_aspect_y=1
    layer=s.view_layers[0]
    layer.cycles.denoising_store_passes=True
    for p in ['combined','normal','position','uv','object_index','z','diffuse_direct',
              'diffuse_indirect','diffuse_color','glossy_direct','glossy_indirect','glossy_color']:
        setattr(layer,'use_pass_'+p,True)
    for obj in s.objects:
        if obj.type in ('MESH','CURVES'):obj.pass_index=1 if obj==h else 2
    assert s.camera.data.type=='ORTHO'
    camera=bpy.data.objects.new('P02',bpy.data.cameras.new('P02'))
    s.collection.objects.link(camera)
    s.camera=camera
    camera.data.type='ORTHO'
    camera.data.ortho_scale=.080
    camera.data.clip_start=.01
    camera.data.clip_end=10.
    center=Vector((.0005,-.087,.746))
    lights=[o for o in s.objects if o.type=='LIGHT' and not o.hide_render]
    assert len(lights)==3 and all(o.data.type=='SUN' for o in lights)
    original=[o.matrix_world.copy() for o in lights]
    key=max(lights,key=lambda obj:obj.data.energy)
    energy=key.data.energy
    assert key.name=='Softbox.001'
    view=s.view_settings
    report=dict(source=src.name,source_sha256=source_hash,blender=bpy.app.version_string,
                script_sha256=digest(Path(__file__)),gpu=devices,poses=labels,scene=s.name,
                shader=h.data.materials[0].name,nodes=len(h.data.materials[0].node_tree.nodes),
                optics='Cycles OptiX',samples=args.samples,adaptive=False,denoise=s.cycles.denoiser,
                max_bounces=s.cycles.max_bounces,exposure=view.exposure,view=view.view_transform,
                look=view.look,gamma=view.gamma,world=s.world.name,layer=layer.name,
                ortho_width_m=camera.data.ortho_scale,size=[640,480],tasks=jobs)
    save(dest/'plan.json',report)
    fmt=s.render.image_settings
    for name,j,k,t,yaw,lighting,seed,split in jobs:
        pose(c,j,k,t)
        camera.location=center+Matrix.Rotation(math.radians(yaw),3,'Z')@Vector((0,-1.6,0))
        camera.rotation_euler=(center-camera.location).to_track_quat('-Z','Y').to_euler()
        phi=math.radians(lighting)
        for o,m in zip(lights,original):
            o.matrix_world=Matrix.Rotation(phi,4,'Z')@m
        layer.update()
        ev=h.evaluated_get(bpy.context.evaluated_depsgraph_get())
        p=np.empty(len(ev.data.vertices)*3,'f')
        ev.data.vertices.foreach_get('co',p)
        m=np.asarray(ev.matrix_world)
        v=1000*(p.reshape(-1,3)@m[:3,:3].T+m[:3,3])
        delta=None
        if not t:
            with np.load(cache/f'p{j}.npz') as a:
                delta=float(np.abs(v-a['v13']).max())
                assert delta<.0001,(name,delta)
        if split=='loop' or (name=='b12_0'):
            mesh=ev.data
            mesh.calc_loop_triangles()
            tri=np.empty(len(mesh.loop_triangles)*3,'i')
            mesh.loop_triangles.foreach_get('vertices',tri)
            tri=tri.reshape(-1,3)
            np.save(dest/(name+'_tri.npy'),tri)
            normal=np.empty_like(p)
            mesh.vertices.foreach_get('normal',normal)
            n=normal.reshape(-1,3)@np.linalg.inv(m[:3,:3])
            n/=np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
            np.save(dest/(name+'_vn.npy'),np.column_stack((v,n)).astype('<f4'))
        if split in ('extra','moving'):
            np.save(dest/(name+'_check.npy'),v.astype('<f4'))
        s.cycles.seed=seed
        fmt.media_type='MULTI_LAYER_IMAGE'
        fmt.file_format='OPEN_EXR_MULTILAYER'
        fmt.color_mode='RGBA'
        fmt.color_depth='32'
        fmt.exr_codec='ZIP'
        exr=dest/(name+'.exr')
        png=review/(name+'.png')
        s.render.filepath=str(exr)
        print('ASR begin',name,flush=True)
        start=time.perf_counter()
        assert 'FINISHED' in bpy.ops.render.render(write_still=True,scene=s.name)
        elapsed=time.perf_counter()-start
        assert exr.is_file()
        fmt.media_type='IMAGE'
        fmt.file_format='PNG'
        fmt.color_mode='RGB'
        fmt.color_depth='16'
        fmt.color_management='FOLLOW_SCENE'
        bpy.data.images['Render Result'].save_render(str(png),scene=s)
        row=dict(name=name,pose=labels[j-12],start=j,end=k,fraction=t,yaw=yaw,lighting=lighting,seed=seed,split=split,
                 max_delta_mm=delta,vertices=len(v),vertex_sha256=hashlib.sha256(v.astype('<f4').tobytes()).hexdigest(),
                 camera=np.array(camera.matrix_world).tolist(),suns=[dict(name=o.name,energy=o.data.energy,
                 angle=o.data.angle,color=list(o.data.color),matrix=np.array(o.matrix_world).tolist()) for o in lights],
                 seconds_with_exr=elapsed,exr_bytes=exr.stat().st_size,exr_sha256=digest(exr),png_sha256=digest(png))
        save(dest/(name+'.json'),row)
        print('ASR done',name,elapsed,exr.stat().st_size,flush=True)
    assert digest(src)==source_hash
    save(dest/'complete.json',dict(source_unchanged=True,count=len(jobs)))

if __name__=='__main__':
    if not __debug__:raise RuntimeError("Enable validation")
    parser=argparse.ArgumentParser()
    parser.add_argument('--studio',type=Path,required=True)
    parser.add_argument('--samples',type=int,required=True)
    parser.add_argument('--mode',choices=['pilot','reference'],required=True)
    parser.add_argument('--run',required=True)
    main(parser.parse_args(sys.argv[sys.argv.index('--')+1:]))
