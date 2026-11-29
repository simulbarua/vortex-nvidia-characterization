# Sensitivity sweep: one setting at a time, Vortex vs GPGPU-Sim (26 Nov 2026)

## What was run
Start point is the matched configuration: Vortex SimX with profile `a100_ocl` (1 core), GPGPU-Sim with
`configs/A100_VX1C`, image `vnc-env:profile-test-cta64`. Each setting changes one thing from that start
point and reruns every point on both simulators where both have the setting, or on one simulator where
only it has the setting. The barrier library is the shipped one (the inlined-barrier rerun is
`results/rodinia-baropt-20261125`).

Points (all L2-resident unless noted):

| Point | Program, input |
|---|---|
| nw-n512, nw-n1024 | Rodinia NW, `-n 512/1024 -p 10` |
| hotspot-r256 | Rodinia Hotspot, 256 x 256, 4 iterations |
| bfs-g65536 | Rodinia BFS, 65,536 nodes |
| gaussian-s64 | Rodinia Gaussian, 64 x 64 |
| triad-1m | BabelStream triad, 1 MiB per array, cycles per launch = C(2 launches) - C(1 launch) |
| triadn-32m | DRAM-sized: diagnostic triad_n, 32 MiB per array, 16 elements per work-item, per launch as above. Only for DRAM-side settings. Vortex runs it with virtual memory off (`a100_ocl_novm`), the like-for-like setting from the DRAM step |

Latency settings are also checked with the pointer chase (`ubench/pchase`, L1 / L2 / DRAM).

Settings (Vortex `-DVX_CFG_` overrides / GPGPU-Sim config edits):

| Setting | Vortex | GPGPU-Sim |
|---|---|---|
| l1lat-m5 / l1lat-p16 | DCACHE_LATENCY 6->1 / L1_LINK_LATENCY 0->8 (each way) | gpgpu_l1_latency 29->24 / 45 |
| l2lat-m100 / l2lat-p100 | L2_LINK_LATENCY 61->11 / 111 (each way) | gpgpu_l2_rop_latency 166->66 / 266 |
| dramlat-p45 / dramlat-p90 | PLATFORM_MEMORY_LATENCY 11->56 / 101 | dram_latency 36->81 / 126 |
| l1-96k / l1-384k | DCACHE_SIZE 192K->96K / 384K (ways 6->3 / 12) | dl1 ways 6->3 / 12 (+ unified_l1d_size 384) |
| l2-10m / l2-4m | L2_SIZE 40M->10M / 4M (ways 20->5 / 2) | dl2 ways 20->5 / 2 |
| l1mshr16 / l1mshr128 | DCACHE_MSHR_SIZE 64->16 / 128 (per bank, 4 banks) | dl1 MSHR 64->16 / 128 |
| l2mshr8 / l2mshr128 | L2_MSHR_SIZE 32->8 / 128 | dl2 MSHR 32->8 / 128 |
| warps16 / warps32 | NUM_WARPS 64->16 / 32 | shader_core_pipeline 2048->512 / 1024 threads |
| ch16 / ch8 | PLATFORM_MEMORY_NUM_BANKS 32->16 / 8 | n_mem 32->16 / 8, dl2 sets x2 / x4 (same L2 size) |
| Vortex only | LSU lanes 16, 32 (base 8); ALU+FPU lanes 8, 32 (base 16); SFU blocks 4 (base 1); issue width 2, 8 (base 4); L1 banks 8, 16 (base 4); local-memory banks 32; DTLB 64 entries; L2 TLB 2,048; L1 TLB MSHR 16; VM off | |
| GPGPU-Sim only | | registers per SM x2 (131,072) |

421 runs, all passed (`rows/`, `results.csv`, `tables.md`).

## Latency settings do what they say (pointer chase, cycles)

