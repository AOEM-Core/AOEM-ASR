# R01A · Precision and residency

Run `python -B r01/audit.py ASSET` on the compiler machine. The aggregate result is in [R01A-layout.json](../reports/R01A-layout.json). This is an offline numerical experiment. The tested executable retains the P06E graph.

The three fitted terms for the inverse square root of GGX D are approximately √π times r⁻², −u²r⁻² and u²r², where u is the clamped half-vector cosine and r is roughness. Replacing the fitted magnitudes by √π and factoring 1−u² gives

```
q = r*r
b = (1-u)*(1+u) + (q*u)*(q*u)
D = (q/b)^2 / pi
```

Near unit u, this avoids subtracting large, independently rounded numbers. The test uses FP64 GGX as oracle, FP32 candidate arithmetic and a separate round trip through binary16 for roughness. The 597,254 points include asset quantiles and a stress grid near the highlight peak. Maximum relative error was 1.49e-5 for the fitted form, 5.21e-7 for the rearranged analytic form and 1.73e-3 with half storage. This checks D only. No claim of a visible gain, faster GPU execution, automated discovery of the rearrangement or bitwise identity to a driver using fused instructions.

The roughness buffer would save less than 1 MiB at half precision. The pose and hair banks occupy about 349 MB together. Their layout is the better target for a future compression test. The current profile retains full precision. Offline checks validate sizes, ribbon adjacency, index ranges and references to absent vertices across the 27 stored mesh states. Zero missing references does not rule out surface collisions.
