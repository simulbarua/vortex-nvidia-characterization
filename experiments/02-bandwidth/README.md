# 02 Bandwidth

**What it measures.** Streaming bandwidth of one core with the BabelStream kernels (copy, mul, add,
triad; float; work-group 256) on both simulators, in bytes per core cycle. Each point runs once and twice
in the same program (R = 1, 2); per launch = C(R=2) − C(R=1), so start-up cost is removed. Array sizes
come from `STREAM_SIZES` in `gpus/<gpu>/gpu.env`: one work-group, L1-sized, L2-sized and DRAM-sized.

**Why.** It shows whether each memory level delivers similar bandwidth on both simulators, and whether a
core or its memory system is the limit.

**Run.**

```bash
experiments/02-bandwidth/run [--gpu a100] [name]   # 4 containers, ~4 h (the DRAM size is most of it)
```

**Output.** `results/<gpu>/02-bandwidth/<name>/results.csv` (bytes per cycle per kernel and size) and
the per-run rows.

**Results.** `results/a100/02-bandwidth/README.md`. Follow-up on the Vortex limit: `03-vortex-limits`.
