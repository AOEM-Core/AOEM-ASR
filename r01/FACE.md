# R01C face candidate

Baseline 2b8110b. Use the same packed asset with a freshly built viewer and both matching shaders. The ordinary draw repurposes the reference offset for the fine-fiber index count. Reference mode still uses the plate offset. The second pipeline blends only brow and lash RGB over depth-tested geometry, retaining the underlying diffusion tag. No new per-frame upload or image readback. No AOEM or source asset change.

Run both viewers with --check, --check --validation and --check --confirm in separate directories. Encode diagnostic PNGs with inspect_frames.py for each directory. Run paired.py OLD NEW REF for each set and face_check.py REF OLD NEW on the first set. The latter reports [display, linear] RGB MAE for each input in order. These are reused views, not blind tests.

| Window | Display old | Display candidate |
|---|---:|---:|
| Four face rectangles, equal weight | .0248385 | .0240448 |
| Frontal brows | .02565 | .02238 |
| Frontal eyes | .03276 | .03074 |
| Frontal midface | .00754 | .00754 |
| Frontal lips | .01219 | .01219 |
| Turned cheek | .02415 | .02186 |

Four-crop linear MAE moved from .0302039 to .0295385. Across all 15 foreground unions display MAE moved from .0546470 to .0546537 and linear from .0796521 to .0794718. Eight views regressed on display, worst +0.69%. Keep the previous build for comparison. The cheek correction targets cool contamination in the neutral projection. Neck shading, reflection cards and reduced reflection in the laugh state remain approximations. Stronger lip highlights and a smile tint were tried and dropped after local regressions.

Native probe exercised 24 poses, mouth, blink, gaze, orbit, zoom and lighting. Reference plate maximum code error was zero. These smoke checks do not establish long-run performance or visual parity.