| Setting | Vortex L1 / L2 / DRAM | GPGPU-Sim L1 / L2 / DRAM |
|---|---|---|
| base | 32.5 / 191.4 / 291.3 | 33.0 / 202.5 / 291.2 |
| l1lat-m5 | 28.1 / 186.4 / 286.4 | 28.0 / 197.5 / 286.3 |
| l1lat-p16 | 48.0 / 207.4 / 307.3 | 49.0 / 218.5 / 307.3 |
| l2lat-m100 | 32.5 / 98.5 / 191.4 | 33.0 / 105.7 / 191.4 |
| l2lat-p100 | 32.5 / 284.4 / 391.3 | 33.0 / 299.4 / 391.3 |
| dramlat-p45 | 32.5 / 191.4 / 336.4 | 33.0 / 202.5 / 336.3 |
| dramlat-p90 | 32.5 / 191.4 / 381.3 | 33.0 / 202.5 / 381.3 |

Each change moves the same level by the same amount on both simulators (L1 and DRAM to the cycle,
L2 within 4 cycles). These chase runs skip the warm pass, so the base L2 reads lower than the
21 Nov calibration (202.3 / 208.0).

## Results (cycles relative to the same simulator's base, Vortex / GPGPU-Sim)

| Setting | NW 512 | NW 1024 | Hotspot 256 | BFS 65536 | Gaussian 64 | triad 1 MiB | triad_n 32 MiB |
|---|---|---|---|---|---|---|---|
| l1lat-m5 | 0.97 / 1.00 | 0.97 / 0.98 | 0.94 / 1.02 | 1.00 / 0.99 | 0.99 / 1.00 | 1.00 / 1.00 | |
| l1lat-p16 | 1.04 / 1.01 | 1.07 / 1.00 | 1.08 / 0.97 | 0.98 / 1.04 | 0.99 / 1.01 | 0.97 / 1.01 | |
| l2lat-m100 | 0.77 / 0.79 | 0.76 / 0.78 | 0.77 / 0.97 | 0.99 / 0.74 | 0.85 / 0.93 | 1.00 / 0.59 | |
| l2lat-p100 | 1.19 / 1.21 | 1.22 / 1.23 | 1.32 / 0.98 | 1.01 / 1.41 | 1.18 / 1.10 | 1.01 / 1.53 | |
| dramlat-p45 | 1.00 / 1.00 | 1.00 / 1.00 | 1.02 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.07 / 1.17 |
| dramlat-p90 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.15 / 1.34 |
| l1-96k | 1.04 / 1.35 | 1.02 / 1.34 | 1.22 / 1.00 | 1.01 / 1.43 | 1.00 / 1.00 | 1.01 / 1.00 | |
| l1-384k | 0.98 / 0.87 | 0.95 / 0.85 | 0.76 / 1.00 | 1.00 / 0.84 | 1.00 / 1.00 | 1.00 / 1.00 | |
| l2-10m | 1.00 / 1.00 | 1.01 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | |
| l2-4m | 1.02 / 1.00 | 1.11 / 1.16 | 1.04 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | |
| l1mshr16 | 1.02 / 1.22 | 1.03 / 1.22 | 0.98 / 1.15 | 1.04 / 2.90 | 1.14 / 1.37 | 1.03 / 3.84 | 2.98 / 3.92 |
| l1mshr128 | 0.99 / 0.98 | 1.00 / 1.00 | 0.99 / 0.98 | 1.00 / 0.84 | 0.99 / 0.99 | 1.00 / 0.67 | 0.93 / 0.53 |
| l2mshr8 | 1.00 / 1.00 | 1.00 / 1.00 | 1.01 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 |
| l2mshr128 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 |
| warps16 | 1.03 / 1.10 | 1.03 / 1.02 | 0.78 / 1.64 | 1.29 / 2.44 | 1.12 / 1.36 | 1.02 / 2.17 | |
| warps32 | 1.00 / 1.00 | 0.98 / 0.99 | 0.75 / 1.05 | 1.02 / 1.37 | 0.96 / 0.99 | 1.00 / 1.11 | |
| ch16 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 0.99 / 1.04 |
| ch8 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 1.00 / 1.00 | 0.99 / 1.12 |

Vortex-only settings (Vortex cycles relative to base):

