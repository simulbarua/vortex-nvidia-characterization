# 10-multi-sm: results (A100, 15-16 Dec 2026)

Driver: `experiments/10-multi-sm/run <part>`. All findings, with every table, are in
[`multicore-pilot-20261215/SUMMARY.md`](multicore-pilot-20261215/SUMMARY.md). This page gives the
main numbers and says which run folder holds what.

All runs passed their output checks, except two of the ten `pilot-l2` runs, whose setting
(`DCACHE_WRITEBACK=1`) does not build. One-SM runs give the same cycle counts as the one-SM runs of
`08-sweep`.

## What was found

1. **Both simulators run the same OpenCL programs on 1 to 8 SMs** with no code change.
2. **The A100 model scales 6.8-7.6x on 8 SMs** when the input is large enough to fill them.
3. **Vortex as shipped stops near 2.5x** on triad, BFS and Gaussian. The gap to the A100 model
   grows with the SM count (triad: 4.68x on 1 SM, 13.89x on 8).
4. **Cause: the kernel set-up code.** POCL's Vortex device stores the same 16 bytes to one global
   cache line for every work-item, and the write-through L1 sends every store to one L2 bank
   (found with the debug log, experiment 11). With those stores made conditional
   (`bench/libs/kernel_main.nostore.c`) triad scales 7.25x and its gap stays near 3.7x.
5. **BFS has a second limit: address translation.** Each SM's data TLB has 16 entries, and every
   miss goes to one second-level TLB shared by all SMs. With 256 entries, or with virtual memory
   off, patched BFS scales 7.06x and 7.20x on the large graph (A100 model 7.47x).
6. **Gaussian is limited by a fixed cost per launch** (about 8,000 cycles on Vortex), which does
   not shrink with more SMs.
7. **Under memory load the two simulators agree.** With data larger than the L2, 8 SMs and 1 to 32
   DRAM channels, a warm launch on Vortex takes between 0.80x and 1.07x the cycles of the A100
   model.

Speed-up on 8 SMs over 1 SM (whole run):

| Program | A100 model | Vortex as shipped | Vortex, set-up code patched |
|---|--:|--:|--:|
| Triad 1 MiB, 1 launch | 7.58x | 2.55x | 7.25x |
| BFS 262,144 | 7.47x | 2.38x | 3.83x (7.06x with a 256-entry data TLB) |
| Gaussian 256 | 6.76x | 2.44x | 4.84x |
| Hotspot 256 | 7.23x | 7.60x | 8.01x |
| NW 2,048 | 4.24x | 3.83x | 3.83x |

Loaded memory: one warm launch of Triad-16 over three 32 MiB arrays on 8 SMs (100,663,296 bytes
moved; Vortex patched, virtual memory off, `DCACHE_MSHR_SIZE=16`):

| DRAM channels | A100 model, cycles | Vortex, cycles | Vortex / A100 model |
|--:|--:|--:|--:|
| 32 | 1,366,084 | 1,458,885 | 1.07 |
| 8 | 1,981,465 | 1,717,103 | 0.87 |
| 4 | 2,813,337 | 2,479,930 | 0.88 |
| 2 | 4,641,478 | 4,863,308 | 1.05 |
| 1 | 10,217,900 | 8,187,943 | 0.80 |

## Run folders

Each folder has `rows/` (one line per run: status, wall time, instructions, cycles), `env/` (job
list, scripts, tables, profile and config as run, versions) and `configs/` (the GPGPU-Sim config
of each setting). Raw simulator logs are not in git.

| Folder | Part of the driver | Runs | What |
|---|---|--:|---|
| `multicore-pilot-20261215` | `pilot` | 63 | six programs on 1, 2, 4, 8 SMs, both simulators; **SUMMARY.md** |
| `multicore-pilot-20261215-kfix` | `pilot-patched` | 28 | the same on Vortex with the patched set-up code |
| `multicore-pilot-20261215-l2` | `pilot-l2` | 10 | L2 settings on 8-SM triad (none moves the limit) |
| `multicore-pilot-20261215-ports` | `pilot-ports` | 33 | L2 ports per core (not the cause) |
| `multicore-pilot-20261215-novm` | `pilot-novm` | 9 | virtual memory off, as shipped (not the cause of the first limit) |
| `multicore-pilot-20261215-loaded` | `pilot-loaded` | 8 | loaded memory, 32 and 2 channels, Vortex as shipped |
| `multicore-full-20261215-scaling` | `scaling` | 32 | larger inputs, both simulators, Vortex as shipped |
| `multicore-full-20261215-scaling-kfix` | `scaling-patched` | 16 | larger inputs, Vortex patched |
| `multicore-full-20261215-baropt-kfix` | `barrier-patched` | 8 | Hotspot and NW, patched and barrier inlined |
| `multicore-full-20261215-loaded-kfix` | `loaded-patched` | 24 | loaded-memory curve, 1 to 32 channels |
| `multicore-full-20261215-smoke` | `loaded-smoke` | 6 | check of the channel settings on a small input |
| `multicore-bfsdbg-20261216` | `bfs-small` | 8 | BFS 16,384 and 32,768 (the graph used for the debug log); also holds the BFS debug-log outputs |
| `multicore-bfsdbg-20261216-novm` | `bfs-novm` | 8 | BFS with virtual memory off |
| `multicore-bfsdbg-20261216-novm262k` | `bfs-novm-large` | 2 | the same on 262,144 nodes |
| `multicore-bfsdbg-20261216-tlb` | `bfs-tlb` | 7 | TLB settings on BFS 65,536 |
| `multicore-tlb2-20261216-bfs` | `tlb-bfs-large` | 6 | data TLB size on BFS 262,144 |
| `multicore-tlb2-20261216-gaussian` | `tlb-gaussian` | 6 | data TLB size and virtual memory off on Gaussian 256 |
| `multicore-chk-20261216-triadn` | `triad16` | 12 | Triad-16 on 1 to 8 SMs (per-launch cost) |
| `multicore-chk-20261216-mega` | `megapages` | 6 | heap on 2 MiB pages |
| `multicore-pilot-20261215-dbg` | experiment 11, `triad` | 2 logs | triad debug-log outputs, and the same runs without the debug log |

## Names in these folders

These runs were made before the scripts moved into this repo, so the `env/` copies and the
write-up use the names of the old test folder:

| Old name | Now |
|---|---|
| `ubench/multicore-pilot`, `ubench/multicore-full` | `experiments/10-multi-sm/run <part>` (`multicore-full` ran four parts in a row) |
| `ubench/sweep-job` | `experiments/10-multi-sm/job` |
| `ubench/multicore-tables/` | `experiments/10-multi-sm/tables/` |
| `ubench/vx-debuglog*`, `ubench/dbglog-*.py` | `experiments/11-debug-log/` |
| `vortex-patches/kernel_main.nostore.c`, `kernel_main.orig.c` | `bench/libs/` |
| `diag/kernel-riscv64-barrier-opt2.bc` | `bench/libs/` |
| `/work/rodinia/`, `/work/ubench/` | `/work/bench/rodinia/`, `/work/bench/ubench/` |
| `configs/A100_VX1C` | `gpus/a100/gpgpusim/` |
| `-kfix` in a folder name | Vortex with the patched set-up code |
| `results/<folder>` | `results/a100/10-multi-sm/<folder>` |

The new driver was checked against the old one: for every part, `DRY=1` gives the same job list
and the same GPGPU-Sim configs as the recorded run (`env/jobs.txt`, `configs/`).
