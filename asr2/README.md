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

The offline compiler uses P06D and Z3. An optional external offline process can invoke the private Student solver. The shared guard covers surface and volume count limits in the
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

## R01D-10 offline search boundary

Set ASR_CSD_EXE to a trusted local executable. The compiler sends a JSON array
of 64 [ratio, relative weight] pairs on stdin. No model, file names or material
data are sent. The process returns a JSON object with fits and a nullable program.
The accepted subset is a v1 single-term product of input zero with keys [1].
Only topology is reused. The fitted outer scale and intercept are discarded.
Each reconstructed weight has to pass the original source equivalence check.
See compiler.json csd.invoked and csd.accepted to distinguish fallback.
Unset the variable to use the original local enumeration. A process failure
aborts compilation. The viewer has no search process dependency.

The private adapter compiled the continuous fragments module at bc35116b
with its supporting Rust definitions. The original Student checkout was not
modified. On the all-feature compile, three fits yielded degree two. Both
directional forms passed the symbolic guard and spirv-val accepted the module.
This establishes a two-density rewrite only. No performance or image claim.

## R01D-11 source-driven decisions

The offline bridge selected degree one for two- and three-way balance and
degree two for two- and three-way power MIS. The third coordinate was zero
during discovery. The verifier checked all nonnegative real coordinates with
positive sum, including partitions of unity. Balance candidates are compiler
evidence only. Three-way power weights combine uniform optical mass, absorption
and distinct extinction proposals for volume emission. This proposal set is
specific to this renderer and does not implement Cycles equiangular sampling.

For the recognized Cycles roulette return expression, invert the scalar
probability numerically, discover its product degree and prove the rejection
inequality for real uniform samples in [0,1). The shader retains the Cycles
probability for survivor compensation. Floating point boundary decisions
may differ. This does not establish whole-path equivalence.

Added resident XYZ mapping for point, vector and texture transforms and named
render UV selection. Secondary UV streams remain unsupported. The merged
synthetic fragment module passed spirv-val (685196 bytes). No model or GPU
acceptance run. Full control-flow synthesis, general nodes, light tree and
guiding remain open.

## R01D-12 transport candidate

Recompile the whole bundle. Emissive triangle records now carry integer cumulative
selection boundaries in lane four. Peak area over poses and mean emitted power
determine weights with a guaranteed bucket per active face. Sampling and reverse
PDF lookup use binary search over the same resident distribution. This is a
static distribution rather than the spatial, receiver-dependent Cycles light tree.
Diffuse continuation mixes equal-count cosine proposals about the normal and
a weighted median emitter direction. Both direct and continuation PDFs account
for the mixture. No learned history or OpenPGL state is present.

For uniform box emission only, condition the third distance proposal on an
emitter centroid. Extract the angle bounds, degeneracy threshold, inverse and
density from shade_volume.h. The private solver proposed degree two after
three fits on the normalized reciprocal density. Z3 checked the resulting
identity for positive distance and angle and unrestricted signed offsets.
The physical proposal selection and shader driver remain authored logic.
This is not a general equiangular direct scattering implementation.

RGB ramp hit programs support linear, ease and constant interpolation with
strictly increasing positions. Arbitrary shader graphs remain unsupported.
Combined compile passed spirv-val at 728220 fragment bytes. No GPU timing,
scene export, visual comparison or numerical acceptance has been performed.
