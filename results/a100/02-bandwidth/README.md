# A100 · 02 Bandwidth (22 Nov 2026)

What and how: `experiments/02-bandwidth/README.md`. Effective bytes per core cycle (algorithm bytes /
cycles one extra launch adds), one core.

**Setup.** One core, BabelStream copy, mul, add and triad (float, work-group 256) with arrays of 1 KiB
(one work-group), 32 KiB (L1), 1 MiB (L2) and 32 MiB (DRAM). Each point runs one and two launches; the
difference is the cost of one launch with the data already placed.

**Expected.** With matched caches and DRAM channels, similar bytes per cycle at each level on both, the
highest from L1/L2 and a drop at DRAM.

| Array size | GPGPU-Sim copy / triad | Vortex copy / triad |
|---|---|---|
| 1 KiB (one work-group: dominated by per-launch work) | 4.03 / 5.41 (~510-570 cycles per launch) | 0.32 / 0.47 (~6,430-6,530 cycles per launch) |
| 32 KiB (L1) | 16.26 / 14.54 | 2.57 / 3.61 |
| 1 MiB (L2) | 18.91 / 16.94 | 3.84 / 5.15 |
| 32 MiB (DRAM) | 14.84 / 10.95 | 3.78 / 4.96 |

**Result.** GPGPU-Sim drops from L2 to DRAM; Vortex does not, and stays 2.2x (triad, DRAM) to 12.6x (copy, one work-group) below. One
Vortex core is limited before its memory system is. Each launch also costs Vortex about 12x more cycles.
Why: `03-vortex-limits`. DRAM follow-up: `07-dram`.

**Runs.**

| Folder | What |
|---|---|
| `bandwidth-20261122/` | the sweep: `SUMMARY.md`, `results.csv` (all four kernels, all sizes), `env/` |
