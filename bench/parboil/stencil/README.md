# Parboil stencil (7-point 3D Jacobi), OpenCL

Source: Parboil 2.5 `stencil` (`opencl_base`, Li-Wen Chang, University of Illinois; UIUC licence in the
file headers), as ported in Vortex `tests/opencl/stencil` at the pinned commit `ccf811e1`.
`kernel.cl` and the Parboil runtime files (`args.c`, `parboil*.{c,h}`, `ocl.*`, `gpu_info.*`) are
unchanged from that port, except the include form noted below. `128x128x32.bin` is Parboil's small input as shipped there.

    stencil <nx> <ny> <nz> <iterations> [tx] -i <input.bin>

Each iteration is one kernel launch over the interior `(nx-2) x (ny-2) x (nz-2)` points, ping-ponging two
grids. Per point: 7 loads, 1 store, 8 FLOPs (6 adds, 2 multiplies). No `__local` memory and no barriers.

## Changes from Vortex's port (host only; the kernel is untouched)

| Change | Why |
|---|---|
| Work-group `{tx,1,1}` (default `tx`=128, optional 5th argument) instead of `{1,1,1}` | Vortex's port launches 1-work-item work-groups (Parboil's `{tx,1,1}` left in a comment). That puts one thread in each warp and caps GPGPU-Sim at 64 threads per SM; neither machine is measured fairly. |
| Result check against a CPU run of the same iterations, with the port's tolerance | The port compares with `<input>.gold`, which exists only for its three small inputs and one iteration. Prints `CHECK points=… errors=…`, then `PASSED!`/`FAILED!` (the port's markers). |
| `#include "parboil.h"` instead of `<parboil.h>` (`main.cc`, `args.c`, `parboil_opencl.c`) | `vx-run` adds no `-I` for the app folder (Vortex's own Makefile did). |
| Release `d_Anext` at exit | The port leaked it, so the OpenCL context was never freed and Vortex never printed its `PERF` counters. |
| `file.c` includes `file.h` | Gives its functions C linkage when `gs-run` compiles every host file as C++. |

`gen-input.py` writes larger inputs in Parboil's format (uniform [0,1) floats, fixed seed).

On GPGPU-Sim, three OpenCL calls referenced by Parboil's (disabled) timer code are link-only stubs
(`env/stubs/cl_unimplemented.c`): `clEnqueueMarkerWithWaitList`, `clGetEventInfo`, `clGetMemObjectInfo`.
