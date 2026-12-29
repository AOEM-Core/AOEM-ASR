"""Build the R01 offscreen renderer without creating a Vulkan device."""
from pathlib import Path
from hashlib import sha256
import json, os, shutil, subprocess, sys

here=Path(__file__).resolve().parent
repo=here.parent
out=Path(sys.argv[1]).resolve()
out.mkdir(exist_ok=True,parents=True)
headers=next((p for p in (
    Path(os.getenv('VULKAN_INCLUDE_DIR','/usr/include')),
    Path.home()/'.cache/aoem-code/cutter-2.5.0-dev/dependencies/root/usr/include'
) if (p/'vulkan/vulkan.h').is_file()),None)
if not headers:
    raise RuntimeError('Set VULKAN_INCLUDE_DIR to the Vulkan 1.3+ include tree')
subprocess.run([sys.executable,'-B',repo/'r01/build.py',out,'--offscreen-core'],check=True)
subprocess.run([os.getenv('CXX','g++'),'-std=c++17','-O2','-fPIC','-shared','-fvisibility=hidden',
                '-I',headers,'-I',out,here/'bridge.cpp','-o',out/'libasr_cell.so','-l:libvulkan.so.1'],check=True)
for stage in ('vert','frag'):
    dst=out/(stage+'.spv')
    subprocess.run(['glslc','--target-env=vulkan1.3','-O','-I',out,here/('volume.'+stage),'-o',dst],check=True)
    if shutil.which('spirv-val'):
        subprocess.run(['spirv-val','--target-env','vulkan1.3',dst],check=True)
def hashes(base,files):
    return {f:sha256((base/f).read_bytes()).hexdigest() for f in files}
source=hashes(repo,['p02/draw.cpp','p03c/msaa.py','r01/build.py','r01/passes.inc',
                    'reports/P06E-formula.json','cell/build.py','cell/bridge.cpp',
                    'cell/volume.vert','cell/volume.frag','cell/observer.py'])
products=hashes(out,['libasr_cell.so','bridge.inc','vert.spv','frag.spv','distribution.glsl'])
(out/'asr-build.json').write_text(json.dumps(dict(source=source,products=products,
    volume_layout='asr.mask.tzyx.1',spirv_val=bool(shutil.which('spirv-val'))),indent=2)+'\n')
print('Built R01 offscreen renderer',products)
