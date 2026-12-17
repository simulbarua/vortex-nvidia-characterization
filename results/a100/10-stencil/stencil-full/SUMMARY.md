# 10-stencil full sweep: 256x256x16 (L2) and 256x256x96 (beyond L2), full chip (17 Dec 2026)

Parboil stencil, work-groups of 128, 108 Vortex cores (`a100_full_novm`) vs 108 GPGPU-Sim SMs (`gpgpusim-full`).
15 runs, all PASSED; all 9 consistency checks OK (`checks.txt`). 128x128x32 is in `../stencil-probe/`.
`m256` is per launch (2 launches - 1); `l256` is its single launch (set-up included, about 2% at s128).

| | s128 (probe) | | m256 | | l256 | |
|---|---:|---:|---:|---:|---:|---:|
| | **Vortex** | **GPGPU-Sim** | **Vortex** | **GPGPU-Sim** | **Vortex** | **GPGPU-Sim** |
| Grid (two grids) | 128x128x32 (4 MB) | | 256x256x16 (8 MB) | | 256x256x96 (50 MB) | |
| Cycles | 509,459 | 10,114 | 946,007 | 18,050 | 6,251,838 | 120,145 |
| **Vortex / GPGPU-Sim cycles** | **50.4x** | | **52.4x** | | **52.0x** | |
| Warp instructions | 2.82M | 1.03M | 4.56M | 1.93M | 25.9M | 13.0M |
| IPC per SM | 0.051 | 0.941 | 0.045 | 0.992 | 0.038 | 1.001 |
| Resident warps per SM | 62.7 | 55.9 | 63.1 | 59.4 | 63.9 | 47.0 |
| L1 hit rate | 64% | 36% | 67% | 36% | 70% | 36% |
| L2 hit rate | 100% | 100% | 100% | 100% | 75% | 84% |
| DRAM traffic / algorithm bytes | 0 | 0 | 0 | 0 | 2.07 (see note) | 0.67 |
| DRAM bandwidth (% of 1,555 GB/s) | 0 | 0 | 0 | 0 | 23 GB/s (1.5%) | 390 GB/s (25%) |
| Effective bandwidth (algorithm bytes) | 11 GB/s | 558 GB/s | 12 GB/s | 610 GB/s | 11 GB/s | 580 GB/s |
| GFLOP/s | 10.5 | 531 | 10.8 | 564 | 10.9 | 569 |
| Thread loads / stores, VX vs GS | 4.1x / 10.3x | | 3.8x / 8.2x | | 3.5x / 6.4x | |
| Average load latency (Vortex) / memory fetch latency (GS) | 427 | 537 | 489 | 601 | 626 | 489 |
| Vortex scoreboard stalls (share of issue slots) | 64% | | 67% | | 71% | |
| Wall time per run (4 CPUs) | 26-49 min | 2-4 min | 47-90 min | 5-9 min | 5.2-5.4 h | 34 min |

**Findings.**
- **The gap is flat at 50-52x** from 4 MB to 50 MB. Neither machine is limited by DRAM at the largest grid:
  GPGPU-Sim uses 25% of DRAM bandwidth, Vortex 1.5%. Vortex's rate (about 11 GB/s, 11 GFLOP/s) does not
  change with the grid size at all, so it is limited inside the cores, not by memory.
- **Vortex runs 2-2.7x the warp instructions and 3.5-4x the loads, 6-10x the stores** of the PTX version
  for the same 7 loads and 1 store per point: work-group set-up and stack traffic (as in 05-rodinia). With 63-64
  resident warps per SM its IPC is 0.04-0.05 per SM against GPGPU-Sim's 0.94-1.00: warps wait on loads
  (64-71% scoreboard stalls) with 430-630-cycle average load latency, 2-3x its one-core L2 hit latency (202),
  which points at contention in the shared L2 / interconnect at 108 cores (inferred; L2 queues not traced).
- **The 50 MB grid is not DRAM-bound on GPGPU-Sim either**: its L2 still hits 84% (only 0.67x the algorithm's
  bytes reach DRAM, writes staying dirty in the L2 at kernel end). A grid several times the L2 would be needed
  to load DRAM, and on Vortex that costs well over 5 h per run.

**Notes.**
- Vortex DRAM bytes assume 64 B per memory request (`VX_MEM_BYTES`); its writes come out at 2x the grid's
  writes, so the write count (not the read count) is likely at a finer or repeated granularity. Not verified.
- Vortex's scheduler `idle` percentage exceeds 100% at 108 cores (SimX counter quirk); not used.
- GPGPU-Sim's L1 hit rate counts 32 B sectors of 128 B lines, Vortex's 64 B lines: not directly comparable.
