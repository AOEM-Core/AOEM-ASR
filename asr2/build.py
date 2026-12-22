from pathlib import Path
import os,sys,subprocess
here=Path(__file__).resolve().parents[1]/'r01'
old=(here/'viewer.cpp').read_text(encoding='utf8')
def section(a,b):return old[old.index(a):old.index(b,old.index(a))]
source=Path(__file__).with_name('viewer.in').read_text(encoding='utf-8-sig')
source=source.replace('MOUSE_EVENTS',section('switch(msg)','case WM_KEYDOWN:')).replace('CONTROLS',section('if(key==VK_SPACE)','if(key==VK_TAB)')).replace(' WINDOW\n',' '+section('WNDCLASSW','\n }').replace('芽','')+'\n')
out=Path(sys.argv[1]).resolve()
out.mkdir()
build=(here/'build.py').read_text().split('model=json.loads')[0]
build=build[build.index('root=here.parent'):]
exec(compile(build,'bridge_builder','exec'))
bridge=out/'bridge.inc'
s=bridge.read_text()
s=s.replace('ca.clearValue.color={{.8829268f,.76249206f,1.4144852f,0.f}};', 'memcpy(ca.clearValue.color.float32,sceneClear,sizeof(sceneClear));')
marker="if(shadow&&ref)"
if s.count(marker)!=1:raise ValueError("unexpected bridge shadow pass")
s=s.replace(marker,"if(shadow&&(ref||args[11]==0xbf800000u))")
marker="vkCmdCopyImageToBuffer(cmd,rgb.obj,VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL,scene.obj"
if s.count(marker)!=1:raise ValueError("unexpected resolve path")
s=s.replace(marker,"""vkCmdPipelineBarrier(cmd,VK_PIPELINE_STAGE_FRAGMENT_SHADER_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,0,0,nullptr,0,nullptr,0,nullptr);
                """+marker)
bridge.write_text('static float sceneClear[4];\n'+s)
(out/'viewer.cpp').write_text(source,encoding='utf8')
sdk=Path(os.environ['VULKAN_SDK'])
subprocess.run(['cl.exe','/nologo','/std:c++17','/utf-8','/MT','/O2','/EHsc','/I'+str(sdk/'Include'),'viewer.cpp','/Fe:ASR-Viewer.exe','/link','/SUBSYSTEM:WINDOWS',str(sdk/'Lib/vulkan-1.lib'),'user32.lib','gdi32.lib','shell32.lib'],cwd=out,check=True)
