"""Display AOEM radiance outputs with D87's recorded Blender color settings."""
from pathlib import Path
import bpy, sys, json, argparse
p=argparse.ArgumentParser()
p.add_argument('--studio',type=Path,required=True)
p.add_argument('--run',required=True)
p.add_argument('--bench',required=True)
a=p.parse_args(sys.argv[sys.argv.index('--')+1:])
assert a.run.isalnum() and a.bench.isalnum()
src=a.studio/'Scratch/YA-001/v009/ASR/P02'/a.run
out=a.studio/'Review/YA-001/Private/v009/ASR'/a.run/a.bench
plan=json.loads((src/'plan.json').read_text(encoding='utf8'))
assert (src.parent/a.bench/'scores.json').exists()
assert bpy.app.version_string==plan['blender']
out.mkdir(exist_ok=False)
s=bpy.context.scene
view=s.view_settings
view.view_transform=plan['view']
view.look=plan['look']
view.exposure=plan['exposure']
view.gamma=plan['gamma']
fmt=s.render.image_settings
fmt.media_type='IMAGE'
fmt.file_format='PNG'
fmt.color_mode='RGB'
fmt.color_depth='16'
fmt.color_management='FOLLOW_SCENE'
for row in json.loads((src.parent/a.bench/'scores.json').read_text(encoding='utf8'))['rows']:
    name=row['name']
    im=bpy.data.images.load(str(src.parent/a.bench/(name+'.exr')),check_existing=False)
    assert im.is_float and list(im.size)==plan['size']
    im.save_render(str(out/(name+'.png')),scene=s)
    bpy.data.images.remove(im)
print('ASR preview images',len(list(out.glob('*.png'))))
