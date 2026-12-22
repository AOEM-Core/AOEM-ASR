"""Run in an isolated background Blender process. No save, bake or render."""
import bpy,json,sys
from pathlib import Path
import numpy as np
config,dest=map(Path,sys.argv[sys.argv.index('--')+1:])
spec=json.loads(config.read_text(encoding='utf-8-sig'))
scene=bpy.context.scene
spec['kernelLimits']['max_volume_bounce']=int(scene.cycles.volume_bounces)
spec['kernelLimits']['transparent_max_bounce']=int(scene.cycles.transparent_max_bounces)
dest.mkdir()
sys.path.insert(0,str(Path(__file__).resolve().parent))
from graph import Graph
from textures import Baker
baker=Baker(dest)
graph=Graph(None)
def socket(node,name):
    return graph.read(node.inputs[name])
def compile_material(material):
    if not material or not material.node_tree:raise ValueError('material without nodes')
    outputs=[n for n in material.node_tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output and n.target in ('ALL','CYCLES')]
    if len(outputs)!=1:raise ValueError(material.name+' requires one active surface')
    output=outputs[0]
    if output.inputs['Volume'].is_linked or output.inputs['Displacement'].is_linked:raise ValueError(material.name+' unsupported volume/displacement')
    leaves=graph.shader(output.inputs['Surface'],lambda node:compile_leaf(material,node))
    if len(leaves)==1:return leaves[0][1]
    if any(leaf['closure'] in ('huang','chiang') for _,leaf in leaves) or graph.normal_map:
        raise ValueError('mixed closures require common unperturbed frame')
    return dict(closure='mixture',components=leaves)

def compile_leaf(material,node):
    if node.type in ('BSDF_PRINCIPLED','BSDF_HAIR_PRINCIPLED'):
        hair=node.type=='BSDF_HAIR_PRINCIPLED'
        if hair and (node.model not in ('CHIANG','HUANG')):
            raise ValueError('unsupported fiber model')
        def value(key):
            x=socket(node,key)
            return list(x[:3]) if hasattr(x,'__len__') else float(x)
        for pin in node.inputs:
            if pin.enabled and pin.is_linked:
                if pin.name=='Normal' and not hair:
                    normal=pin.links[0].from_node
                    if normal.type!='NORMAL_MAP' or normal.space!='TANGENT':raise ValueError('require tangent normal map')
                    graph.normal_map=normal
                    continue
                if pin.name in ('Tangent','Normal','Coat Normal','Random'):raise ValueError('unlowered '+pin.name)
                socket(node,pin.name)
        if 'Weight' in node.inputs and value('Weight')!=1:raise ValueError('closure weight')
        if hair:
            if node.parametrization=='COLOR':
                hair_color=value('Color');pigment=[0]*4
            elif node.parametrization=='MELANIN':
                hair_color=value('Tint');pigment=[value('Melanin'),value('Melanin Redness'),value('Random Color'),1]
            elif node.parametrization=='ABSORPTION':
                hair_color=[0]*3;pigment=[*value('Absorption Coefficient'),2]
            else:raise ValueError(node.parametrization)
        if hair and node.model=='HUANG':
            extra=[[value('Roughness'),value('Roughness'),value('Aspect Ratio'),value('Offset')],
                   [value('Random Roughness'),value('Reflection'),value('Transmission'),value('Secondary Reflection')],pigment]
            return dict(closure='huang',reflectance=hair_color,radiance=[0]*3,ior=value('IOR'),layers=extra)
        if hair:
            extra=[[value('Roughness'),value('Radial Roughness'),value('Coat'),value('Offset')],
                   [value('Random Roughness'),0,0,0],pigment]
            rgb=hair_color;em=[0]*3
        else:
            if value('Thin Film Thickness') and (value('Metallic') or value('Thin Film IOR')<=0):
                raise ValueError('unlowered surface features')
            if value('Subsurface Weight') and (node.subsurface_method!='RANDOM_WALK' or value('Subsurface Anisotropy')):
                raise ValueError('only isotropic random walk')
            rgb=value('Base Color');em=[c*value('Emission Strength') for c in value('Emission Color')]
            extra=[[value(k) for k in ('Roughness','Metallic','Transmission Weight','Specular IOR Level')],
                   [*value('Subsurface Radius'),value('Subsurface Weight')],
                   [value(k) for k in ('Subsurface Scale','Coat Weight','Coat Roughness','Coat IOR')],
                   [*value('Specular Tint'),value('Sheen Weight')],
                   [*value('Sheen Tint'),value('Sheen Roughness')],
                   [*value('Coat Tint'),value('Subsurface IOR')],[value('Diffuse Roughness'),value('Anisotropic IOR Level'),value('Anisotropic Rotation'),value('Alpha')],[value('Thin Film Thickness'),value('Thin Film IOR'),0,0]]
        if not hair:
            extra[7][2:]=[baker.compile(node.inputs[key],graph) for key in ('Roughness','Metallic')]
        return dict(colorProgram=0 if hair else baker.compile(node.inputs["Base Color"],graph),closure='chiang' if hair else 'principled',reflectance=rgb,radiance=em,ior=value('IOR'),layers=extra)
    kind={'BSDF_DIFFUSE':'diffuse','BSDF_GLASS':'dielectric','BSDF_ANISOTROPIC':'mirror','BSDF_GLOSSY':'mirror','EMISSION':'emission'}.get(node.type)
    if not kind:raise ValueError(material.name+' unsupported closure '+node.type)
    if kind!='emission' and (socket(node,'Roughness')!=0 or node.inputs['Normal'].is_linked):raise ValueError(material.name+' requires rough or normal-mapped closure')
    if 'Anisotropy' in node.inputs and socket(node,'Anisotropy')!=0:raise ValueError('anisotropy not supported')
    rgb=np.asarray(socket(node,'Color')[:3])
    result={'closure':kind,'reflectance':[0,0,0],'radiance':[0,0,0]}
    if kind=='emission':result['radiance']=(rgb*socket(node,'Strength')).tolist()
    else:result['reflectance']=rgb.tolist()
    if kind!='emission':result['colorProgram']=baker.compile(node.inputs['Color'],graph)
    if kind=='dielectric':result['ior']=socket(node,'IOR')
    return result
