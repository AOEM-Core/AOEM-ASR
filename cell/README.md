# ASR R01 on Linux · cell volumes

Use a little-endian Linux host with Python, NumPy, a C++17 compiler, Vulkan 1.3 headers and loader, glslc and a physical Vulkan 1.3 graphics device. Set VULKAN_INCLUDE_DIR for a nonstandard header location. Use a trusted local build directory.

```sh
python -B cell/build.py "$BUILD"
```

The build runs the existing P03C multisample generator on P02, then the R01 pipeline generator in offscreen mode. The Win32 presentation shell stays in the Windows build. This target uses the R01 renderer with a volume material in place of the character scene. No character cache, Blender or Win32 resources are required. The build manifest records source and binary digests.

Under the host's GPU resource guard, select a physical GPU with ASR_DEVICE_UUID or leave it unset on a single-NVIDIA system. Use one live renderer per process.

```python
from cell.observer import Renderer

# data contains one byte per isotropic voxel, x fastest, then y and z.
# Occupancy flags 1, 2 and 4 denote cell, nucleus and marker.
with Renderer(build_directory, width=640, height=480) as view:
    view.load(data, nx, ny, nz)
    rgb = view.frame(yaw=-.44, pitch=.64, zoom=1.48, cut=nz, channels=7, light=.2)
    section = view.frame(yaw=-.44, pitch=.64, cut=max(1, nz//2), channels=6, light=1.)
    print(view.stats)
```

Camera and light angles use radians. The cut retains layers [0, cut). Channel selection is a bit mask. One load packs a volume and allocates scene storage for successive frames. Each frame passes 128 control bytes to R01. A light-space pass generates a shadow map, the material pass traverses the selected label volume using voxel-boundary crossings, and the post pass filters edges and maps colour. Both intermediate images stay on device. Four-sample attachments follow R01; the fullscreen volume shader evaluates one ray per fragment. Final RGB display requires a readback, unlike native swapchain presentation. GPU timestamps exclude that readback and host encoding.

The material uses first visible hits per label and a visual approximation to shading. Compute scientific measurements separately from the masks. A virtual section changes the observed extent only. Colour and shadows have no role in fitting or validating biology.
