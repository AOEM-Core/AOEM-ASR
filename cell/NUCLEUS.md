# Nuclear surface display

Run cell/build.py then cell/surface.py with the same output directory. Import
SurfaceRenderer from cell.surface. Call select(True) for a smooth surface or
select(False) for discrete voxels before load_series. Use the same TZYX stack,
voxel pitch, camera and frame for both views. The optional renderer only
accepts the nuclear channel (2). Other scenes keep using cell.observer.Renderer.

The R01 depth and material passes evaluate the same quadratic B-spline
occupancy field. The shader refines its first half-density crossing and
transforms analytic gradients using the physical voxel pitch. The cut plane
is flat. Rendering never modifies the source mask, volume or tracking inputs.
Thin structures may disappear at the display isovalue. Mask boundaries
clipped by the acquisition window cannot be reconstructed from missing data.
Use voxel mode to inspect sampling and segmentation artifacts.