def read_volume(obj):
    if obj.type!='MESH' or len(obj.material_slots)!=1:raise ValueError('volume requires one boundary mesh and one material')
    mesh=obj.data
    points=np.array([tuple(obj.matrix_world@v.co) for v in mesh.vertices],dtype=np.float32)
    lo,hi=points.min(0),points.max(0)
    mesh.calc_loop_triangles()
    faces=np.asarray([tuple(t.vertices) for t in mesh.loop_triangles],dtype=np.int64)
    if not len(faces):raise ValueError('empty boundary')
    from collections import Counter
    edges=Counter((int(a),int(b)) for tri in faces for a,b in zip(tri,np.roll(tri,-1)))
    if any(a==b or count!=1 or edges[b,a]!=1 for (a,b),count in edges.items()):
        raise ValueError('volume boundary must be closed, manifold and consistently wound')
    triangles=points[faces].astype(np.float64)
    a,b,c=(triangles-lo).transpose(1,0,2)
    if np.any(np.linalg.norm(np.cross(b-a,c-a),axis=1)==0):raise ValueError('degenerate medium boundary')
    sign=np.sum(a*np.cross(b,c))
    if sign==0:raise ValueError('zero signed volume')
    if sign<0:triangles=triangles[:,::-1]
    boundary=triangles.tolist()
    mat=obj.material_slots[0].material
    if getattr(getattr(mat,'cycles',None),'volume_space','WORLD')!='WORLD':
        raise ValueError('require world-space volume coefficients')
    outputs=[n for n in mat.node_tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output and n.target in ('ALL','CYCLES')]
    if len(outputs)!=1 or outputs[0].inputs['Surface'].is_linked or outputs[0].inputs['Displacement'].is_linked:raise ValueError('volume-only boundary')
    evaluator=Graph(None)
    def coefficients(node):
        if node.type not in ('VOLUME_ABSORPTION','VOLUME_SCATTER','PRINCIPLED_VOLUME'):raise ValueError(node.type)
        val=lambda name:evaluator.read(node.inputs[name])
        density=max(float(val('Density')),0.)
        color=np.asarray(val('Color')[:3])
        a=np.zeros(3);s=np.zeros(3);g=0.;em=np.zeros(3)
        if node.type=='VOLUME_ABSORPTION':a=1.-color
        else:
            if getattr(node,'phase','HENYEY_GREENSTEIN')!='HENYEY_GREENSTEIN':raise ValueError('unsupported phase')
            s=color;g=float(val('Anisotropy'))
            if node.type=='PRINCIPLED_VOLUME':
                em=max(0.,float(val('Emission Strength')))*np.asarray(val('Emission Color')[:3])
                for label in ('Blackbody Intensity','Density Attribute','Color Attribute'):
                    if label in node.inputs and val(label):raise ValueError('unsupported '+label)
                a=np.maximum(1.-color,0.)*np.maximum(1.-np.sqrt(val('Absorption Color')[:3]),0.)
        return density*a,density*s,g,em
    return [dict(emission=(w*em).tolist(),boundary=boundary,lower=lo.tolist(),upper=hi.tolist(),absorption=(w*a).tolist(),scattering=(w*s).tolist(),anisotropy=g)
            for w,(a,s,g,em) in evaluator.shader(outputs[0].inputs['Volume'],coefficients)]

