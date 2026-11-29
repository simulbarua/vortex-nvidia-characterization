# 07 DRAM

**What it measures.** The DRAM side, which the L2-sized steps never reach.

- `run-bw`: DRAM bandwidth of one core with the diagnostic `triad_n` (`bench/ubench/stream-diag`,
  16 elements per work-item, `DRAM_ELEMS` per array from `gpu.env`), per launch = C(R=2) − C(R=1). Also
  Vortex with virtual memory off and with 32 LSU lanes; Vortex L2 counters (class 5).
- `run-rodinia`: one Rodinia input per app larger than the L2 (NW 3,072, Hotspot 2,048, BFS 2M nodes).
  Vortex variants: `-shp` POCL library as shipped, `-inl` inlined barrier, `-novm` virtual memory off.
  BFS has no barriers, so `-shp` only. Gaussian is left out (O(n³) run time).

**Why.** To check whether the DRAM models need calibrating, and how much of Vortex's loss at large sizes
is DRAM versus address translation.

**Run.**

```bash
experiments/07-dram/run-bw      [--gpu a100] [name]    # ~1.5 h
bench/rodinia/bfs/make-graphs                          # once: graph2M.txt (136 MB, not in git)
experiments/07-dram/run-rodinia [--gpu a100] [name]    # ~10 h (GPGPU-Sim BFS 2M alone ~9 h 20 min)
python3 experiments/05-rodinia/table.py results/a100/07-dram/<name>
```

Env: `TIME_LIMIT` (seconds per run, default 108000), `PAR` (4), `DRY=1` (print the docker commands).

**Output.** `results/<gpu>/07-dram/<name>/`: `run-rodinia` writes rows (cycles, DRAM traffic from
Ramulator / GPGPU-Sim stats); `run-bw` writes raw logs only (summarised by hand in the A100 SUMMARY.md).

**Results.** `results/a100/07-dram/README.md`.
