# 10-stencil probe: 128x128x32, full chip (17 Dec 2026)

Parboil stencil, Parboil's small input (128x128x32, 4 MB for both grids, L2-resident), work-groups of 128,
108 Vortex cores (`a100_full_novm`) vs 108 GPGPU-Sim SMs (`gpgpusim-full`). 10 runs, all PASSED, all 5
consistency checks OK (`checks.txt`). Per launch = 2-launch run minus 1-launch run.

| Per launch | Vortex | GPGPU-Sim | VX / GS |
|---|---:|---:|---:|
| Cycles | 509,459 | 10,114 | **50.4x** |
| Warp instructions | 2,817,720 | 1,028,160 | 2.74x |
| IPC per SM (warp instr./cycle) | 0.051 | 0.941 | 0.05x |
| Resident warps per SM | 62.7 (whole run) | 55.9 | |
| Active threads per warp | 31.8 | 31.1 | |
| Thread loads / stores | 13.55M / 4.89M | 3.33M / 0.48M | 4.1x / 10.3x |
| L1 accesses, hit rate | 3.87M, 64% | 0.56M, 36% | |
| L2 accesses, hit rate | 1.57M, 100% | 0.37M, 100% | |
| DRAM traffic | ~0 (L2-resident) | 0 | |
| Average load latency | 427 cycles (whole run) | memory fetch 537 (`averagemflatency`) | |
| Effective bandwidth (algorithm bytes) | 11 GB/s | 558 GB/s (36% of DRAM peak) | |
| GFLOP/s | 10.5 | 531 | |
| Scheduler | scoreboard stalls 64% of issue slots | scoreboard 2.50M, idle 0.17M, stall 0.54M warp-cycles | |

First reading (not yet analysed further):
- Both machines are full (about 56-63 resident warps per SM, 31-32 active threads per warp) and the data is
  in the L2 on both, so the 50x gap is not occupancy or DRAM.
- Vortex runs 2.7x the warp instructions and 4x the loads / 10x the stores of the PTX version: the stencil does
  7 loads and 1 store per point, so most of Vortex's memory operations are not the kernel's (work-group
  set-up and stack traffic, as found for Rodinia in 05). Its warps then wait on loads (64% scoreboard stalls)
  with a 427-cycle average load latency, about twice its one-core L2 hit latency (202), which points at
  contention for the shared L2 across 108 cores (inferred).
- Vortex's scheduler `idle` reads 123%, above 100%: a counter quirk in SimX at this core count; not used.

Wall time on 4 CPUs (4 runs at a time): Vortex 26 min (1 launch) and 44-49 min (2 launches) per run;
GPGPU-Sim 2 and 4 min.
