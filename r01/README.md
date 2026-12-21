# R01A · Independent Vulkan viewer

Windows x64 research build. The viewer consumes a local trusted asset for the same Vulkan device UUID as the sealed AOEM table. No character data or compiled assets ship with this repository.

## Build and run

In an x64 MSVC developer shell with Python 3.11+, Vulkan SDK, glslc and spirv-val on PATH, from repository root

```
python -B r01/build.py build
```

Copy ASR-Viewer.exe, vert.spv and frag.spv next to the privately compiled YA.asr in a writable folder. Launch the executable. P02 graphics, P03C 4x MSAA, the P05B presentation path and the P06E distribution are reused. No Python, Blender, UE, search, model training or CPU-frame transfers in interactive playback. AOEM supplies the precomputed response table. Only graphics work runs here. No new compute scheduler or per-frame AOEM dispatch. The scene allocation includes transient device-only shadow and postprocess storage.

| Input | Action |
|---|---|
| Left / middle drag, wheel, Space | Orbit / vertical pan, zoom, spin |
| Right drag, arrows, C | Key orientation, azimuth and intensity, light color |
| Tab, 1–6, S H A F, F6–F11 | Cycle poses, speech, expressions, situational poses |
| B / G | Neutral blink loop / eye sweep |
| F1–F5, R | Calibrated cameras, switch between matching preset and Cycles plate |
| 0, F12, Esc | Reset, help, exit |

The comparison shortcut recalls the selected calibrated camera and pose. It cannot generate live Cycles images at arbitrary angles. Reference mode uses a separate fullscreen draw. The 1920 × 1080 render target scales to the work area on smaller desktops.

## Private build pipeline

With a matching original, run Blender in background with autoexec disabled and extract.py after loading the file. Pass each argument list after `--` in a separate invocation. Use a fresh working root and new output directories.

```
mesh1
--life life1
--cloth cloth2
--references ref1
```

Use absolute output paths under the working root. The compiler expects ASR_CACHE pointing at the P05B cache with EyeSeal03, sibling EyeTrain01 under its parent, and the P06E rough.npy in the parent of the working root. With NumPy and Pillow run `python -B r01/pack.py ROOT DESTINATION`. Extraction checks the source digest before and after, writes only evaluated data and does not save the scene. The format is experimental, device-specific, little-endian, and intended only for locally generated input.

## Measurement

* `ASR-Viewer.exe --soak` runs a timed 1801 s window sweep. Keep it visible, avoid manual input. Analyze a completed soak.csv via `python -B r01/analyze.py PATH`. The interval measurement includes event processing, queue wait, acquire and presentation calls. GPU stages use timestamps. CPU submit and present are API durations. This does not measure panel scanout. Dedicated allocation sizes exclude the swapchain and driver overhead.
* `ASR-Viewer.exe --check` explicitly reads five offline frame pairs for diagnostics. Run `python -B r01/inspect_frames.py OUTPUT REF` with NumPy, Pillow and OpenEXR. Absolute RGB errors use linear EXR and display PNG separately. The union includes the rendered foreground and pixels differing from reference background. Front crops are rectangular, not segmentation masks. The display path uses a sampled Blender view transform, with approximate fabric and edge processing.
* Material approximations include wrapped diffuse with baked response, view-dependent strand lobes, soft shadow sampling, and a Fresnel/glint approximation on the iris. No full scattering transport, separate refracting cornea or simulated hair dynamics. Scalp curves use sampled original points plus endpoints. Two different eyelid topologies select their own index buffers and switch immediately. Other transitions interpolate compatible vertex banks. Blink and gaze are individual modes.


## Offline control probe

Build with `python -B r01/build.py build --probe`. Put a trusted local YA.asr beside the generated shaders and run probe.exe from that directory after timing runs. It exercises the same C++ event handler without injecting OS input, checks the reference toggle in both directions, renders all 24 pose slots, and requires changed pixels for the five nonneutral speech slots, full and intermediate blink, both gaze directions, light controls, zoom and orbit. It reads diagnostic frames only. Foreground coverage and numeric checks do not certify visual quality or prevent interpenetration.
