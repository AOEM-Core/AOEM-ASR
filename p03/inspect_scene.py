import bpy,sys,json
from pathlib import Path
src,z=map(Path,sys.argv[sys.argv.index('--')+1:])
bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
s=next(s for s in bpy.data.scenes if s.get('R8V_supplement'))
bpy.context.window.scene=s
s.view_layers[0].update()
dp=bpy.context.evaluated_depsgraph_get()
rows=[]
for ob in s.objects:
    if ob.type!='MESH' or ob.hide_render:continue
    e=ob.evaluated_get(dp)
    rows.append([ob.name,len(e.data.vertices),[m.name for m in ob.data.materials if m],[(mod.type,mod.show_render,mod.show_viewport) for mod in ob.modifiers]])
with (z/'scene.json').open('x',encoding='utf8') as stream:json.dump(rows,stream,ensure_ascii=False)
print(len(rows),flush=True)
