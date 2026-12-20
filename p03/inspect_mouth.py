"""Inspect evaluated visibility after selecting a pose, including driven geometry."""
import bpy,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from reference import pose,save
src,out=map(Path,sys.argv[sys.argv.index('--')+1:])
bpy.ops.wm.open_mainfile(filepath=str(src),load_ui=False,use_scripts=False)
s=next(s for s in bpy.data.scenes if s.get('R8V_supplement'))
bpy.context.window.scene=s
c=s.objects['00 · 芽 · V09B 四组静态表情']
states=[]
for i in (12,13,16):
    pose(c,i,i,0)
    s.view_layers[0].update()
    dp=bpy.context.evaluated_depsgraph_get()
    states.append([[ob.name,ob.type,ob.hide_render,ob.hide_viewport,ob.visible_get(),len(ob.evaluated_get(dp).data.vertices) if ob.type=='MESH' else 0] for ob in s.objects])
save(out,states)
