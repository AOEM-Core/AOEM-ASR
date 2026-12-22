# R01D ASR2 integration candidate 08

Build the Windows host from an x64 MSVC developer shell with the Vulkan SDK available.
Use new output directories. Point ASR_CYCLES_TABLES to the local Cycles scene/shader.tables
from Blender 02f0899d78e3. Use Python with NumPy and z3-solver, glslc and SPIRV-Tools.
Use trusted local sources only. No Blender source tables, private scenes or Student sources are bundled.

    python -B asr2/build.py HOST_DIR
    python -B asr2/build_all.py CYCLES_KERNEL_DIR COMPILE_DIR
    python -B asr2/portable.py SCENE_DESCRIPTION NEW_BUNDLE_DIR CYCLES_KERNEL_DIR

The second command compiles a synthetic all-feature permutation only. Its output cannot
be used as a scene. The third command takes the scene description from export_scene.py.
The host accepts the resulting scene.asr as argument. Do not distribute generated shader
sources or upstream assets without reviewing their licenses.

The offline compiler uses P06D and Z3. Student CGE-064 fragments::fit is crate-private
and is not invoked. The shared guard covers surface and volume count limits in the
lowered event model. The estimator and driver still use authored templates. The two
emission distance proposals operate on integrated density. No equiangular light sampler,
light tree, path guiding, arbitrary OSL or complete Cycles integrator equivalence.
The 41 scalar operations have corner and GLSL implementations. Hit evaluation is
limited to supported color programs. Unsupported hit graphs may use corner values.
No scene acceptance, GPU measurements, AOEM execution trace or cross-model tests yet.

Candidate 09 adds 11 vector operations and channel assembly to resident color
programs. Unsupported nodes with tracked image dependencies now fail export.
The synthetic permutation compiled and passed spirv-val. This does not check
scene export, numerical equivalence or rendered quality.
