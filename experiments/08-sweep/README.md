# 08 Sensitivity sweep

**What it measures.** How each machine responds to one hardware setting at a time, starting from the
matched configuration. Settings are in `gpus/<gpu>/sweep-knobs.txt`: those both simulators have (L1/L2/DRAM
latency, L1/L2 size, L1/L2 MSHRs, warps, DRAM channels), Vortex-only ones (LSU/SFU/ALU lanes, L1 banks,
issue width, ...) and GPGPU-Sim-only ones. Points: NW 512 and 1,024, Hotspot 256, BFS 65,536, Gaussian 64,
triad 1 MiB (one and two launches), and for DRAM-side settings `triad_n` at 32 MiB (Vortex VM off).
Latency settings are also checked with the pointer chase.

**Why.** If both simulators respond the same way to a setting, the comparison is robust to it; where they
differ, the response shows what limits each machine. It is also the basis for the hardware suggestions.

**Run.**

```bash
experiments/08-sweep/run [--gpu a100] [name]       # ~6 h on 8 CPUs (421 runs for the A100)
python3 experiments/08-sweep/table.py   results/a100/08-sweep/<name>              # results.csv, tables.md
python3 experiments/08-sweep/compare.py results/a100/08-sweep/<A> results/a100/08-sweep/<B>
```

Env: `FILTER=<regex>` (only matching job lines), `DRY=1` (write `jobs.txt` and configs only),
`VX_LIB=<file>`, `PAR` (8), `TIME_LIMIT` (21600 s). A rerun with the same name skips jobs whose row says
PASSED, and refuses to start if the image, `gpus/<gpu>/` files or `VX_LIB` changed (`env/FINGERPRINT`;
not checked for `DRY=1`, so give a dry run its own name). `job` runs
one line of `jobs.txt`.

**Output.** `results/<gpu>/08-sweep/<name>/`: rows, `configs/` (one GPGPU-Sim config per setting),
`results.csv`, `tables.md` (each point's cycles relative to its base run).

**Results.** `results/a100/08-sweep/README.md`.
