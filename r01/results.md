# R01A · RTX 5090 native Vulkan baseline

Tested runtime 893bf3c. Native 1920 × 1080 render target, four samples, no upscaler or frame generation, 128 bytes of frame controls, zero per-frame image readbacks. The Vulkan vertex stage interpolates model states. The CPU retrieves timestamps. The two scratch uses (light-space depth and color processing) reuse one GPU buffer. See [telemetry](../reports/R01A-timing.json) and [layout](../reports/R01A-layout.json).

The first visible run ended around 330 seconds without a failure log. Cause unknown. It does not count toward the acceptance duration. The independent rerun started with the window hidden, with the same swapchain, acquire, blit and present calls. It exited normally after 1,800.999 seconds and 297,188 frames, sweeping poses, light, camera, blink and gaze. This passes the render-loop duration, throughput and P95 targets in that configuration. Visible-window endurance and display scanout remain unverified.

| Metric | Measurement |
|---|---:|
| Mean loop throughput | 165.01 frames/s |
| Minimum count per full second | 161 |
| Frame interval P50 / P95 / P99 | 6.052 / 6.495 / 6.636 ms |
| GPU P95 / maximum | 2.743 / 3.586 ms |
| Initialization | 855 ms |
| Scene + color + depth allocations | 687.51 MiB |
| Asset | 518,404,288 bytes |

The four frame intervals exceeding 16.67 ms were 22.427, 31.494, 16.805 and 22.374 ms. GPU timestamps for those iterations covered 2.508, 2.197, 2.466 and 2.226 ms respectively. The rest includes host and presentation waits. The data do not isolate the cause. Animation CPU time covers control preparation. Geometry deformation is included in GPU draw passes.

## Image checks

The [five pairs](../reports/R01A-quality.json) are ordered front, turned, laughing, open mouth and rear. Each entry contains linear EXR MAE followed by display RGB MAE in unit code values. Front display crop errors were 0.00831 skin, 0.04441 eyes and 0.04169 hair. The largest full foreground difference was at the rear (0.09114). These diagnostics use 12-sample denoised Cycles references, coarse crops and an approximate foreground union. They are development comparisons, not a blind test. Remaining differences include hair edge coverage, ear transmission, glints, jaw shading and garment response.

The offline probe found zero maximum channel-code difference when replaying the five reference plates. It rendered all 24 pose slots and detected image changes for the tested controls. This validates playback and input response only. See the [reproduction notes](README.md).