objects=[scene.objects[name] for name in spec['objects']]
if not objects or any(o.type not in ('MESH','CURVES') for o in objects):raise ValueError('select meshes or hair curves')
positions=[];normals=[];axes=[];profiles=[]
for pose in spec['poses']:
    scene.frame_set(pose['frame'])
    dg=bpy.context.evaluated_depsgraph_get()
    media=list(spec.get('media',[]))
    for name in spec.get('volumeObjects',[]):
        if name in spec['objects']:raise ValueError('volume also selected as surface')
        media.extend(read_volume(scene.objects[name].evaluated_get(dg)))
    xyz=[];nor=[];ids=[];faces=[];materials=[];correspondence=[]
    axis=[];profile=[];regions=[];fiber_ids={}
    for region,ob in enumerate(objects):
        obj=ob.evaluated_get(dg)
        if obj.type=='CURVES':
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            graph=Graph(None)
            import strands
            strands.append(obj,len(objects)+len(xyz),spec['strandSides'],compile_material,materials,xyz,nor,ids,regions,axis,faces,correspondence,profile)
            continue
        mesh=obj.to_mesh()
        graph=Graph(mesh)
        try:
            mesh.calc_loop_triangles()
            mat=obj.matrix_world
            inv=mat.to_3x3().inverted().transposed()
            reverse=mat.to_3x3().determinant()<0
            slots={};has_tangents=False
            if any(s.material and s.material.node_tree and any(n.type=='BSDF_HAIR_PRINCIPLED' for n in s.material.node_tree.nodes) for s in obj.material_slots):
                if not mesh.attributes.get('strand_tangent') or not mesh.attributes.get('strand_random') or not mesh.attributes.get('strand_id'):raise ValueError('provide point domain strand_tangent and strand_random and strand_id')
            for tri in mesh.loop_triangles:
                k=tri.material_index
                indices=[]
                for loop in tri.loops:
                    graph.begin(loop)
                    graph.normal_map=None
                    record=compile_material(obj.material_slots[k].material)
                    token=json.dumps(record,sort_keys=True,default=float,allow_nan=False)
                    if token not in slots:
                        slots[token]=len(materials)
                        materials.append(json.loads(token))
                    binding=slots[token]
                    vi=mesh.loops[loop].vertex_index
                    indices.append(len(xyz))
                    xyz.append(tuple(mat@mesh.vertices[vi].co))
                    N=mesh.corner_normals[loop].vector
                    if graph.normal_map is not None:
                        node=graph.normal_map
                        if not mesh.uv_layers.active or node.uv_map and node.uv_map!=mesh.uv_layers.active.name:
                            raise ValueError('normal map requires active tangent UV')
                        if not has_tangents:
                            mesh.calc_tangents(uvmap=mesh.uv_layers.active.name)
                            has_tangents=True
                        T=mesh.loops[loop].tangent
                        B=N.cross(T)*mesh.loops[loop].bitangent_sign
                        x,y,z=[2*float(c)-1 for c in socket(node,'Color')[:3]]
                        strength=max(0.,float(socket(node,'Strength')))
                        mapped=x*T+y*B+z*N
                        N=(N+strength*(mapped-N)).normalized()
                        if not N.length:raise ValueError('zero mapped normal')
                    nor.append(tuple((inv@N).normalized()))
                    profile.append([0]*4)
                    if any(b.get('colorProgram',0) or (b['closure']=='principled' and any(b['layers'][7][2:])) for _,b in record.get('components',[(1,record)])):
                        profile[-1]=[*graph.uv()[:2],0.,0.]
                    if record['closure']=='huang':
                        if 'strand_major' not in mesh.attributes or 'strand_radius' not in mesh.attributes:raise ValueError('Huang mesh needs strand_major and strand_radius')
                        major=mat.to_3x3()@mesh.attributes['strand_major'].data[vi].vector
                        profile[-1]=[*major.normalized(),major.length*mesh.attributes['strand_radius'].data[vi].value]
                    ids.append(binding)
                    regions.append(region)
                    if materials[binding]['closure'] in ('chiang','huang'):
                        attr=mesh.attributes['strand_id']
                        if attr.domain!='POINT' or attr.data_type!='INT':raise ValueError('strand_id must be a point integer')
                        key=(region,attr.data[vi].value)
                        regions[-1]=fiber_ids.setdefault(key,0xfffffffe-len(fiber_ids))
                        t=mat.to_3x3()@mesh.attributes['strand_tangent'].data[vi].vector
                        axis.append([*t.normalized(),mesh.attributes['strand_random'].data[vi].value])
                    elif any(b['closure']=='principled' and b['layers'][6][1]>0 for _,b in record.get('components',[(1,record)])):
                        if not mesh.uv_layers.active:raise ValueError('anisotropy needs UV tangents')
                        if not has_tangents:
                            mesh.calc_tangents(uvmap=mesh.uv_layers.active.name)
                            has_tangents=True
                        t=mat.to_3x3()@mesh.loops[loop].tangent
                        if not t.length:raise ValueError('invalid UV tangent')
                        axis.append([*t.normalized(),0])
                    else:axis.append([0]*4)
                    correspondence.append((ob.name,int(vi),int(loop),int(k)))
                faces.append(indices[::-1] if reverse else indices)
        finally:obj.to_mesh_clear()
    signature=(correspondence,materials,ids,faces,regions,media)
    if positions and signature!=first:raise ValueError('changing triangulation or animated material needs a topology adapter')
    axes.append(axis);profiles.append(profile)
    first=signature
    positions.append(np.array(xyz,'<f4'));normals.append(np.array(nor,'<f4'))
n=len(positions)
for name,arr in {'profile':np.asarray(profiles,'<f4'),'axis':np.array(axes,'<f4'),'region':np.array(regions,'<u4'),'positions':positions,'normals':normals,'materialIds':np.array(ids,'<u4'),'selector':np.zeros((n,n),'<u4'),'triangles':np.array(faces,'<u4')}.items():
    np.save(dest/(name+'.npy'),arr,allow_pickle=False)
spec.update(colorPrograms=baker.programs,textures=['texture%d.npy'%i for i in range(len(baker.images))],media=media,profile='profile.npy',axis='axis.npy',region='region.npy',positions='positions.npy',normals='normals.npy',materialIds='materialIds.npy',selector='selector.npy',triangles=['triangles.npy'],materials=materials)
(dest/'asset.json').write_text(json.dumps(spec,ensure_ascii=False,indent=2),encoding='utf8')