| Setting | NW 512 | NW 1024 | Hotspot 256 | BFS 65536 | Gaussian 64 | triad 1 MiB |
|---|---|---|---|---|---|---|
| LSU 16 lanes | 1.00 | 1.03 | 0.90 | 0.91 | 0.96 | 0.90 |
| LSU 32 lanes | 0.97 | 0.97 | 0.76 | 0.64 | 0.85 | 0.47 |
| ALU+FPU 8 lanes | 1.02 | 1.01 | 1.02 | 1.02 | 1.04 | 1.00 |
| ALU+FPU 32 lanes | 0.98 | 0.99 | 1.02 | 0.99 | 0.96 | 1.00 |
| SFU 4 blocks | 0.93 | 0.83 | 0.85 | 1.00 | 1.00 | 1.00 |
| issue width 2 | 1.12 | 1.11 | 1.10 | 1.36 | 1.33 | 1.35 |
| issue width 8 | 0.96 | 1.00 | 0.99 | 0.88 | 0.90 | 0.91 |
| L1 banks 8 | 1.02 | 0.99 | 0.94 | 0.86 | 0.93 | 0.83 |
| L1 banks 16 | 1.00 | 1.01 | 1.24 | 0.84 | 0.93 | 1.00 |
| local-memory banks 32 | 0.95 | 0.96 | 1.00 | 1.00 | 1.00 | 1.00 |
| DTLB 64 | 0.99 | 1.01 | 0.98 | 0.94 | 1.00 | 1.00 |
| L2 TLB 2,048 | 1.00 | 0.98 | 1.00 | 1.00 | 1.00 | 1.00 |
| L1 TLB MSHR 16 | 1.00 | 1.01 | 1.00 | 0.97 | 1.00 | 1.00 |
| VM off | 0.92 | 0.89 | 0.97 | 0.93 | 0.98 | 0.99 |

GPGPU-Sim-only: registers x2 changes only NW 1,024 (0.97; NW is the app that hits the register limit).

Base cycles (reproduce the baseline and DRAM runs exactly):

| Point | Vortex | GPGPU-Sim | Vortex / GPGPU-Sim |
|---|---:|---:|---:|
| NW 512 | 3,956,348 | 1,355,580 | 2.92 |
| NW 1024 | 15,320,919 | 5,017,218 | 3.05 |
| Hotspot 256 | 5,475,917 | 594,577 | 9.21 |
| BFS 65536 | 4,344,830 | 1,672,126 | 2.60 |
| Gaussian 64 | 1,625,966 | 228,349 | 7.12 |
| triad 1 MiB, per launch | 610,611 | 185,701 | 3.29 |
| triad_n 32 MiB, per launch (Vortex VM off) | 3,719,896 | 8,436,406 | 0.44 |

## Findings
1. **Where the two agree.** L2 latency is the shared knob with the biggest effect on NW: ±100 cycles
   gives about ±20% on both simulators. Shrinking L2 to 4 MB slows NW 1024 on both (1.11 / 1.16).
   L2 MSHRs, L2 above 10 MB, DRAM latency and DRAM channels do nothing at the L2-sized points on either
   simulator, as expected.
2. **GPGPU-Sim is latency- and MSHR-bound; Vortex mostly is not.** On BFS and triad, GPGPU-Sim moves
   1.4-1.5x with L2 latency +100, 2.9-3.8x with 16 L1 MSHRs, and 2.2-2.4x with 16 warps. Vortex moves
   by 4% or less with the first two and with 16 warps only BFS slows (1.29; triad 1.02). Instead,
   Vortex BFS and triad follow LSU width (32 lanes: 0.64 and 0.47),
   issue width and L1 banks. This fits the 22 Nov finding that Vortex's streaming is limited by its
   8-lane LSU and POCL kernel overhead, not by memory.
3. **The L1 MSHR counts are not matched.** SimX allocates `DCACHE_MSHR_SIZE` per L1 bank, so the profile
   gives Vortex 64 x 4 banks = 256 outstanding misses against GPGPU-Sim's 64 per L1. At the DRAM point
   this decides the result. With 16 per bank (64 total, the same as GPGPU-Sim) Vortex streams 9.08
   B/cycle against GPGPU-Sim's 11.93. With the profile's 256, Vortex gets 27.06. Giving GPGPU-Sim 128
   L1 MSHRs nearly doubles its rate (22.6 B/cycle). So most of Vortex's VM-off DRAM advantage
   (0.44x cycles) comes from 4x the L1 MSHRs. Matching them (Vortex 16 per bank, or GPGPU-Sim 256) is a
   calibration choice for the team. At the L2-sized Rodinia points Vortex with 16 per bank changes by
   14% or less.
