"""Blender background audit. Inventory only reachable surface graph nodes."""
import bpy,sys,json,hashlib
from pathlib import Path

def active(tree):
    stack=[n for n in tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output]
    visited=set()
    while stack:
        n=stack.pop()
        if n in visited:continue
        visited.add(n)
        for inp in n.inputs:
            if inp.enabled:stack.extend(link.from_node for link in inp.links if not link.is_muted)
    return visited

def inspect(o):
    rows=[]
    for m in o.data.materials:
        if not m or not m.use_nodes:continue
        for n in active(m.node_tree):
            if n.mute or n.type not in ('FRESNEL','BSDF_PRINCIPLED','BSDF_GLOSSY','BSDF_TRANSPARENT','BSDF_DIFFUSE'):continue
            params={s.name:('linked' if s.is_linked else float(s.default_value)) for s in n.inputs
                if s.type=='VALUE' and s.name in ('IOR','Roughness','Transmission Weight','Subsurface Weight','Metallic')}
            rows.append(dict(type=n.type,inputs=params))
    return rows

if not __debug__:raise RuntimeError()
s=next(s for s in bpy.data.scenes if s.get('R8V_supplement'))
path=Path(sys.argv[-1])
head=inspect(s.objects[s['F03_head']])
eyes=[inspect(o) for o in s.objects if '角膜' in o.name and not o.hide_render]
ior=[n['inputs']['IOR'] for eye in eyes for n in eye if n['type']=='FRESNEL']
assert len(ior)==2 and len(set(ior))==1 and 1<ior[0]<2
with open(bpy.data.filepath,'rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
assert sha=='30fe3eb34ab768d1e92eca5bd5960fb1df6b9305da9538d487ddd60ce79190b5'
with path.open('x',encoding='utf8') as f:
    json.dump(dict(version=bpy.app.version_string,build=bpy.app.build_hash.decode(),head=head,eyes=eyes,ior=ior[0]),f,indent=2)
