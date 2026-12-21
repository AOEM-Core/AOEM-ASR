"""Read-only Cycles reference with original cornea and studio catchlights."""
import sys
from pathlib import Path
from types import SimpleNamespace
import bpy
here=Path(__file__).resolve().parent
sys.path[:0]=[str(here),str(here.parent/'p05a'),str(here.parent/'p03')]
from motion import schedule
import reference as ref
import importlib.util
spec=importlib.util.spec_from_file_location('base_capture',here.parent/'p05a/capture.py')
base=importlib.util.module_from_spec(spec)
spec.loader.exec_module(base)

def pose(c,j,k,t):
    if j==12 and not t:
        return ref.pose(c,12,12,0)
    if min(j,k)>=12:
        return ref.pose(c,j,k,t)
    ref.pose(c,12,12,0)
    c['01 图组']=2
    c['02 格号']=min(j,k)-5
    c['03 表情强度']=1. if j==k else float(t)
    c.update_tag()

def configure(s,h):
    base.configure(s,h)
    for o in s.objects:
        if any(k in o.name for k in ('角膜','窗光','反光','近轴柔光')):
            o.hide_render=False
        if '虹膜' in o.name or '角膜' in o.name:o.pass_index=8

def export(s,h,dest,name):
    if name not in [f'a{i}' for i in range(6)]:return
    cards=[o for o in s.objects if '角膜' in o.name]
    assert len(cards)==2
    for o in cards:o.hide_render=True
    try:base.snapshot(s,h,dest,name)
    finally:
        for o in cards:o.hide_render=False

if __name__=='__main__':
    if not __debug__:raise RuntimeError()
    root,run,mode=sys.argv[-3:]
    src=Path(ref.__file__).read_text('utf8')
    for before,after in [('640,480','1920,1080'),('ortho_scale=.080','ortho_scale=.416'),
        ('(.0005,-.087,.746)','(.0005,-.055,.806)'),
        ('    assert s.camera.data.type','    configure(s,h)\n    assert s.camera.data.type'),
        ("pose=labels[j-12]","pose=json.loads(s['F03_keys'])[j]"),
        ('        if not t:', '        if not t and j>=12:'),
        ('        s.cycles.seed=seed','        export(s,h,dest,name)\n        s.cycles.seed=seed')]:
        assert before in src
        src=src.replace(before,after)
    scope=dict(__file__=str(here/'capture.py'),__name__='session',configure=configure,export=export)
    exec(compile(src,ref.__file__,'exec'),scope)
    scope.update(pose=pose,schedule=schedule)
    scope['main'](SimpleNamespace(studio=Path(root),run=run,samples=32,mode=mode))
