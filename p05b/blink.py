"""Geometry-only D87 intermediate controls. No Cycles colors or images."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from capture import base,ref,bpy,pose,configure

root,dst=sys.argv[-2:]
source=Path(root)/'Work/YA-001/Private/v009/YA-001_V009C_R8V_Detail87.blend'
before=ref.digest(source)
assert before=='30fe3eb34ab768d1e92eca5bd5960fb1df6b9305da9538d487ddd60ce79190b5'
bpy.ops.wm.open_mainfile(filepath=str(source),load_ui=False,use_scripts=False)
s=next(s for s in bpy.data.scenes if s.get('R8V_supplement'))
bpy.context.window.scene=s
c=s.objects['00 · 芽 · V09B 四组静态表情']
h=s.objects[s['F03_head']]
base.configure(s,h)
for o in s.objects:
    if o.type=='MESH':o.pass_index=1 if o==h else (8 if '虹膜' in o.name else ref.group(o.name))
dest=Path(dst)
dest.mkdir(exist_ok=False)
for i,t in enumerate((.25,.5,.75)):
    pose(c,12,11,t)
    s.view_layers[0].update()
    base.snapshot(s,h,dest,f'a{i}')
assert ref.digest(source)==before
