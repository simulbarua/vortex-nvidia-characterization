#!/usr/bin/env python3
# Parboil stencil input: nx*ny*nz float32 in [0, 1), raw little-endian, as Parboil's own .bin files
# (128x128x32.bin here is Parboil's, from Vortex tests/opencl/stencil). Larger grids are generated
# with a fixed seed, so a given size always gives the same file (sha256 recorded by the driver).
#   gen-input.py <nx> <ny> <nz> <out.bin> [seed]
import array, random, sys
nx, ny, nz = (int(x) for x in sys.argv[1:4]); out = sys.argv[4]
seed = int(sys.argv[5]) if len(sys.argv) > 5 else 214
r = random.Random(seed)
n = nx * ny * nz
with open(out, 'wb') as f:
    step = 1 << 20
    for i in range(0, n, step):
        array.array('f', (r.random() for _ in range(min(step, n - i)))).tofile(f)
