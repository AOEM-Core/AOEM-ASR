# R01C · Independent Vulkan viewer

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
* Material approximations include wrapped diffuse with baked response, view-dependent strand lobes, soft shadow sampling, and a Fresnel/glint approximation on the original corneal surface with refracted iris profile lookup. No full scattering transport, multiple refractive interfaces or simulated hair dynamics. Scalp curves use sampled original points plus endpoints. Two different eyelid topologies select their own index buffers and switch immediately. Other transitions interpolate compatible vertex banks. Blink and gaze are individual modes.


## Offline control probe

Build with `python -B r01/build.py build --probe`. Put a trusted local YA.asr beside the generated shaders and run probe.exe from that directory after timing runs. It exercises the same C++ event handler without injecting OS input, checks the reference toggle in both directions, renders all 24 pose slots, and requires changed pixels for the five nonneutral speech slots, full and intermediate blink, both gaze directions, light controls, zoom and orbit. It reads diagnostic frames only. Foreground coverage and numeric checks do not certify visual quality or prevent interpenetration.


## R01B additions

The compiler packs per-state corneal positions and normals in a versioned optional block at header slot 63. Header slot 63 is zero in A. Both surfaces must have corresponding indices. B shades the outer surface instead of adding a transparent draw. Displacement uses the interpolated gap and a refracted view ray, with a radial optical profile carried from P05B. The material pass adds a wet lobe, sky and back-light response for hair, and warm ear transmission. The post pass uses coverage hints for hair filtering and a short-range, material-restricted skin diffusion approximation. Mixed MSAA boundaries can misclassify hints. This remains an approximation to volumetric scattering.

Run `python -B r01/paired.py A_OUTPUT B_OUTPUT REF` after the two diagnostic runs. [Matching-mask results](../reports/R01B-paired.json) use the same foreground union for both candidates. The mean of the five display errors fell from 0.07203 to 0.06314 and linear errors from 0.08810 to 0.08581. These are development comparisons, not held-out scenes. Backlit hair is still a major difference.

For a visible endurance test, start --soak without hiding the window in a fresh directory, wait for normal exit, then run analyze.py. The additional window_pass flag requires continuous sampled visible, non-minimized, full-resolution live rendering, all actions, all pose IDs, at least 60 frames in every full second and the duration and P95 gates. OS visibility does not certify unobstructed screen pixels or physical scanout. The test uses a steady clock and GPU timestamps, with no image capture.


### Window workload isolation

The [initial visible run](../reports/R01B-interrupted.json) completed normally but failed window_pass. There were 59 reference-mode samples and a 1932.9 ms frame interval with only 6.14 ms inside render. This localizes the largest gap outside render without identifying its exact cause. The repeat uses the same shaders and asset. Only --soak gates interaction, including the controls, modal help and system move command. Esc and close still stop the test. Normal interactive playback is independent. The analysis thresholds are unchanged.


### R01B2 verified repeat

[Full timing summary](../reports/R01B2-timing.json) for 2f441dc, RTX 5090, native 1920 × 1080. A normal exit followed 1,800.996 s and 297,146 real-time frames. All 3,265 window samples satisfied the visibility, size and live-mode checks, with all actions covered. Mean throughput was 164.99 FPS, minimum 157 frames per full second. Interval P95 was 6.436 ms and GPU P95 was 2.910 ms. Ten intervals exceeded 16.67 ms with a maximum of 37.294 ms. This passes the stated percentile and sustained throughput gates, without guaranteeing every individual frame deadline.

Measured scene, color and depth allocations together were 705.04 MiB (excludes driver and swapchain). The matching display and linear comparison in R01B uses the same shader and asset bytes. A fresh offline control probe rendered all 24 poses and observed changes for speech, blink, gaze, zoom, orbit and light controls. The maximum sRGB code difference when replaying the five plates was zero. This checks reference playback, not visual equivalence of the live renderer to Cycles.


### R01C · Hair, skin and eyes

The compiler samples every other scalp point plus endpoints. Its optional optical stream packs normalized strand progress, root-correlated variation, layer and per-curve variation into four bytes per retained point. The fourth component of the cornea metadata gives the point count. The compiler also integrates neutral hair density in a 3 mm grid with a 12 mm kernel scale and packs the resulting occlusion hint in the fractional portion of skin tags. This is an ambient approximation, not a per-frame voxel update. The render loop reuses the same GPU-resident buffer, 128-byte controls, AOEM table and Vulkan passes. Curve geometry varies with pose. Highlights respond to key and view direction.

The skin filter now works before the sampled display transform. The shader uses a short diffusion approximation, light transmission at the ear and contact near exposed lids. The initial revision exposed the old flat dark fallback on downcast lower lids. The final version shades the 113-column lid strips from margin to outer edge. Iris response uses pose-interpolated displacements and two approximate reflected light cards. Screen-space mixing and radial profile sampling are approximations. Neither the card positions nor the skin response are a full light transport solution.

Three [five-view series](../reports/R01C-quality.json) compare the same masks, cameras and Cycles references. Use --references alone, --references --validation and --references --confirm in fresh extraction folders. Use --check with the corresponding optional flag in fresh executable folders. Repeat using the prior bridge, shaders and matching B2 asset with the diagnostic camera definitions from 2f7cb26. Run inspect_frames.py and paired.py as above. review.py takes a new output directory then three groups of four paths each (reference, baseline, candidate, paired JSON). It only copies existing PNGs and writes an offline comparison page. No end-user or reference assets are published.

The first two series were used in development. The last five were rendered after freezing 2f7cb26. The equal-view mean absolute display error dropped by 13.74% on those five, with 5.91% lower linear error. One exception is the downward-looking focus pose, whose display error increased 5.62% with dark lateral hair. The original front rectangles improved by 21.02% (hair), 22.86% (eyes) and 7.80% (skin) in display RGB. These are specific crop comparisons, not material segmentation or perceptual scores.


[Visible endurance run](../reports/R01C-timing.json) on RTX 5090 for 2f7cb26 finished normally after 1,800.995 seconds, with 297,117 frames, 164.97 FPS mean and 159 frames in the slowest full second. All 3,265 sampled window states passed the live 1920 × 1080 checks. Interval P95 was 6.462 ms and GPU P95 2.831 ms. There were 18 intervals over 16.67 ms, with a maximum of 26.120 ms. Main scene, color and depth allocations grew from 705.04 to 772.88 MiB, excluding swapchain and driver. The separate offline probe covered 24 poses and detected changes for blink, gaze, speech, camera and light inputs. Reference replay had zero maximum channel code difference.
