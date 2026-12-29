"""Build a separate 4-sample Vulkan bridge with resolve into the normal device image."""
import sys,os,subprocess
from pathlib import Path
src=Path(__file__).resolve().parents[1]/'p02/draw.cpp'
out=Path(sys.argv[1]).resolve()
out.mkdir(exist_ok=False)
cpp=src.read_text(encoding='utf8')
for before,after in [
    ('Image rgb,depth;','Image rgb,depth,multi;'),
    ('ci.samples=VK_SAMPLE_COUNT_1_BIT;', 'ci.samples=(&a==&rgb)?VK_SAMPLE_COUNT_1_BIT:VK_SAMPLE_COUNT_4_BIT;'),
    ('image(depth,z,','image(multi,color,VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT,VK_IMAGE_ASPECT_COLOR_BIT);\n        image(depth,z,'),
    ('stats[1]=rgb.bytes;','stats[1]=rgb.bytes+multi.bytes;'),
    ('ms.rasterizationSamples=VK_SAMPLE_COUNT_1_BIT;', 'ms.rasterizationSamples=VK_SAMPLE_COUNT_4_BIT;'),
    ('transition(depth,VK_IMAGE_LAYOUT_UNDEFINED','transition(multi,VK_IMAGE_LAYOUT_UNDEFINED,VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL,VK_IMAGE_ASPECT_COLOR_BIT,VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT);\n        transition(depth,VK_IMAGE_LAYOUT_UNDEFINED'),
    ('ca.imageView=rgb.view;', 'ca.imageView=multi.view;ca.resolveMode=VK_RESOLVE_MODE_AVERAGE_BIT;ca.resolveImageView=rgb.view;ca.resolveImageLayout=VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;'),
    ('ca.storeOp=VK_ATTACHMENT_STORE_OP_STORE;', 'ca.storeOp=VK_ATTACHMENT_STORE_OP_DONT_CARE;'),
    ('for(Image* a:{&rgb,&depth})', 'for(Image* a:{&rgb,&depth,&multi})')]:
    if cpp.count(before)!=1:raise ValueError('unexpected bridge version '+before)
    cpp=cpp.replace(before,after)
(out/'aa.cpp').write_text(cpp,encoding='utf8')
if sys.argv[2:]==['--source-only']:
    sys.exit(0)
sdk=Path(os.environ['VULKAN_SDK'])
subprocess.run(['cl.exe','/O2','/std:c++17','/EHsc','/LD','/nologo','/I',str(sdk/'Include'),'aa.cpp',
                '/link','/LIBPATH:'+str(sdk/'Lib'),'vulkan-1.lib','/OUT:msaa.dll'],cwd=out,check=True)
