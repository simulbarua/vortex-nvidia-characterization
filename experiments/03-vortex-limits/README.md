# 03 Vortex limits

**What it measures.** Why one Vortex core streams far below GPGPU-Sim in `02-bandwidth`. Two drivers,
Vortex only (plus a GPGPU-Sim reference for the diagnostic kernel), L2-sized arrays:

- `run-limits`: one setting changed per job (virtual memory off, more L1 banks, wider LSU, ...), core
  counters on. Each job runs R = 1 and 4; per launch = (R4 − R1) / 3. Also the diagnostic `triad_n`
  (`bench/ubench/stream-diag`, 16 elements per work-item) so the per-work-group cost does not dominate.
- `run-perf`: Vortex performance counters for copy and triad, one class per job
  (`VORTEX_PROFILING` 1 core, 4 dcache, 5 L2, 7 memory). `perf-table.py` turns them into per-launch
  counts; `trace-profile.py` summarises a SimX trace (used in `06-vortex-knobs`).

**Run.**

```bash
experiments/03-vortex-limits/run-limits [--gpu a100] [name]    # ~30 min
experiments/03-vortex-limits/run-perf   [--gpu a100] [name]    # ~30 min
python3 experiments/03-vortex-limits/perf-table.py results/a100/03-vortex-limits/<name>
```

**Output.** `results/<gpu>/03-vortex-limits/<name>/`: rows with cycles and counters per job.

**Results.** `results/a100/03-vortex-limits/README.md`.
