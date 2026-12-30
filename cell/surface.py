"""Optional R01 display mode for single-channel nuclear time stacks."""
from pathlib import Path
from hashlib import sha256
import json, subprocess, shutil, sys


def build(root):
    repo=Path(__file__).resolve().parents[1]
    meta=root/'asr-build.json'
    doc=json.loads(meta.read_text())
    code=(repo/'cell/volume.frag').read_text()
    prefix,sep,_=code.partition('    // Traverse each crossed voxel')
    if not sep or prefix.count('void main()')!=1:
        raise ValueError('Unknown ASR ray setup')
    functions,ray=(repo/'cell/isosurface.glsl').read_text().split('// RAY')
    source=prefix.replace('void main()',functions+'void main()')+ray
    dst=root/'surface.spv'
    subprocess.run(['glslc','--target-env=vulkan1.3','-O','-I',root,'-fshader-stage=frag',
                    '-','-o',dst],input=source.encode(),check=True)
    if shutil.which('spirv-val'):
        subprocess.run(['spirv-val','--target-env','vulkan1.3',dst],check=True)
    for name in ('cell/surface.py','cell/isosurface.glsl'):
        doc['source'][name]=sha256((repo/name).read_bytes()).hexdigest()
    doc['products'][dst.name]=sha256(dst.read_bytes()).hexdigest()
    meta.write_text(json.dumps(doc,indent=2)+'\n')


if __name__=='__main__':
    build(Path(sys.argv[1]).resolve())
else:
    from .observer import Renderer

    class SurfaceRenderer(Renderer):
        def __init__(self,build_dir,*args):
            super().__init__(build_dir,*args)
            root=Path(build_dir)
            self._raw=self._shaders[1]
            self._smooth=(root/'surface.spv').read_bytes()
            doc=json.loads((root/'asr-build.json').read_text())
            if sha256(self._smooth).hexdigest()!=doc['products']['surface.spv']:
                raise ValueError('Changed surface shader')

        def select(self,smooth):
            """Caller holds the scene lock. Select before the next upload."""
            self._shaders[1]=self._smooth if smooth else self._raw

        def frame(self,yaw,pitch,zoom=1.48,cut=None,channels=2,light=0.,frame_index=0):
            if channels!=2:
                raise ValueError('Single nuclear channel required')
            return super().frame(yaw,pitch,zoom,cut,channels,light,frame_index)
