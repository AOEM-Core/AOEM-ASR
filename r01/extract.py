"""Private Blender build step. Only reads evaluated data, never saves the scene."""
import bpy,numpy as np,hashlib,json,sys,math
from pathlib import Path
from mathutils import Vector,Matrix

def digest():
    with open(bpy.data.filepath,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
before=digest()
assert before=='30fe3eb34ab768d1e92eca5bd5960fb1df6b9305da9538d487ddd60ce79190b5'
out=Path(sys.argv[-1])
out.mkdir()
s=next(s for s in bpy.data.scenes if s.get('R8V_supplement'))
bpy.context.window.scene=s
c=s.objects['00 · 芽 · V09B 四组静态表情']
keys=json.loads(s['F03_keys'])
print('KEYS',keys,flush=True)
def pose(i,w=1.):
    c['D74 起点']=-1
    c['D58 起点']=c['D58 终点']=0
    c['D58 进度']=0.
    c['01 图组']=i//6+1
    c['02 格号']=i%6+1
    c['03 表情强度']=float(w)
    c.update_tag()
    bpy.context.view_layer.update()
def arr(coll,key,n,kind='f'):
    a=np.empty((len(coll),n),kind)
    coll.foreach_get(key,a.ravel())
    return a

def export(label,full):
    dg=bpy.context.evaluated_depsgraph_get()
    record={}
    for ob in sorted(s.objects,key=lambda q:q.name):
        if ob.hide_render or ob.type not in ('CURVES','MESH'):continue
        hair=ob.type=='CURVES'
        if hair and not full and '眉' not in ob.name and '睫' not in ob.name:continue
        ev=ob.evaluated_get(dg)
        d=ev.data
        mat=np.array(ev.matrix_world)
        if hair:
            p=arr(d.points,'position',3)
            count=len(d.curves)
            sizes=np.fromiter((q.points_length for q in d.curves),np.int32,count)
            rad=arr(d.points,'radius',1)*np.linalg.norm(mat[:3,0])*1000
            a=rad
            idx=sizes
        else:
            p=arr(d.vertices,'co',3)
            a=arr(d.vertices,'normal',3)@np.linalg.inv(mat[:3,:3])
            a/=np.maximum(np.linalg.norm(a,axis=1,keepdims=True),1.e-8)
            if full:idx=arr(d.loop_triangles,'vertices',3,'i')
        xyz=(p@mat[:3,:3].T+mat[:3,3])*1000
        if not len(xyz):continue
        record[ob.name]=np.column_stack((xyz,a)).astype('f')
        if full:
            record['#'+ob.name]=idx
            print('DATA',ob.name,len(xyz),xyz.min(0).round(1),xyz.max(0).round(1),np.median(a) if hair else '',flush=True)
    np.savez(out/(label+'.npz'),**record)
    print('EXPORTED',label,flush=True)
if '--cloth' in sys.argv:
    pose(12)
    dg=bpy.context.evaluated_depsgraph_get()
    for o in s.objects:
        if not o.name.startswith(('V005','V006','V008E')) or o.type!='MESH':continue
        d=o.evaluated_get(dg).data
        uv=np.zeros((len(d.vertices),2),'f')
        uv[arr(d.loops,'vertex_index',1,'i').ravel()]=arr(d.uv_layers['UVMap'].data,'uv',2)
        if o.name.startswith('V005'):
            img=next(n.image for n in d.materials[0].node_tree.nodes if n.type=='TEX_IMAGE' and n.image and 'diffuse' in n.image.name)
            a=np.empty(len(img.pixels),'f')
            img.pixels.foreach_get(a)
            x,y=(uv*np.array(img.size)).astype(int).T
            np.save(out/'pigment.npy',a.reshape(img.size[1],img.size[0],4)[y%img.size[1],x%img.size[0],:3])
            continue
        if o.name.startswith('V006'):
            corner=arr(d.uv_layers['UVMap'].data,'uv',2)[arr(d.loop_triangles,'loops',3,'i').ravel()]
            np.save(out/'corner.npy',np.column_stack((corner,np.zeros(len(corner),'f'))))
        mask=np.zeros(len(uv),'f')
        for p in d.polygons:
            if p.material_index:mask[list(p.vertices)]=1
        np.save(out/(o.name[:4]+'.npy'),np.column_stack((uv,mask)))
        if o.name.startswith('V006'):
            img=next(n.image for n in d.materials[0].node_tree.nodes if n.type=='TEX_IMAGE' and n.image and 'diffuse' in n.image.name)
            a=np.empty(len(img.pixels),'f')
            img.pixels.foreach_get(a)
            np.save(out/'cloth.npy',a.reshape(img.size[1],img.size[0],4))
elif '--life' in sys.argv:
    for i in range(18,24):
        pose(i)
        export(str(i),True)
elif '--references' not in sys.argv:
    for i in [12,13,14,15,16,17,0,1,2,3,4,5,6,7,8,9,10,11]:
        pose(i)
        export(str(i),i==12)
    for i in [1,2,3]:
        pose(11,i/4)
        export('blink'+str(i),False)
else:
    prefs=bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type='OPTIX'
    prefs.refresh_devices()
    for device in prefs.devices:device.use=device.type=='OPTIX' and '5090' in device.name
    s.render.engine='CYCLES'
    s.cycles.device='GPU'
    s.cycles.samples=12
    s.cycles.use_denoising=True
    s.cycles.use_adaptive_sampling=False
    s.render.use_compositing=False
    s.render.use_sequencer=False
    s.render.use_border=False
    s.render.resolution_percentage=100
    s.render.resolution_x,s.render.resolution_y=1920,1080
    s.render.film_transparent=False
    s.render.image_settings.file_format='PNG'
    s.render.image_settings.color_mode='RGB'
    s.render.image_settings.color_depth='8'
    cam=bpy.data.objects.new('Reference',bpy.data.cameras.new('Ortho'))
    s.collection.objects.link(cam)
    s.camera=cam
    cam.data.type='ORTHO'
    cam.data.ortho_scale=.628
    m=49
    lut=bpy.data.images.new('display',width=m*m,height=m,float_buffer=True)
    rgb=np.indices((m,m,m),dtype='f').reshape(3,-1).T/(m-1)
    pixels=np.column_stack((rgb**3*8,np.ones(len(rgb)))).astype('f')
    lut.pixels.foreach_set(pixels.ravel())
    lut.save_render(str(out/'lut.png'),scene=s)
    center=Vector((.0005,-.018,.777))
    lights=[o for o in s.objects if o.type=='LIGHT' and not o.hide_render]
    original=[o.matrix_world.copy() for o in lights]
    views=[(12,0,0),(12,40,0),(3,-22,-26),(13,0,30),(12,180,0)]
    if '--validation' in sys.argv:
        views=[(6,-32,37),(16,22,-42),(22,13,51),(2,-54,-19),(12,145,77)]
    if '--confirm' in sys.argv:
        views=[(8,29,-33),(20,-10,35),(22,-28,-32),(14,32,48),(12,-123,-65)]
    for i,(shape,angle,phi) in enumerate(views):
        pose(shape)
        cam.location=center+Matrix.Rotation(math.radians(angle),3,'Z')@Vector((0,-1.6,0))
        cam.rotation_euler=(center-cam.location).to_track_quat('-Z','Y').to_euler()
        for light,m in zip(lights,original):light.matrix_world=Matrix.Rotation(math.radians(phi),4,'Z')@m
        s.render.filepath=str(out/f'{i}.png')
        bpy.ops.render.render(write_still=True)
        s.render.image_settings.file_format='OPEN_EXR'
        s.render.image_settings.color_depth='32'
        bpy.data.images['Render Result'].save_render(str(out/f'{i}.exr'),scene=s)
        s.render.image_settings.file_format='PNG'
        s.render.image_settings.color_depth='8'
        print('REFERENCE',i,flush=True)
assert digest()==before
(out/'done').write_text(before)