4. **DRAM-side settings matter only at the DRAM point.** There, GPGPU-Sim responds to DRAM latency (1.17 /
   1.34 for +45 / +90) and channel count (8 channels: 1.12) more than Vortex does (1.07 / 1.15; 0.99).
   This is consistent with GPGPU-Sim having fewer misses in flight (finding 3).
5. **Hotspot behaves differently on the two.** GPGPU-Sim Hotspot ignores L1 size and L2 latency. Vortex
   Hotspot slows with a smaller L1 (1.22) and higher L2 latency (1.32), speeds up with a larger L1
   (0.76), and is *faster* with fewer warps (32: 0.75, 16: 0.78). Likely cause (inferred, not measured
   here): the per-warp stack traffic found in the follow-up (`barrier()` spills) thrashes the L1, and fewer
   warps or a larger L1 relieve it. Rerunning these settings with the inlined barrier library would
   test this. 16 L1 banks also slow Vortex Hotspot (1.24); the cause is not known.
6. **L1 capacity matters to GPGPU-Sim NW and BFS, not to Vortex.** At 96 KB, GPGPU-Sim slows 1.34-1.43x and
   Vortex by 4% or less. GPGPU-Sim's L1 uses 128 B sectored lines and Vortex's uses 64 B lines, so the
   same capacity does not hold the same data.
7. **Vortex-only settings.** LSU lanes have the largest effect, then issue width (2: 1.10-1.36x slower;
   8: up to 12% faster), L1 banks (8: 7-17% faster on BFS, Gaussian and triad) and SFU blocks (4: NW and
   Hotspot 7-17% faster: CSR reads, split/join and barriers go to the SFU). ALU/FPU lanes and the TLB
   sizes change cycles by 6% or less. VM off helps NW by 8-11% and BFS by 7% at these sizes.
8. **L1 latency** moves cycles by 8% or less on both simulators.

## Fixes made during the run
- GPGPU-Sim asserted (`gpu-cache.h:935`, `m_unified_cache_size % original_size == 0`) for the 384 KB L1
  until `gpgpu_unified_l1d_size 384` was added to that setting.
- SimX would not build issue width 2 ("FETCH_WIDTH must be a power of two that divides ISSUE_WIDTH")
  until `FETCH_WIDTH=2` was added.
- The DRAM point first ran with one launch only. stream-diag runs an init kernel first, so that count
  is not the triad cost. 18 two-launch runs were added and the table uses the difference.

## Run time
Mac, Colima + Rosetta (linux/amd64), 8 CPUs / 12 GB, 8 runs at a time. 07:49-13:35 UTC on 26 Nov
(5 h 46 min, about 39 run-hours). Median run 4.8 min on Vortex (it rebuilds SimX for each setting) and
1.9 min on GPGPU-Sim. The longest run was GPGPU-Sim triad_n with 16 L1 MSHRs and two launches
(92 min).

## Files
- `SUMMARY.md` (this file), `tables.md` (all tables, generated), `results.csv` (every setting x
  simulator x point: cycles, ratio, status).
- `rows/<id>.txt`: one line per run (status, wall time, instructions, cycles; chase rows give L1/L2/DRAM).
- `raw/<id>/`: `sim.log`, `time.log` and `configs.txt` per run. In the copy here only `sim.log` and
  `time.log` are kept, in `raw-logs-sweep-20261126.tar.gz`.
- `configs/<setting>/gpgpusim.config`: the GPGPU-Sim config each setting used.
- `env/`: scripts as run (`sensitivity-sweep`, `sweep-job`, `sweep-one`, `sweep-chase`), `jobs.txt`,
  Vortex profiles, base GPGPU-Sim config, `VERSIONS`, `SOURCE-COMMITS`.
- Rebuild the tables with `python3 ubench/sweep-table.py results/sweep-20261126`. Rerun failed or new
  runs with `ubench/sensitivity-sweep` (runs whose row already says PASSED are skipped).
