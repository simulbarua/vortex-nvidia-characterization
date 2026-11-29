# 04 Resident warps

**What it measures.** How many warps and work-groups each simulator keeps resident on one core/SM, and
what limits it. `bench/ubench/rwarp` is latency-bound: each warp chases its own chain of loads, so total
time steps up each time the launched warps no longer fit at once (one more "wave"). Series:

- A: work-group 256 (8 warps), 1 to 24 work-groups (8 to 192 warps).
- B: work-group 32 to 1,024 with 192 warps launched, without and with a barrier.
- C: work-group 256, 24 work-groups, 16 to 48 KB of `__local` memory per work-group.

`run-wgcost` (`bench/ubench/wgcost`) measures what one work-group start and one barrier cost.

**Why.** Occupancy has to match before throughput can be compared: the matched config sets GPGPU-Sim's
work-group limit and shared memory to Vortex's values, and this checks they behave the same.

**Run.**

```bash
experiments/04-resident-warps/run        [--gpu a100] [name]   # ~15 min. Env: SIMS, PER_WARP (odd), PAR
experiments/04-resident-warps/run-wgcost [--gpu a100] [name]   # ~10 min. VX_LIB= for another POCL library
```

**Output.** `results/<gpu>/04-resident-warps/<name>/`: `results.csv` and rows (cycles per series point).

**Results.** `results/a100/04-resident-warps/README.md`. (The A100 work-group cost run was made as part
of the Rodinia follow-up, so it is in `results/a100/06-vortex-knobs/`.)
