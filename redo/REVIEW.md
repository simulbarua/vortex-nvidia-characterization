# Methodology review of `main` (13 Dec 2026)

Scope: `README.md`, `results/a100/REPORT.md`, `gpus/a100/`, `env/scripts/`, `experiments/common/`, and the
full-chip attempt on `gemm-trial` (read only, for the 108-SM data points and runtimes).

## What is solid (keep)

1. **Reproducibility.** One pinned Docker image (submodule SHAs, toolchain checksums, CUDA subset), every run
   snapshots its scripts, profile, config and versions in `env/`. Cycle counts were shown host-independent.
2. **Config matching is generated, not hand-edited.** `tools/make-matched-config` derives the GPGPU-Sim
   config from the resolved Vortex profile, and documents what it cannot match.
3. **Latency calibration** with one OpenCL pointer-chase on both sides: L1/L2/DRAM within 3%.
4. **Validation microbenchmarks before real kernels** (latency, bandwidth, occupancy) with stated expectations.
5. **Same OpenCL source on both**, and the three modelling choices (POCL library, VM on/off, MSHR total) were
   run both ways and reported.

## Weak points (fix in the redo)

| # | Issue | Effect | Fix in redo |
|---|---|---|---|
| 1 | **Everything is one SM.** The matched config, the calibration and all of 01-08 are single-core; the 108-SM runs on `gemm-trial` only changed the core count (`sed n_clusters 1 -> 108`). | No L2/NoC/DRAM contention was ever calibrated. On `gemm-trial` the gap moved from 5.3x (1 SM) to 10.4x (108 SMs), so 1-SM conclusions do not carry over. | Full chip (108) is the primary config. Re-validate L2 and DRAM bandwidth under load at 108 cores before any kernel comparison. |
| 2 | **L1 MSHR total not matched** (Vortex 4 banks x 64 = 256, GPGPU-Sim 64). Known since the sweep, never fixed in the config. | Biases every memory-bound point; reported gaps there are lower bounds. | Match totals in the generated config (Vortex 16/bank or GPGPU-Sim 256). |
| 3 | **Vortex VM on by default**, GPGPU-Sim has no translation. | 1.2-6.3x Vortex penalty at DRAM sizes that the other side never pays. | Default to `*_novm` for like-for-like; VM-on as an explicit Vortex-only variant. |
| 4 | **Metric definitions differ.** Vortex `cycles` is the whole device run from the PERF line; GPGPU-Sim `gpu_tot_sim_cycle` sums kernel cycles. Per-launch subtraction (2 launches minus 1) is used in 02-04 but not in Rodinia/GEMM. | Start-up and launch costs are mixed into kernel time unevenly (Gaussian: est. 22-50% launch cost). | Every point measured as N-launch minus 1-launch (or 2 sizes), reported as kernel cycles; record both raw values. |
| 5 | **Borrowed kernels, not designed for the comparison.** Rodinia/Vortex `tests/opencl` code; GEMM used `TILE_SIZE=4` (16-thread work-groups = half a warp, two barriers per 4 MACs). | Results reflect bad kernel shapes and launch geometry more than the machines. Naive GEMM with 256 WGs could not fill 108 SMs. | One kernel written for this study, parameterised by `-D` build options, with launch geometry chosen so work-groups fill 108 SMs in whole waves. |
| 6 | **Different compilers, uncontrolled.** POCL (RISC-V, shipped `barrier()` is `noinline optnone`) vs clang 14 + libclc `-O2` PTX. | 14-50% of Vortex cycles in barrier kernels are a library artefact. | Inlined-barrier library as the default Vortex point (shipped as a variant); dump and archive both binaries (`.dis`, `.ptx`) per run; count instructions statically. |
| 7 | **Weak sanity checks.** Pass = `grep PASSED` anywhere in the log; a Vortex occupancy counter reading 1.1 (overflow) went into a table. | Silent bad data. | Host checks result against a CPU reference with a tolerance; parser rejects rows with impossible counters (occupancy > warps, IPC > issue width x cores, cycles = 0). |
| 8 | **Long, non-resumable runs.** N=1024 full-chip runs (GPGPU-Sim 7-8 h, Vortex 20-24 h) were killed 3 times by container idle shutdown; raw logs live only on the run host. | Lost days of compute; results not auditable. | Size problems so each job is < ~60 min at 108 SMs; runtime controlled by the K (depth) dimension, not N; resumable job list (skip finished rows); copy raw logs to persistent storage as each job ends. |
| 9 | **Instruction counts compared across ISAs** (RISC-V vs PTX), counted at different points. | Easy to over-read. | Report them only alongside an analytic count (FLOPs, bytes) so both are normalised to the algorithm. |
| 10 | **Few points per kernel, one-at-a-time sweeps.** | Trends (wave quantisation, occupancy, arithmetic intensity) not resolved. | Planned sweep grid per axis, with an analytic model (roofline) as the expected curve. |

## Bottom line

The infrastructure (image, pins, generated config, calibration tool, per-run `env/`) is good and is reused.
The measurement layer is what gets redone: full-chip matched config with MSHR and VM fixed, a purpose-written
kernel with controlled launch geometry, per-launch kernel cycles, real result checks, and short resumable jobs.
