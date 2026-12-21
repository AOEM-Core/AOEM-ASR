"""Read a linked scalar by Cycles emission bake on a temporary mesh copy. Never save a blend."""
import bpy,sys,hashlib,numpy as np
from pathlib import Path
def digest():
    with open(bpy.data.filepath,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
before=digest()
assert before=='30fe3eb34ab768d1e92eca5bd5960fb1df6b9305da9538d487ddd60ce79190b5'
s=next(s for s in bpy.data.scenes if s.get('R8V_supplement'))
bpy.context.window.scene=s
src=s.objects[s['F03_head']]
o=bpy.data.objects.new('Probe',src.data.copy())
s.collection.objects.link(o)
o.matrix_world=src.matrix_world
bpy.ops.object.select_all(action='DESELECT')
o.select_set(True)
bpy.context.view_layer.objects.active=o
mat=o.data.materials[0].copy()
o.data.materials[0]=mat
g=mat.node_tree
socket,=[n.inputs['Roughness'].links[0].from_socket for n in g.nodes if n.type=='BSDF_PRINCIPLED' and n.inputs['Roughness'].is_linked]
em=g.nodes.new('ShaderNodeEmission')
g.links.new(socket,em.inputs[0])
g.links.new(em.outputs[0],next(n for n in g.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output).inputs['Surface'])
attrs=o.data.color_attributes
layer=attrs.new(name='Probe',type='FLOAT_COLOR',domain='POINT')
attrs.active_color=layer
s.render.engine='CYCLES'
s.cycles.samples=1
s.cycles.device='CPU'
s.render.threads_mode='FIXED'
s.render.threads=4
assert 'FINISHED' in bpy.ops.object.bake(type='EMIT',target='VERTEX_COLORS',use_selected_to_active=False)
values=np.empty((len(o.data.vertices),4),'f')
layer.data.foreach_get('color',values.ravel())
r=values[:,0]
print('ROUGH',len(r),np.percentile(r,[0,1,50,99,100]),flush=True)
assert digest()==before and np.isfinite(r).all() and np.std(r)>.001
with Path(sys.argv[-1]).open('xb') as f:np.save(f,r)
