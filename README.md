# vortex-nvidia-characterization

CMPE 214 (SJSU, Fall 2026) project: compare Vortex, an open-source RISC-V GPU, with an NVIDIA GPU
model under matched configurations, find where the workloads lose cycles, and run hardware
sensitivity tests. Both sides run **the same OpenCL source**:

- **Vortex SimX** (64-bit, with Vortex's NVIDIA hardware profiles) and the Vortex POCL OpenCL runtime.
- **GPGPU-Sim** (Accel-Sim's `dev` branch) in **execution-driven** mode. No traces or NVIDIA GPU are needed.

The NVIDIA GPU is a parameter. `gpus/<gpu>/` pairs a Vortex profile with a GPGPU-Sim config edited to
the same values, and every experiment takes `--gpu <gpu>`. The A100 is defined, calibrated and fully
run, on one SM and on one to eight SMs. Any other NVIDIA GPU with a Vortex profile is added with `tools/new-gpu` (see
"Compare another NVIDIA GPU" below).

**To reproduce the results, start at [REPRODUCE.md](REPRODUCE.md):** set-up, a 20-minute check, and
for every result the command, the run time, the recorded run and the numbers to expect.

Results: `results/a100/README.md` is the index. The one-SM results (November 2026) are written up in
`results/a100/REPORT.md` and `results/a100/RESULTS.md`; the multi-SM results (December 2026) in
`results/a100/10-multi-sm/README.md`.

## Layout

| Folder | What |
|---|---|
| `env/` | Docker image with both simulators (Dockerfile, patches, helper scripts `vx-run`/`gs-run`/`ocl2ptx`, stubs) |
| `simulators/` | submodules: `vortex` (`ccf811e1`), `gpgpu-sim` (accel-sim dev `91880c53`) |
| `gpus/<gpu>/` | GPU definition: Vortex profile overlays, matched GPGPU-Sim config, calibrated knobs, sweep settings; `gpus/pairs.txt` lists every NVIDIA GPU with a Vortex profile |
| `tools/` | `new-gpu` (`--list`: the GPUs Vortex has a profile for), `make-matched-config` (+ `matched_config.py`), `calibrate` |
| `bench/` | OpenCL programs: microbenchmarks, Rodinia apps; `bench/libs/`: the inlined-barrier POCL library and the patched kernel set-up code |
| `experiments/` | one folder per experiment (`01-latency` … `11-debug-log`): README.md, drivers and table scripts |
| `results/<gpu>/` | the GPU's report (`REPORT.md`) and step-by-step results (`RESULTS.md`); one folder per experiment (README.md with the results), one folder per run inside it: write-up, rows/CSV, `env/` with scripts and configs as run (no raw logs) |

## Quick start (Docker on x86_64 Linux, or on an Apple Silicon Mac under emulation)

```bash
git clone --recurse-submodules <this repo> && cd vortex-nvidia-characterization
env/build.sh                          # fetches/checks the Vortex toolchain, builds vnc-env:latest
env/shell.sh smoke-test               # Vortex's OpenCL tests on both simulators
experiments/01-latency/run            # A100 latencies on both simulators -> results/a100/01-latency/latency-<date>/
experiments/05-rodinia/run            # Rodinia on both simulators
```

If the default Ubuntu archive is slow from your machine, pass a nearer mirror, e.g.
`APT_MIRROR=http://mirror.math.princeton.edu/pub/ubuntu env/build.sh`. The image is x86_64. On Apple
Silicon it runs under emulation (Docker with Rosetta, e.g. a Colima VM with `--vm-type vz --vz-rosetta`).
Cycle counts are identical to an x86_64 host; wall time is longer.

## Compare another NVIDIA GPU

Any NVIDIA GPU that Vortex has a hardware profile for (`simulators/vortex/profiles/` at the pinned commit)
can be set up the same way as the A100. `gpus/pairs.txt` lists all of them with the GPGPU-Sim config each
is matched from; `tools/new-gpu --list` prints it:

| Match | GPUs (name = Vortex profile) | GPGPU-Sim base config |
|---|---|---|
| same GPU | `a100`, `h100`, `h200`, `qv100`, `titanv`, `rtx2060`, `rtx2060s`, `titanx`, `keplertitan` | the GPU's own (`SM80_A100`, `SM90_H100`, ...) |
| same chip | `v100` | `SM7_GV100` |
| same architecture | `t4` (Turing), `gtx1080ti`, `gtx1080`, `gtx1060`, `p100` (Pascal) | `SM75_RTX2060`, `SM6_TITANX` |
| nearest architecture | `gtx980` (Maxwell), `rtx5080` (Blackwell) | `SM6_TITANX`, `SM86_RTX3070` |
| cannot run here | `gtx480` (Fermi `sm_20`: CUDA 11.8's `ptxas` starts at `sm_35`) | |

The base config only supplies GPGPU-Sim's pipeline model, cache line formats and PTX target.
`tools/make-matched-config` overwrites its sizes, counts, latencies and clocks with the Vortex profile's
values, and `tools/calibrate` then matches the measured latencies. Only `a100` has been run so far, so
the first run of another GPU is also a test of these tools.

**Steps** (example `h100`; run from the repo root, Docker running):

1. Build the image, once (`env/build.sh`, as in the quick start).

2. Create the GPU folder (a few minutes; it reads the profile and base config from the image):

   ```bash
   tools/new-gpu h100
   ```

   This writes `gpus/h100/`: the Vortex overlays `h100_ocl` (the upstream profile with one core and the
   tensor cores off) and `h100_ocl_novm` (virtual memory also off), `gpu.env` (footprints scaled from the
   GPU's L1 and L2 sizes, GPGPU-Sim's own latency knobs as a start), `gpgpusim/gpgpusim.config` (the
   matched config) and `vortex-resolved.h` (every resolved Vortex setting). Read its warnings, and
   compare the generated config with `vortex-resolved.h`, the cache options above all. Any other
   pairing: `tools/new-gpu <name> <vortex profile> <gpgpu-sim config>`.

   Optional: rebuild the image for this profile, so runs skip a SimX rebuild (3-5 min each). The
   default image also works.

   ```bash
   VX_PROFILE=h100_ocl env/build.sh
   ```

3. Calibrate GPGPU-Sim's L1, L2 and DRAM latencies to Vortex's with the pointer chase on both
   simulators (about 20 min per pass), then check. One pass is usually enough; the A100 ended within 3%.

   ```bash
   tools/calibrate h100 --apply
   ```

   ```bash
   tools/calibrate h100
   ```

4. Write `gpus/h100/sweep-knobs.txt` (only for `08-sweep`): copy `gpus/a100/sweep-knobs.txt` and scale
   the cache sizes to the new GPU. Keep the latency setting names (`l1lat-m5`, ...) or change the CHASE
   list in `experiments/08-sweep/run`.

5. Commit `gpus/h100/`, so every result points to a fixed configuration.

6. Run any experiment with `--gpu h100`. Results go to `results/h100/<experiment>/<run>/`, each with the
   profile, config, scripts and versions as run in `env/`. Start with the latency check, then Rodinia:

   ```bash
   experiments/01-latency/run --gpu h100
   ```

   ```bash
   experiments/05-rodinia/run --gpu h100
   ```

   A100 times on 8 CPUs: latency ~20 min, Rodinia ~1.5 h, bandwidth ~4 h, sweep ~6 h (see
   `experiments/README.md`). A GPU with larger caches has larger inputs and takes longer.

7. Write `results/h100/README.md`, a README per experiment folder, and `REPORT.md` / `RESULTS.md`, as for `results/a100/`.

**What a second GPU may need** (A100 assumptions not yet checked for other GPUs):
- A 32-thread GPGPU-Sim warp, the base config's cache line formats and L1 banking, and cache sizes that
  divide evenly into sets and banks.
- At most 64 warps per SM (GPGPU-Sim's work-group cap, patch 0002); the occupancy columns of
  `experiments/05-rodinia/table.py` and `experiments/common/rwarp-one` assume 64.
- The PTX target: clang 14 generates at most `sm_86` PTX, so `sm_90` GPUs get `sm_86` PTX, which
  CUDA 11.8's `ptxas` then compiles for `sm_90` (not yet run).
- Everything models one core/SM, as for the A100.

**Reproducing a result** needs: this repo at the result's commit (`env/VERSIONS` in each run records the
repo revision and submodule pins), the image built from `env/` at that commit, and the run's driver
command (`env/` holds the driver as run). Cycle counts do not depend on the host: the A100 runs gave the
same cycles on an x86_64 server and on an Apple Silicon Mac (`results/a100/checks/`).

## Running one OpenCL app

```bash
vx-run <app-dir> "<program options>" [host sources...]                 # Vortex SimX (PROFILE, CONFIGS env)
gs-run <app-dir> <gpu-config> "<program options>" [host sources...]    # GPGPU-Sim
```

Inside the container, for example:
`gs-run /work/bench/ubench/pchase /work/gpus/a100/gpgpusim "-b65536 -w1 -i256"`.
Results go to `runs/` (`sim.log`, `time.log`, `rc`). Vortex settings: `PROFILE=<profile>` and
`CONFIGS="-DVX_CFG_<NAME>=<value> ..."`. The experiment drivers set these for you.

## What is pinned

| Component | Version |
|---|---|
| Base image | `ubuntu:22.04` (gcc 11.4) |
| Vortex | `simulators/vortex` submodule, upstream master `ccf811e1` (hardware profiles), built XLEN=64, default profile `a100_ocl` |
| Vortex toolchain | prebuilt v3.0.2 (`vortex-toolchain-prebuilt` `6cff3efd`, ubuntu/focal, 64-bit parts), checksums in `env/vortex-toolchain-v3.0.2.sha256` |
| GPGPU-Sim | `simulators/gpgpu-sim` submodule, accel-sim `gpgpu-sim_distribution` dev (`91880c53`) + `env/patches/gpgpu-sim/` |
| CUDA | 11.8 subset only (`ptxas`, `nvcc` version check, headers) from `nvidia/cuda:11.8.0-devel-ubuntu22.04` |
| OpenCL → PTX | clang 14 + libclc 14 (Ubuntu 22.04 packages) |

## Fixes built into the image, and why

1. **GPGPU-Sim's OpenCL library did not link.** Since the GPGPU-Sim 4.x refactor, two
   functions it needs exist only in the CUDA runtime library. Patch 0001 defines them for OpenCL.
2. **ptxas was asked for `sm_20`.** CUDA 11.8 cannot target that. The OpenCL path now uses
   the config's `-gpgpu_occupancy_sm_number`. Same patch; the CUDA path is unchanged.
3. **`clRetainDevice`/`clReleaseDevice` were missing.** Added as no-ops. Same patch.
4. **No NVIDIA driver to compile OpenCL.** GPGPU-Sim normally calls NVIDIA's driver through
   `nvopencl_wrapper`. In this image that helper is `ocl2ptx` (clang + libclc). It runs at
   `clBuildProgram` time with the host's build options, so `-D BLOCK_SIZE=…` reaches both simulators.
5. **Image and map functions missing in GPGPU-Sim** (`clCreateImage` and others). `gs-run` links link-only
   stubs (`env/stubs/`). They are used only if a host program references them, and they fail loudly if called.
6. **POCL `.icd` path** is written for the in-image toolchain location.
7. **64 resident work-groups per SM.** Patch 0002 raises GPGPU-Sim's compile-time cap from 32 to 64, so
   `-gpgpu_shader_cta` can match Vortex, which admits one work-group per free warp slot.
8. **SimX at `ccf811e1` does not compile the A100 tensor-core path** without WGMMA (upstream #488). The
   project's profile overlays turn the tensor cores off, since OpenCL does not use them.

The timing model of neither simulator is changed.

## Known limitations

- **`__local` buffers passed as kernel arguments** (`clSetKernelArg(k, i, bytes, NULL)`) crash
  GPGPU-Sim. Even when they don't, the memory is not counted toward occupancy. The workaround is
  fixed-size `__local` arrays inside the kernel (our NW does this), with the same source on both simulators.
- **The NVIDIA-side PTX comes from clang/libclc**, not NVIDIA's OpenCL compiler.
- **Instruction counts are at different levels**: RISC-V instructions on Vortex, PTX
  instructions on GPGPU-Sim. Their ratio is not a machine-instruction efficiency ratio.
- **Experiments 01 to 09 model one core/SM**, and DRAM is not loaded in them. Experiment 10 runs one
  to eight SMs and loads DRAM by removing channels.
- **The kernel set-up patch is a test of a cause, not a fix proposed for upstream.** It makes four
  stores conditional. Running the set-up once per launch instead was not tested.
- **The smoke test uses default configurations**, which are not matched. Its numbers are not a comparison.
