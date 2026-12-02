# 09 GEMM

**What it measures.** SGEMM (C = A·B, float, N×N) on both simulators with the matched configuration:
a compute-heavy point that the Rodinia apps (`05-rodinia`) lack. Two kernels from Vortex's
`tests/opencl`, kernel code unchanged (`bench/gemm`):

- `sgemm`: naive, one output element per work-item, no `__local`. Run with 16×16 work-groups
  (`-l 16`, a host option this project added; upstream launches 1×1 work-groups).
- `sgemm2`: tiled, static `__local` tiles and two barriers per tile, upstream `TILE_SIZE=4`
  (4×4 = 16-thread work-groups).

Per run: cycles, warp instructions (RISC-V on Vortex, PTX on GPGPU-Sim), IPC, wall time, result check.
Each run goes through `experiments/common/sweep-one` (Vortex `VORTEX_PROFILING=1`).

**Run.**

```bash
experiments/09-gemm/run [--gpu a100] [name]                          # N=128, 256 + Vortex variants, ~20 min on 4 CPUs
python3 experiments/09-gemm/table.py results/a100/09-gemm/<name>     # results.csv and a markdown table
POINTS="sgemm2 n512 -n 512" VX_POINTS="sgemm2 n512-inl inl - -n 512" experiments/09-gemm/run gemm-n512
```

Env: `SIMS`, `PAR` (4), `TIME_LIMIT` (7200 s per run), `POINTS` (lines `app label options`, every sim),
`VX_POINTS` (lines `app label lib vxcfg options`, Vortex only: `lib` = `inl` for the inlined-barrier
library `bench/libs/kernel-riscv64-barrier-opt2.bc` or `-`; `vxcfg` = `NAME=v,...` or `-`).
Default Vortex variants: inlined barrier at N=128/256, `NUM_ALU_LANES=32,NUM_FPU_LANES=32` and
`NUM_LSU_LANES=32` at N=256 (from `gpus/a100/sweep-knobs.txt`).

**Output.** `results/<gpu>/09-gemm/<name>/`: rows per run, `results.csv`, `env/`.

**Results.** `results/a100/09-gemm/README.md`.
