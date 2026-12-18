# A100 · 10 Parboil stencil, full chip

How to run: `experiments/10-stencil/README.md`.

**Result.** Vortex takes 50-52x GPGPU-Sim's cycles at every size (4, 8 and 50 MB grids), at about 11 GB/s and
11 GFLOP/s against 560-610 GB/s and 530-570 GFLOP/s. Both machines are full (47-64 resident warps per SM);
Vortex runs 2-2.7x the instructions and 3.5-10x the memory operations and waits on 430-630-cycle loads.

| Run | What |
|---|---|
| `stencil-nostore/` | Argument-store fix (patched POCL `kernel_main.c`): 108 cores 259,784 -> 39,734 cycles, gap 42.6x -> 6.5x, all PASSED (`README.md`) |
| `stencil-trace/` | SimX commit trace (8 and 108 cores): the floor is every warp storing the launch arguments to one global address, 28,224 stores serialized (`README.md`) |
| `stencil-diag/`, `stencil-diag2/` | 128x128x16 diagnostics, 30 runs PASSED: not L2 contention; Vortex stops scaling at ~8 cores (1 core 5.3x, 108 cores 42.6x) (`stencil-diag/SUMMARY.md`) |
| `stencil-full/` | 256x256x16 (8 MB, L2) and 256x256x96 (50 MB), 15 runs PASSED: Vortex 52.4x and 52.0x GPGPU-Sim's cycles; neither DRAM-bound (`SUMMARY.md`) |
| `stencil-probe/` | 128x128x32 only, both simulators, 10 runs PASSED: Vortex 50.4x GPGPU-Sim's cycles per launch (`SUMMARY.md`) |

Each run folder: `SUMMARY.md` (write-up), `results.csv` (per-launch metrics, one row per simulator and point),
`checks.txt` (consistency checks), `metrics/<run>.json` (every counter the simulator printed, per run),
`rows/<run>.txt` (status, wall time), `raw/<run>/` (gzipped simulator log and build log; GPGPU-Sim's PTX,
config and counter CSV), `env/` (scripts, profile, config, sources, input checksums and versions as run).
