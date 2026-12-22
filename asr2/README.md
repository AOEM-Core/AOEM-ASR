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

## R01D-13 through 15 integration branch

The viewer can load version 1 and version 2 bundles. Recompile the bundle
for the new transport path. Version 2 disables the unused legacy shadow pass
that would overwrite history. A fragment-to-transfer execution dependency
orders previous-frame reads before the resolve copy. The 128-byte push block
carries a static-frame count. Changes reset accumulation. Static views reuse
the resolved linear RGB and pack a diffuse direction into alpha. This is
screen-local history without reprojection, denoising or a learned spatial field.
The direction comes from the highest total-radiance sample in the last batch,
which may include unrelated direct light. Moving shots still need separate QA.

Emitter selection traverses a centroid-split heap with bounds over poses.
Forward and reverse queries share receiver-distance and power weighting.
Run python asr2/check_heap.py for the CPU layout check. The 11 sizes and 3
receivers passed. This is a custom proposal, not full Cycles light tree parity.
Texture programs now drive hit roughness and metallic as well as base color.
Mixed closure picking derives the threshold from the Cycles picker and checks
the CSD product proposal with independent draw and total weight variables.
The interval residual is reused for conditional diffuse sampling. Three fits
returned degree two. Loop scheduling and other closures still use templates.

Build probe.cpp beside the generated viewer.cpp with the viewer compile flags
and console subsystem. Pass one trusted bundle path. This no-window diagnostic
prints GPU timestamp sums in milliseconds for 64 submissions with null output.
On RTX 5090, 1920x1080, one sample, four bounces, a synthetic diffuse/mirror
sphere and two emissive spheres gave median 2.379 ms, P95 3.091 ms, max 12.015 ms.
A separate one-frame diagnostic readback after accumulation had finite pixels.
These numbers exclude presentation and are not digital-human benchmarks.
Full material coverage, whole-integrator synthesis and matched Cycles validation
are still open. No release acceptance or performance claim for other scenes.

## R01D-16 viewer correction

Mirrored return segments use the same endpoint order as the outgoing segment,
with inverted blend factor. A full asset compatibility diagnostic had previously
lost the Vulkan device at the closed endpoint. The failure did not recur in a
576-frame retry or the subsequent 192-frame candidate run. Cause remains
unconfirmed. These were offscreen runs, not sustained performance acceptance.
The version 2 post pass now outputs linear values to the float attachment since
the viewer blits to an sRGB swapchain. Recompile version 2 assets to apply it.
Do not infer v2 integrator performance from compatibility bundles.
