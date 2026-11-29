# 05 Rodinia

**What it measures.** Four Rodinia 3.1 OpenCL applications (`bench/rodinia`: BFS, NW, Hotspot,
Gaussian) on both simulators at inputs that fit in the L2. Rodinia's own work-group sizes. Per run:
cycles, warp instructions, IPC, loads/stores, cache and memory requests. Vortex runs once per counter
class (`VORTEX_PROFILING` 1, 4, 5, 7), each in its own container (SimX reports one class per run);
GPGPU-Sim runs once per point.

**Why.** The main application comparison: how far apart the two machines are on real kernels, and which
counters explain the gap.

**Run.**

```bash
experiments/05-rodinia/run [--gpu a100] [name]                          # ~1.5 h
python3 experiments/05-rodinia/table.py results/a100/05-rodinia/<name>  # results.csv and a summary
VX_LIB=bench/libs/kernel-riscv64-barrier-opt2.bc SIMS=vortex experiments/05-rodinia/run rodinia-inl
python3 experiments/05-rodinia/compare.py <base>/results.csv <inl>/results.csv inlined   # three-way table
```

Env: `CLASSES` (default `1 4 5 7`), `SIMS`, `POINTS` (lines `app label options`), `PAR` (4),
`VX_LIB` (another POCL kernel library for Vortex; `bench/libs/` has the one with `barrier()` inlined).

**Output.** `results/<gpu>/05-rodinia/<name>/`: rows per run and `results.csv`.

**Results.** `results/a100/05-rodinia/README.md`.
