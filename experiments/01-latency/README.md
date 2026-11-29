# 01 Latency

**What it measures.** Load-to-use latency of L1, L2 and DRAM on both simulators. One work-item runs a
pointer chase over device pointers (`bench/ubench/pchase`). Latency = (cycles of 512 loads − cycles of
256 loads) / 256, so launch and setup costs cancel. The chain footprints (`CHASE_L1`, `CHASE_L2`,
`CHASE_DRAM` in `gpus/<gpu>/gpu.env`) put the chain in one level; the L1 and L2 chains get one warm pass.

**Why.** This is the calibration step. Vortex's profile already has the GPU's published latencies;
GPGPU-Sim's latency knobs are set so that it measures the same. Every later comparison assumes it.

**Run.**

```bash
experiments/01-latency/run [--gpu a100] [name]    # 6 containers (2 simulators x 3 levels), ~20 min
tools/calibrate a100 [--apply]                    # runs this, prints (or writes) the matching GPGPU-Sim knobs
```

**Output.** `results/<gpu>/01-latency/<name>/table.md`: latency per level on both simulators, the
profile's reference values, and the GPGPU-Sim knobs (`GS_L1_LATENCY`, `GS_L2_ROP_LATENCY`,
`GS_DRAM_LATENCY`) that would match Vortex. `table.py` rebuilds it from the run's raw summaries (`raw/<sim>/summary*.txt`, not in git).

**Results.** `results/a100/01-latency/README.md`.
