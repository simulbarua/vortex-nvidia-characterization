# vortex-nvidia-characterization

CMPE 214 (SJSU, Fall 2026) project: compare Vortex, an open-source RISC-V GPU, with an
NVIDIA GPU model under matched configurations, profile workload bottlenecks, and run
hardware sensitivity tests. Both sides run **the same OpenCL source**:

- **Vortex SimX** with the Vortex POCL OpenCL runtime.
- **GPGPU-Sim** (Accel-Sim's `dev` branch) in **execution-driven** mode. No traces and
  no NVIDIA GPU are needed. The NVIDIA GPU model is a run-time choice
  (`SM86_RTX3070`, `SM80_A100`, `SM90_H100`, …).

This repository currently contains the **environment only**: one Docker image
(Ubuntu 22.04) with both simulators built and the fixes needed to run OpenCL on GPGPU-Sim.

## Quick start (x86_64 Linux with Docker)

```bash
git clone --recurse-submodules <this repo> && cd vortex-nvidia-characterization
env/build.sh                 # downloads/verifies the Vortex toolchain, builds vnc-env:latest
env/shell.sh smoke-test      # runs Vortex's OpenCL tests on both simulators
env/shell.sh                 # interactive shell; the repo is mounted at /work
```

If the default Ubuntu archive is slow from your machine, pass a nearer mirror, e.g.
`APT_MIRROR=http://mirror.math.princeton.edu/pub/ubuntu env/build.sh`.
The image is x86_64. Apple Silicon Macs can only run it under emulation, which is too slow for real runs.

## Running an OpenCL app on both simulators

An app directory holds `kernel.cl`, its headers, and the host sources. The same
directory goes to both commands:

```bash
vx-run <app-dir> "<program options>" [host sources...]                 # Vortex SimX
gs-run <app-dir> <gpu-config> "<program options>" [host sources...]    # GPGPU-Sim
```

Example with a Vortex test inside the image:

```bash
vx-run /opt/vortex/tests/opencl/vecadd "-n4096"
gs-run /opt/vortex/tests/opencl/vecadd SM86_RTX3070 "-n4096"
```

Results go to `runs/vortex/<app>/` and `runs/gpgpusim/<config>/<app>/` (`sim.log`,
`time.log`, `rc`; GPGPU-Sim also keeps the generated `kernel_*.ptx`). Vortex hardware
settings are passed with `CONFIGS="-DNUM_CORES=… -DNUM_WARPS=… -DNUM_THREADS=…"`.
`env-info` prints the pinned versions and the available GPU configs.

## What is pinned

| Component | Version |
|---|---|
| Base image | `ubuntu:22.04` (gcc 11.4) |
| Vortex | `simulators/vortex` submodule, tag v3.0 (`7fe19369`) |
| Vortex toolchain | prebuilt v3.0.1 (`vortex-toolchain-prebuilt` `8a50bcea`, ubuntu/focal build), checksums in `env/vortex-toolchain-v3.0.1.sha256` |
| GPGPU-Sim | `simulators/gpgpu-sim` submodule, accel-sim `gpgpu-sim_distribution` dev (`91880c53`) + `env/patches/gpgpu-sim/` |
| CUDA | 11.8 subset only (`ptxas`, `nvcc` version check, headers) from `nvidia/cuda:11.8.0-devel-ubuntu22.04` |
| OpenCL → PTX | clang 14 + libclc 14 (Ubuntu 22.04 packages) |

## Fixes built into the image, and why

1. **GPGPU-Sim's OpenCL library did not link.** Since the GPGPU-Sim 4.x refactor, two
   functions it needs exist only in the CUDA runtime library. The patch defines them for OpenCL.
2. **ptxas was asked for `sm_20`.** CUDA 11.8 cannot target that. The OpenCL path now uses
   the config's `-gpgpu_occupancy_sm_number`. Same patch; the CUDA path is unchanged.
3. **`clRetainDevice`/`clReleaseDevice` were missing.** Added as no-ops. Same patch.
4. **No NVIDIA driver to compile OpenCL.** GPGPU-Sim normally calls NVIDIA's driver through
   `nvopencl_wrapper`. In this image that helper is `ocl2ptx` (clang + libclc). It runs at
   `clBuildProgram` time with the host's build options, so `-D BLOCK_SIZE=…` reaches both simulators.
5. **Image and map functions missing in GPGPU-Sim.** `gs-run` links link-only stubs
   (`env/stubs/`). They are used only if a host program references them, and they fail loudly if called.
6. **POCL `.icd` path** is written for the in-image toolchain location.

The timing model of neither simulator is changed.

## Known limitations

- **`__local` buffers passed as kernel arguments** (`clSetKernelArg(k, i, bytes, NULL)`) crash
  GPGPU-Sim. Even when they don't, the memory is not counted toward occupancy. Rodinia NW and
  LUD use this pattern, so `smoke-test` expects them to fail on GPGPU-Sim. The workaround is
  fixed-size `__local` arrays inside the kernel, with the same source on both simulators.
  A proper simulator fix is still open.
- **The NVIDIA-side PTX comes from clang/libclc**, not NVIDIA's OpenCL compiler.
- **Instruction counts are at different levels**: RISC-V instructions on Vortex, PTX
  instructions on GPGPU-Sim. Their ratio is not a machine-instruction efficiency ratio.
- **The smoke test uses default configurations**, which are not matched. Its numbers are
  not a comparison.
