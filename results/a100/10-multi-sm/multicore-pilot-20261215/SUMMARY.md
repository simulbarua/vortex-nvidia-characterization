# Multi-core pilot (15 Dec 2026)

> Written while the runs were made, before the scripts moved into this repo. Paths such as
> `ubench/multicore-pilot`, `ubench/multicore-tables/`, `vortex-patches/` and `results/<folder>`
> are the old test folder's; `../README.md` gives the name each has now. "Core" and "SM" mean
> the same thing here, and "kfix" is the patched set-up code.

Question: can both simulators run the same OpenCL programs on more than one SM, so that we can run
core-scaling and loaded-memory experiments?

Answer: yes. Both run on 1, 2, 4 and 8 SMs, all 63 runs passed, and the one-SM runs match the
26 Nov base runs to the cycle. GPGPU-Sim scales as expected. Vortex as shipped stops scaling on
memory-heavy programs at about 2.5 SMs' worth of work. The cause is found (see "Cause of the
ceiling"): POCL's kernel set-up code stores the same 16 bytes to one global line for every
work-item, and the write-through L1 sends every store to one L2 bank. With that code patched,
triad scales 7.25x on 8 cores (was 2.55x). With data larger than the L2 and DRAM cut to 2
channels, both simulators are limited by DRAM and agree within 5% (see "Loaded memory").

The full-size runs of 16 Dec (80 runs, all passed) are in "Long runs (16 Dec 2026)": the
loaded-memory curve at 1 to 32 channels (agreement within 20%), scaling on larger BFS, Gaussian
and NW inputs, and the barrier fix together with the patch.

Result folders (all under `results/`): `multicore-pilot-20261215` (main, 63 runs),
`-novm` (9), `-l2` (8 passed, 2 do not build), `-perf` (counter runs), `-loaded` (8), `-ports` (33),
`-dbg` (SimX debug logs), `-kfix` (28, Vortex with the patched set-up code).

## Setup

- Matched A100 config as before. Vortex: profile `a100_ocl` with `-DVX_CFG_NUM_CORES=N`.
  GPGPU-Sim: `A100_VX1C` with `-gpgpu_n_clusters N`.
- The L2 (40 MB) and DRAM (32 channels) stay at the full-chip values and are shared by all SMs.
- Vortex has virtual memory on and POCL's library as shipped, as in the baseline.
- Driver `ubench/multicore-pilot` (uses `sweep-job` and `sweep-one`). Run on the Mac, 8 jobs at a time.
- Rows in `rows/`, raw logs in `raw/`, job list and versions in `env/`.

## Cycles and speed-up over one SM

| Program | Simulator | 1 SM | 2 SMs | 4 SMs | 8 SMs |
| --- | --- | --: | --: | --: | --: |
| Triad 1 MiB, 1 launch | GPGPU-Sim | 302,717 | 153,311 (1.97x) | 77,859 (3.89x) | 39,926 (7.58x) |
| Triad 1 MiB, 1 launch | Vortex | 1,416,328 | 718,542 (1.97x) | 557,184 (2.54x) | 554,475 (2.55x) |
| BFS 65,536 | GPGPU-Sim | 1,672,126 | 872,600 (1.92x) | 468,102 (3.57x) | 270,419 (6.18x) |
| BFS 65,536 | Vortex | 4,344,830 | 2,324,827 (1.87x) | 1,851,633 (2.35x) | 1,831,409 (2.37x) |
| Hotspot 256 | GPGPU-Sim | 594,577 | 310,427 (1.92x) | 157,438 (3.78x) | 82,198 (7.23x) |
| Hotspot 256 | Vortex | 5,475,917 | 2,784,405 (1.97x) | 1,362,420 (4.02x) | 720,576 (7.60x) |
| NW 1,024 | GPGPU-Sim | 5,017,218 | 2,802,407 (1.79x) | 1,913,232 (2.62x) | 1,715,260 (2.93x) |
| NW 1,024 | Vortex | 15,320,919 | 9,012,349 (1.70x) | 6,872,512 (2.23x) | 6,112,730 (2.51x) |
| NW 512 | GPGPU-Sim | 1,355,580 | 927,948 (1.46x) | 833,852 (1.63x) | 819,079 (1.66x) |
| NW 512 | Vortex | 3,956,348 | 2,852,358 (1.39x) | 2,553,452 (1.55x) | 2,426,468 (1.63x) |
| Gaussian 64 | GPGPU-Sim | 228,349 | 165,448 (1.38x) | 134,159 (1.70x) | 109,420 (2.09x) |
| Gaussian 64 | Vortex | 1,625,966 | 1,272,142 (1.28x) | 1,209,417 (1.34x) | 1,093,725 (1.49x) |

Cycle ratio, Vortex / GPGPU-Sim:

| Program | 1 SM | 2 SMs | 4 SMs | 8 SMs |
| --- | --: | --: | --: | --: |
| Triad 1 MiB, 1 launch | 4.68 | 4.69 | 7.16 | 13.89 |
| BFS 65,536 | 2.60 | 2.66 | 3.96 | 6.77 |
| Hotspot 256 | 9.21 | 8.97 | 8.65 | 8.77 |
| NW 1,024 | 3.05 | 3.22 | 3.59 | 3.56 |
| NW 512 | 2.92 | 3.07 | 3.06 | 2.96 |
| Gaussian 64 | 7.12 | 7.69 | 9.01 | 10.00 |

Triad bandwidth per launch (two launches minus one), bytes per cycle:

| Simulator | 1 SM | 2 SMs | 4 SMs | 8 SMs |
| --- | --: | --: | --: | --: |
| GPGPU-Sim | 16.94 | 33.5 | 66.0 | 130.6 |
| Vortex | 5.15 | 10.09 | 11.46 | 11.50 |

## Findings

1. **Both simulators run multi-SM OpenCL.** No code changes were needed. Work spreads evenly: on
   Vortex each of 8 cores did 12.4-12.6% of triad's loads, and GPGPU-Sim bound all 8 SMs.
2. **GPGPU-Sim scales as expected.** Triad and Hotspot reach 7.2-7.6x on 8 SMs. NW and Gaussian
   flatten on both simulators because these inputs have too few blocks to fill 8 SMs.
3. **Vortex stops scaling on triad and BFS.** Four and eight cores take the same time, so the gap
   to GPGPU-Sim grows from 4.7x to 13.9x on triad and from 2.6x to 6.8x on BFS. Hotspot is not
   affected (7.6x on 8 cores).
4. **Vortex's launch cost is paid on every core.** Vortex's instruction count grows with the core
   count (Gaussian 1.86M to 3.40M, BFS 4.10M to 5.24M), while GPGPU-Sim's stays the same.
5. **Matched L1 miss slots change little at these sizes.** `DCACHE_MSHR_SIZE=16` (64 in total) on
   4 cores: BFS 5% slower, triad 1.5% slower, NW 1% faster. The inputs fit in the L2.

## The Vortex ceiling

Checked on triad 1 MiB with 8 cores (`../multicore-pilot-20261215-novm`, `-l2`, `-perf`):

| Change | Cycles, 2 launches | Effect |
| --- | --: | --- |
| Base, 8 cores | 828,056 | - |
| Virtual memory off | 827,312 | none |
| L2 response queue 4 to 32 | 828,056 | none |
| L2 miss slots 32 to 128 per bank | 827,147 | none |
| L2 link latency 61 to 11 | 822,754 | none |
| L2 banks 64 to 128 | 818,223 | 1% |
| L1 write-back | does not build | SimX requires a write-through L1 when the L2 is the last cache |

- The cores are full (63.5 of 64 warps resident) and average load latency rises from 48 to 102 cycles.
- Vortex sends about 5.6x as many requests to the L2 as GPGPU-Sim for the same triad run (1.10M
  against 197K, 8 SMs). About 90% are writes: the L1 is write-through on both, and Vortex's stack stores
  go through it.
- The ceiling is not a fixed L2 request rate: triad holds at about 2.0 L2 requests per cycle on 4
  and 8 cores, but the 16-elements-per-thread triad reaches 3.8 on 8 cores and still scales only 2.95x.
### Port test: the L2 port arbiter is not the cause

Guess: the L2's port arbiter becomes a buffered tree above 12 ports (`kMaxFanout = 8` in
`sim/simx/mem/cache.cpp`; the RTL has the same split in `hw/rtl/libs/VX_stream_arb.sv` and
`hw/rtl/cache/VX_cache.sv`). With 4 ports per core, 2 cores have 10 ports and 4 cores have 18,
which is where scaling stops.

Test: change the ports per core (`L1_MEM_PORTS` = 4, 2, 1) so the tree starts at a different
core count. Ports at the L2 = cores x ports per core + 2 (page-table walker and command
processor). Folder `../multicore-pilot-20261215-ports`, 33 of 33 runs passed. Tables:
`ubench/multicore-tables/ports-knobs.txt`, `ports-points.txt`.

Triad 1 MiB, cycles for one warm launch (two launches minus one). "T" marks a setting with the
arbiter tree:

| Ports per core | 1 core | 2 cores | 3 cores | 4 cores | 6 cores | 8 cores |
| --- | --: | --: | --: | --: | --: | --: |
| 4 (base) | 610,611 | 311,742 | 275,100 T | 274,501 T | - | 273,581 T |
| 2 | 546,821 | 296,406 | 275,668 | 274,989 | 274,154 T | 274,640 T |
| 1 | 585,635 | 316,221 | - | 275,262 | - | 274,779 |

Triad 1 MiB, whole run with one launch:

| Ports per core | 1 core | 2 cores | 3 cores | 4 cores | 6 cores | 8 cores |
| --- | --: | --: | --: | --: | --: | --: |
| 4 (base) | 1,416,328 | 718,542 | 566,233 T | 557,184 T | - | 554,475 T |
| 2 | 1,311,654 | 687,242 | 568,748 | 557,224 | 557,134 T | 554,856 T |
| 1 | 1,412,138 | 741,256 | - | 564,842 | - | 557,316 |

BFS 65,536, whole run:

| Ports per core | 1 core | 2 cores | 3 cores | 4 cores | 6 cores | 8 cores |
| --- | --: | --: | --: | --: | --: | --: |
| 4 (base) | 4,344,830 | 2,324,827 | 1,898,474 T | 1,851,633 T | - | 1,831,409 T |
| 2 | 4,078,160 | 2,261,002 | 1,907,205 | 1,845,719 | 1,814,977 T | 1,838,416 T |
| 1 | 4,199,354 | 2,323,226 | - | 1,869,756 | - | 1,853,656 |

- **The guess is wrong.** Four cores with 2 ports each (10 ports, no tree) take the same time as
  four cores with 4 ports each (18 ports, tree): 274,989 against 274,501 cycles per launch. Eight
  cores with one port each (10 ports, no tree) take 274,779.
- **The floor is the same in every setting.** A warm triad launch never drops below about 274,000
  cycles (11.5 bytes per cycle), and BFS never below about 1.81M, whatever the port count.
- **Three cores are already at the floor.** Two cores scale 1.96x; the third adds 13%.
- Side result: on one core, 2 ports per core is 6-10% faster than 4 (triad 1,311,654 against
  1,416,328 cycles, BFS 4,078,160 against 4,344,830). Not explained.

### What the counters show at the ceiling

Triad 1 MiB, one launch, per-core figures from the main pilot's logs:

| Cores | Instructions per cycle, per core | Scheduler idle | Load latency (cycles) |
| --- | --: | --: | --: |
| 1 | 0.636 | 65% | 47.7 |
| 2 | 0.637 | 79% | 48.4 |
| 4 | 0.427 | 102% | 63.0 |
| 8 | 0.230 | 118% | 102.4 |

- **The cores are starved, not busy.** Each core keeps about 63.5 of 64 warps resident, but the
  instructions it runs per cycle fall from 0.64 to 0.23 and its scheduler is idle more often.
- **Load waits do not explain it.** At 8 cores a warp spends about 44,000 of 554,000 cycles
  waiting on loads (434 loads x 102 cycles), 8% of its time. At one core it is 11%. The time
  a warp waits on stores is not reported by any counter.
- **It is not a general L2 limit.** Hotspot on 8 cores moves more than triad does at its ceiling
  (22.8 against 12.8 thread-loads per cycle, 11.5 against 7.2 thread-stores per cycle) and still
  scales 7.6x, with load latency 45 cycles and 0.57-0.64 instructions per cycle per core.
- **DRAM is not involved.** The whole 8-core run sends 30 requests to DRAM.

Ruled out by reading the code, not by a run:

- The work is split between cores up front (`sw/kernel/src/vx_spawn.c`). There is no shared
  counter the cores take turns on.
- Thread stacks do not pile into one cache bank: bank hashing is on for the L1 and the L2
  (`DCACHE_BANK_HASH`, `L2_BANK_HASH`) and so is stack interleaving (`LSU_STACK_INTERLEAVE`).

These tests did not find the cause. The debug log below did.

## Cause of the ceiling (SimX debug log)

Method: build SimX with its debug log on (`DEBUG=3`: every schedule, issue, commit and cache
request is printed with its cycle) and run a small triad (`-n 32768 -l 256 -r 2`) on 1 and 8 cores.
Runner `ubench/vx-debuglog`; analysis scripts `ubench/dbglog-gaps.py` (time a warp stays away
after fetching each instruction), `dbglog-l2lines.py` (L2 requests per cache line),
`dbglog-commits.py`, `dbglog-stages.py`. Folder `../multicore-pilot-20261215-dbg`: the two logs
(`sim.log.gz`, 6.3M and 11.0M lines) and the script outputs (`gaps-*.txt`, `l2lines-*.txt`, ...).

Checks first:

- The debug build gives the same cycle counts as the normal build (1 core 277,587; 8 cores 125,122).
- The small input shows the same ceiling: 277,587 / 154,034 / 127,480 / 125,122 cycles on 1 / 2 / 4 / 8 cores.

What the log shows:

| | 1 core | 8 cores |
| --- | --: | --: |
| L2 requests in the run | 199,520 | 323,089 |
| Store requests to the line at `0x80001000` | 98,278 (49.3%) | 98,283 (30.4%) |
| Rate of those while the kernels run (requests per cycle) | 0.35 | 0.77 |
| Cycles a warp waits at the return after those stores | 887 | 5,032 |
| Share of all warp time spent at that return | 15.4% | 24.2% |

- **One cache line gets half of the L2's requests.** They are all stores to the same 16 bytes at
  `0x80001000`, and they all go to one L2 bank (bank 32), which takes one request per cycle.
- **There is one such request per work-item.** 98,283 requests for 3 launches of 32,768
  work-items. So Vortex as shipped cannot finish more than about one work-item per cycle,
  whatever the core count.
- **The arithmetic matches the floor.** Triad 1 MiB has 262,144 work-items per launch; its warm
  launch never went below about 274,000 cycles. BFS has 20 launches of 65,536 work-items
  (1.31M); its run never went below 1.81M.
- **It matches where scaling stops.** One core sends 0.35 of these per cycle, so the bank
  saturates at about 2.9 cores. Measured: scaling stops at 2.5x.
- **Hotspot is not affected** because each work-item does much more work, so the bank is not full.

Where the stores come from: `__vx_kernel_setup` in POCL's Vortex support code
(`/opt/vortex-tools/pocl/share/pocl/vortex/kernel_main.c`, copy in
`vortex-patches/kernel_main.orig.c`). It copies the OpenCL work dimension and global offset
(four 32-bit values) from the launch arguments into global variables. Its comment says "once per
launch", but each kernel's entry code calls it for every warp of every block, with all 32 threads
active. The values are the same every time.

Why it costs so much on Vortex: the L1 is write-through (a write-back L1 does not build when the
L2 is the last cache level), so every one of these stores is forwarded to the shared L2, to the
same line and therefore the same bank. The code is software; the write-through L1 turns it into
a limit shared by all cores.

Not checked: the 16-elements-per-thread triad (`triad_n`) has 16x fewer work-items per byte, and
its 8-core ceiling (2.95x) is not explained by this count alone.

## Test of the fix (patched set-up code)

`vortex-patches/kernel_main.nostore.c` stores each value only if it differs from what is already
there (the loads that replace the stores hit the L1). It is mounted over the original file with
`VX_KMAIN=vortex-patches/kernel_main.nostore.c ubench/multicore-pilot`; the image and the
simulator are not changed. Folder `../multicore-pilot-20261215-kfix`, 28 of 28 runs passed,
knob table `ubench/multicore-tables/kfix-knobs.txt`.

Vortex cycles, as shipped and patched (speed-up over one core in brackets):

| Program | Version | 1 core | 2 cores | 4 cores | 8 cores |
| --- | --- | --: | --: | --: | --: |
| Triad 1 MiB, 1 launch | shipped | 1,416,328 | 718,542 (1.97x) | 557,184 (2.54x) | 554,475 (2.55x) |
| Triad 1 MiB, 1 launch | patched | 1,096,572 | 555,509 (1.97x) | 285,833 (3.84x) | 151,233 (7.25x) |
| Triad 1 MiB, 2 launches | shipped | 2,026,939 | 1,030,284 (1.97x) | 831,685 (2.44x) | 828,056 (2.45x) |
| Triad 1 MiB, 2 launches | patched | 1,564,574 | 792,897 (1.97x) | 408,229 (3.83x) | 216,620 (7.22x) |
| BFS 65,536 | shipped | 4,344,830 | 2,324,827 (1.87x) | 1,851,633 (2.35x) | 1,831,409 (2.37x) |
| BFS 65,536 | patched | 3,732,525 | 1,988,269 (1.88x) | 1,232,894 (3.03x) | 947,637 (3.94x) |
| Hotspot 256 | shipped | 5,475,917 | 2,784,405 (1.97x) | 1,362,420 (4.02x) | 720,576 (7.60x) |
| Hotspot 256 | patched | 5,155,819 | 2,633,730 (1.96x) | 1,262,599 (4.08x) | 643,955 (8.01x) |
| NW 1,024 | shipped | 15,320,919 | 9,012,349 (1.70x) | 6,872,512 (2.23x) | 6,112,730 (2.51x) |
| NW 1,024 | patched | 15,352,015 | 8,933,569 (1.72x) | 6,812,683 (2.25x) | 6,109,223 (2.51x) |
| NW 512 | shipped | 3,956,348 | 2,852,358 (1.39x) | 2,553,452 (1.55x) | 2,426,468 (1.63x) |
| NW 512 | patched | 3,947,799 | 2,838,589 (1.39x) | 2,554,636 (1.55x) | 2,429,401 (1.63x) |
| Gaussian 64 | shipped | 1,625,966 | 1,272,142 (1.28x) | 1,209,417 (1.34x) | 1,093,725 (1.49x) |
| Gaussian 64 | patched | 1,491,697 | 1,181,342 (1.26x) | 1,037,083 (1.44x) | 911,210 (1.64x) |

Cycle ratio, Vortex / GPGPU-Sim:

| Program | Version | 1 SM | 2 SMs | 4 SMs | 8 SMs |
| --- | --- | --: | --: | --: | --: |
| Triad 1 MiB, 1 launch | shipped | 4.68 | 4.69 | 7.16 | 13.89 |
| Triad 1 MiB, 1 launch | patched | 3.62 | 3.62 | 3.67 | 3.79 |
| BFS 65,536 | shipped | 2.60 | 2.66 | 3.96 | 6.77 |
| BFS 65,536 | patched | 2.23 | 2.28 | 2.63 | 3.50 |
| Hotspot 256 | shipped | 9.21 | 8.97 | 8.65 | 8.77 |
| Hotspot 256 | patched | 8.67 | 8.48 | 8.02 | 7.83 |
| NW 1,024 | shipped | 3.05 | 3.22 | 3.59 | 3.56 |
| NW 1,024 | patched | 3.06 | 3.19 | 3.56 | 3.56 |
| Gaussian 64 | shipped | 7.12 | 7.69 | 9.01 | 10.00 |
| Gaussian 64 | patched | 6.53 | 7.14 | 7.73 | 8.33 |

Triad bandwidth per warm launch, bytes per cycle:

| Simulator | 1 SM | 2 SMs | 4 SMs | 8 SMs |
| --- | --: | --: | --: | --: |
| GPGPU-Sim | 16.94 | 33.5 | 66.0 | 130.6 |
| Vortex, shipped | 5.15 | 10.09 | 11.46 | 11.50 |
| Vortex, patched | 6.72 | 13.25 | 25.70 | 48.11 |

- **The cause is confirmed.** With the stores removed, triad scales 7.25x on 8 cores and its
  gap to GPGPU-Sim stays at 3.6-3.8x on 1 to 8 SMs.
- **It also costs time on one core.** Patched Vortex is 23% faster on triad, 14% on BFS, 8% on
  Gaussian, 6% on Hotspot and unchanged on NW, on one core.
- **BFS still falls short.** It reaches 3.94x on 8 cores against GPGPU-Sim's 6.18x, so its gap
  still grows from 2.2x to 3.5x. Vortex's instruction count for BFS grows with the core count
  (4.26M to 5.40M) and BFS has 20 short launches, so per-launch cost on every core is the likely
  reason. Not tested.
- The patch is a test, not the final fix: the proper change is to run the set-up once per
  launch, in POCL or in the launch code. A hardware fix (write-back L1, or merging repeated
  stores before the L2) would also remove it; that belongs to the later RTL work.

## Loaded memory: 8 SMs, 32 MiB stream, 32 and 2 DRAM channels

Folder `../multicore-pilot-20261215-loaded` (8 of 8 runs passed). Program: `stream-diag -k triad_n
-m 16 -n 8388608 -l 256`, three 32 MiB arrays, so the data does not fit in the 40 MB L2.
Vortex: 8 cores, virtual memory off (`a100_ocl_novm`), `DCACHE_MSHR_SIZE=16` (64 L1 miss slots in
total, as GPGPU-Sim). GPGPU-Sim: 8 SMs. The 2-channel setting is `PLATFORM_MEMORY_NUM_BANKS=2`
on Vortex and `gpgpu_n_mem=2` on GPGPU-Sim, with the L2 sets scaled to keep 40 MB (4,096 sets).
Knob and point tables: `ubench/multicore-tables/loaded-knobs.txt`, `loaded-points.txt`.

Whole-run cycles:

| Setting | Simulator | 1 launch | 2 launches |
| --- | --- | --: | --: |
| 8 SMs, 32 channels | GPGPU-Sim | 1,797,107 | 3,163,191 |
| 8 SMs, 32 channels | Vortex | 10,140,217 | 11,644,418 |
| 8 SMs, 2 channels | GPGPU-Sim | 6,683,271 | 11,324,749 |
| 8 SMs, 2 channels | Vortex | 15,176,969 | 20,060,297 |

One warm launch (two launches minus one; 100,663,296 bytes moved per launch):

| Setting | GPGPU-Sim cycles | GPGPU-Sim B/cycle | Vortex cycles | Vortex B/cycle | Vortex / GPGPU-Sim |
| --- | --: | --: | --: | --: | --: |
| 1 SM, 32 channels (26 Nov sweep) | 8,436,406 | 11.93 | 11,083,006 | 9.08 | 1.31 |
| 8 SMs, 32 channels | 1,366,084 | 73.69 | 1,504,201 | 66.92 | 1.10 |
| 8 SMs, 2 channels | 4,641,478 | 21.69 | 4,883,328 | 20.61 | 1.05 |

The one-SM row is `gs-triadn-32m-base` and `vx-triadn-32m-l1mshr16` from `../sweep-20261126`
(same program, same Vortex settings except one core).

- **The memory system can be loaded.** Cutting 32 channels to 2 slows a warm launch 3.4x on
  GPGPU-Sim and 3.2x on Vortex. GPGPU-Sim's DRAM utilisation (`bwutil`) rises from 8% to 37%.
  Two channels at the A100's rate can carry 68.9 bytes per cycle, so both simulators reach about
  30% of that (21.7 and 20.6).
- **The two simulators agree when DRAM is the limit.** With 2 channels a warm launch is 5% slower
  on Vortex. On one SM with 32 channels it was 31% slower.
- **The 32-channel agreement (10%) may be a coincidence.** Vortex's 66.9 bytes per cycle is close
  to the 71.7 it reached with the same kernel on 1 MiB, where it stopped scaling at 2.95x. Only
  the 2-channel point is clearly limited by DRAM on both. These runs used the shipped set-up
  code; they should be repeated with the patch.
- **Both scale from 1 to 8 SMs at this size.** GPGPU-Sim 6.18x, Vortex 7.37x per warm launch.
  One core is slow at this size (9.08 bytes per cycle), so 8 cores only just reach the 1 MiB
  figure. Whether more cores would help is not tested.
- **Vortex spends far longer before the warm launch.** The run with one launch is 5.6x longer on
  Vortex than on GPGPU-Sim with 32 channels (10.1M against 1.8M cycles), although a warm launch
  differs by only 10%. Taking one warm launch off, Vortex spends 8.6M cycles on start-up, the
  initialisation kernel and the cold first pass, and GPGPU-Sim 0.4M. Any whole-program comparison
  at this size is dominated by that part, so the tables above use the warm launch.

## Long runs (16 Dec 2026)

The pilot's open points, run at full size: the loaded-memory curve at five channel counts with
the patched set-up code, scaling on inputs large enough to fill 8 SMs, and the barrier fix
together with the patch. Wrapper `ubench/multicore-full` (calls `multicore-pilot` once per part,
twice so a failed row is retried). 80 runs, all passed on the first pass, 06:39 to 16:35 UTC
(9 h 56 min) on the Mac, 8 jobs at a time. Wrapper output `logs/multicore-full-20261215.out`.

| Part | Folder under `results/` | Runs | Tables in `ubench/multicore-tables/` |
| --- | --- | --: | --- |
| Loaded memory, patched Vortex | `multicore-full-20261215-loaded-kfix` | 24 | `full-loaded-knobs.txt`, `full-loaded-points.txt` |
| Barrier inlined + patch, Vortex | `multicore-full-20261215-baropt-kfix` | 8 | `kfix-knobs.txt`, `full-baropt-points.txt` |
| Scaling, both simulators, shipped Vortex | `multicore-full-20261215-scaling` | 32 | `full-scaling-knobs.txt`, `full-scaling-points.txt` |
| Scaling, patched Vortex | `multicore-full-20261215-scaling-kfix` | 16 | `kfix-knobs.txt`, `full-scaling-points.txt` |
| Smoke test before the long runs | `multicore-full-20261215-smoke` | 6 | `full-smoke-knobs.txt`, `full-smoke-points.txt` |

Checks: GPGPU-Sim's 8-SM runs with 32 and 2 channels give the same cycle counts as the pilot
(1,797,107 / 3,163,191 and 6,683,271 / 11,324,749), and its one-SM warm launch (8,436,406)
matches the 26 Nov sweep.

### Loaded-memory curve

Same program and settings as "Loaded memory" above (`triad_n`, three 32 MiB arrays, 8 SMs, Vortex
with virtual memory off and `DCACHE_MSHR_SIZE=16`), now with the patched set-up code on Vortex
and 32, 8, 4, 2 and 1 DRAM channels. GPGPU-Sim's L2 keeps 8,192 sets in total at every channel
count (`S:256` at 32 channels to `S:8192` at 1).

Whole-run cycles:

| Setting | GPGPU-Sim, 1 launch | GPGPU-Sim, 2 launches | Vortex, 1 launch | Vortex, 2 launches |
| --- | --: | --: | --: | --: |
| 1 SM, 32 channels | 11,915,121 | 20,351,527 | 30,284,271 | 41,251,494 |
| 8 SMs, 32 channels | 1,797,107 | 3,163,191 | 3,939,242 | 5,398,127 |
| 8 SMs, 8 channels | 2,697,065 | 4,678,530 | 4,368,568 | 6,085,671 |
| 8 SMs, 4 channels | 3,910,378 | 6,723,715 | 5,761,604 | 8,241,534 |
| 8 SMs, 2 channels | 6,683,271 | 11,324,749 | 9,391,915 | 14,255,223 |
| 8 SMs, 1 channel | 14,343,331 | 24,561,231 | 16,454,442 | 24,642,385 |

One warm launch (two launches minus one; 100,663,296 bytes moved). "Share" is bytes per cycle
over what the channels can carry at the A100's rate (34.45 bytes per cycle per channel):

| Setting | GPGPU-Sim cycles | B/cycle | Share | Vortex cycles | B/cycle | Share | Vortex / GPGPU-Sim |
| --- | --: | --: | --: | --: | --: | --: | --: |
| 1 SM, 32 channels | 8,436,406 | 11.93 | 1.1% | 10,967,223 | 9.18 | 0.8% | 1.30 |
| 8 SMs, 32 channels | 1,366,084 | 73.69 | 6.7% | 1,458,885 | 69.00 | 6.3% | 1.07 |
| 8 SMs, 8 channels | 1,981,465 | 50.80 | 18.4% | 1,717,103 | 58.62 | 21.3% | 0.87 |
| 8 SMs, 4 channels | 2,813,337 | 35.78 | 26.0% | 2,479,930 | 40.59 | 29.5% | 0.88 |
| 8 SMs, 2 channels | 4,641,478 | 21.69 | 31.5% | 4,863,308 | 20.70 | 30.0% | 1.05 |
| 8 SMs, 1 channel | 10,217,900 | 9.85 | 28.6% | 8,187,943 | 12.29 | 35.7% | 0.80 |

GPGPU-Sim's DRAM utilisation (`bwutil`, run with two launches): 8% / 22% / 31% / 37% / 34% at
32 / 8 / 4 / 2 / 1 channels.

- **Both simulators trace the same curve.** From 1 to 4 channels the rate about doubles with
  the channel count on both (GPGPU-Sim 9.9 / 21.7 / 35.8, Vortex 12.3 / 20.7 / 40.6 bytes per
  cycle): DRAM is the limit. From 8 channels on it flattens (50.8 / 73.7 and 58.6 / 69.0): the
  SMs are the limit.
- **Agreement is within 20% at every channel count**, and it is not one-sided: Vortex is 7% and
  5% slower at 32 and 2 channels and 13%, 12% and 20% faster at 8, 4 and 1.
- **Neither model uses more than about a third of the channels' rate** when DRAM is the limit
  (26-32% on GPGPU-Sim, 30-36% on Vortex).
- **Cutting channels costs GPGPU-Sim more.** 32 to 1 channel slows a warm launch 7.5x on
  GPGPU-Sim and 5.6x on Vortex.
- **The pilot's agreement was not an effect of the set-up stores.** The patch changes a warm
  launch by 3% at 32 channels (1,504,201 to 1,458,885) and 0.4% at 2 channels (4,883,328 to
  4,863,308). This kernel has only 524,288 work-items per launch, far below one per cycle.
- **Scaling from 1 to 8 SMs at this size:** GPGPU-Sim 6.18x, Vortex 7.52x per warm launch.
- **The long Vortex start-up in the pilot was the set-up stores.** The initialisation kernel
  has one work-item per element, 8,388,608 of them, so shipped Vortex needs at least 8.4M cycles
  for it. A run with one launch minus a warm launch: shipped 8.64M (32 channels) and 10.29M
  (2 channels); patched 2.48M and 4.53M; GPGPU-Sim 0.43M and 2.04M.

Not controlled: GPGPU-Sim splits its L2 into two slices per channel
(`gpgpu_n_sub_partition_per_mchannel 2`), so it has 64 L2 slices at 32 channels and 2 at one
channel. Vortex keeps 64 L2 banks at every channel count. Whether this is why GPGPU-Sim is
slower at 1 channel is not tested. Why GPGPU-Sim is the faster one at 2 channels and the slower
one at 1, 4 and 8 is not explained.

### Scaling on larger inputs

Inputs: BFS 262,144 nodes (`rodinia/bfs/graph262144.txt`, made with `graphgen.py 262144 1`;
22 launches), Gaussian 256 (510 launches; the larger kernel has 65,536 work-items) and 128
(254 launches; 16,384 work-items, 8 SMs filled once), NW 2,048 (255 launches). Vortex: profile
`a100_ocl`, POCL library as shipped (barrier not inlined).

Cycles (speed-up over one SM in brackets):

| Program | Simulator | 1 SM | 2 SMs | 4 SMs | 8 SMs |
| --- | --- | --: | --: | --: | --: |
| BFS 262,144 | GPGPU-Sim | 8,926,899 | 4,521,074 (1.97x) | 2,304,680 (3.87x) | 1,195,468 (7.47x) |
| BFS 262,144 | Vortex, shipped | 19,035,981 | 9,852,407 (1.93x) | 8,012,318 (2.38x) | 8,012,612 (2.38x) |
| BFS 262,144 | Vortex, patched | 16,371,884 | 8,455,887 (1.94x) | 5,389,603 (3.04x) | 4,278,681 (3.83x) |
| Gaussian 256 | GPGPU-Sim | 11,423,728 | 5,540,985 (2.06x) | 2,940,880 (3.88x) | 1,689,500 (6.76x) |
| Gaussian 256 | Vortex, shipped | 49,595,208 | 26,671,891 (1.86x) | 20,684,029 (2.40x) | 20,286,996 (2.44x) |
| Gaussian 256 | Vortex, patched | 43,477,702 | 22,909,061 (1.90x) | 13,591,182 (3.20x) | 8,990,281 (4.84x) |
| Gaussian 128 | GPGPU-Sim | 1,441,758 | 787,098 (1.83x) | 478,842 (3.01x) | 360,853 (4.00x) |
| Gaussian 128 | Vortex, shipped | 7,395,467 | 4,688,641 (1.58x) | 3,931,941 (1.88x) | 3,821,331 (1.94x) |
| Gaussian 128 | Vortex, patched | 6,448,609 | 4,197,835 (1.54x) | 3,056,563 (2.11x) | 2,462,552 (2.62x) |
| NW 2,048 | GPGPU-Sim | 18,029,588 | 10,771,135 (1.67x) | 6,004,358 (3.00x) | 4,251,260 (4.24x) |
| NW 2,048 | Vortex, shipped | 64,576,194 | 33,188,441 (1.95x) | 21,186,611 (3.05x) | 16,853,979 (3.83x) |
| NW 2,048 | Vortex, patched | 64,500,809 | 33,299,805 (1.94x) | 21,056,815 (3.06x) | 16,833,238 (3.83x) |

Cycle ratio, Vortex / GPGPU-Sim:

| Program | Version | 1 SM | 2 SMs | 4 SMs | 8 SMs |
| --- | --- | --: | --: | --: | --: |
| BFS 262,144 | shipped | 2.13 | 2.18 | 3.48 | 6.70 |
| BFS 262,144 | patched | 1.83 | 1.87 | 2.34 | 3.58 |
| Gaussian 256 | shipped | 4.34 | 4.81 | 7.03 | 12.01 |
| Gaussian 256 | patched | 3.81 | 4.13 | 4.62 | 5.32 |
| Gaussian 128 | shipped | 5.13 | 5.96 | 8.21 | 10.59 |
| Gaussian 128 | patched | 4.47 | 5.33 | 6.38 | 6.82 |
| NW 2,048 | shipped | 3.58 | 3.08 | 3.53 | 3.96 |
| NW 2,048 | patched | 3.58 | 3.09 | 3.51 | 3.96 |

Speed-up on 8 SMs against input size (pilot sizes first):

| Program | GPGPU-Sim | Vortex, shipped | Vortex, patched |
| --- | --- | --- | --- |
| BFS 65,536 / 262,144 | 6.18x / 7.47x | 2.37x / 2.38x | 3.94x / 3.83x |
| Gaussian 64 / 128 / 256 | 2.09x / 4.00x / 6.76x | 1.49x / 1.94x / 2.44x | 1.64x / 2.62x / 4.84x |
| NW 512 / 1,024 / 2,048 | 1.66x / 2.93x / 4.24x | 1.63x / 2.51x / 3.83x | 1.63x / 2.51x / 3.83x |

- **On GPGPU-Sim the weak scaling in the pilot was the input size.** With larger inputs BFS
  reaches 7.47x and Gaussian 6.76x on 8 SMs. NW reaches 4.24x and is still short of work: one
  launch has at most 2,048 work-items, one core's worth.
- **The ceiling of shipped Vortex is confirmed on two more programs at full size.** BFS takes
  the same time on 4 and 8 cores (8,012,318 and 8,012,612 cycles) and Gaussian 256 gains 2%.
  The gap to GPGPU-Sim grows from 2.1x to 6.7x on BFS and from 4.3x to 12.0x on Gaussian 256.
- **The floor follows the work-item count.** BFS: 8.01M cycles for 5.77M work-items (1.39 cycles
  each); the pilot's 65,536-node graph gave 1.81M for 1.31M (1.38 each). Gaussian 256: 20.29M
  cycles for 16.7M work-items (1.21 each).
- **The patch removes the floor.** Gaussian 256 goes from 2.44x to 4.84x on 8 cores and BFS
  from 2.38x to 3.83x. On one core the patch gives 16% on BFS, 14% on Gaussian 256, 15% on
  Gaussian 128 and nothing on NW.
- **Patched Vortex still scales less than GPGPU-Sim**, so the gap still grows with the SM
  count: BFS 1.8x to 3.6x, Gaussian 256 3.8x to 5.3x. NW's gap stays at 3.1-4.0x.
- **BFS's shortfall is not launch cost.** The pilot's guess was the cost of 20 short launches
  on every core. The graph here is 4x larger with about the same number of launches (22), and
  patched Vortex scales the same (3.83x against 3.94x) while GPGPU-Sim improves (6.18x to
  7.47x). Each core holds 63 of 64 warps but runs fewer instructions per cycle as cores are
  added (1.07 / 1.05 / 0.84 / 0.55 on 1 / 2 / 4 / 8 cores), the same pattern as at the
  set-up-store ceiling but weaker. So BFS has a second limit shared by the cores. Not found;
  the debug-log method above would find it.
- **Gaussian's remaining shortfall is partly launch cost.** Vortex's instruction count grows
  with the core count (82.2M to 96.8M at size 256, about 4,000 instructions per launch per
  extra core; 11.3M to 18.6M at size 128), and half of the launches are the small kernel,
  which cannot use 8 cores. Per-core instructions per cycle fall less than on BFS
  (1.89 / 1.86 / 1.67 / 1.42).
- **NW at this size does not fill the cores.** Resident warps per core fall from 48 to 36, 17
  and 9 of 64 on 1, 2, 4 and 8 cores. Both simulators scale about 4x and the gap is flat.

### Barrier inlined plus patched set-up code

Vortex only, POCL library with barrier() inlined (`VX_LIB=diag/kernel-riscv64-barrier-opt2.bc`,
from the 24-25 Nov follow-up) and the patched set-up code, pilot input sizes. GPGPU-Sim cycles
are the pilot's.

| Program | Vortex version | 1 SM | 2 SMs | 4 SMs | 8 SMs |
| --- | --- | --: | --: | --: | --: |
| Hotspot 256 | shipped | 5,475,917 | 2,784,405 (1.97x) | 1,362,420 (4.02x) | 720,576 (7.60x) |
| Hotspot 256 | patched | 5,155,819 | 2,633,730 (1.96x) | 1,262,599 (4.08x) | 643,955 (8.01x) |
| Hotspot 256 | patched + barrier | 2,813,271 | 1,443,276 (1.95x) | 740,981 (3.80x) | 385,107 (7.31x) |
| NW 1,024 | shipped | 15,320,919 | 9,012,349 (1.70x) | 6,872,512 (2.23x) | 6,112,730 (2.51x) |
| NW 1,024 | patched | 15,352,015 | 8,933,569 (1.72x) | 6,812,683 (2.25x) | 6,109,223 (2.51x) |
| NW 1,024 | patched + barrier | 10,874,014 | 6,619,624 (1.64x) | 5,273,518 (2.06x) | 4,901,744 (2.22x) |

Cycle ratio, Vortex / GPGPU-Sim:

| Program | Vortex version | 1 SM | 2 SMs | 4 SMs | 8 SMs |
| --- | --- | --: | --: | --: | --: |
| Hotspot 256 | shipped | 9.21 | 8.97 | 8.65 | 8.77 |
| Hotspot 256 | patched + barrier | 4.73 | 4.65 | 4.71 | 4.69 |
| NW 1,024 | shipped | 3.05 | 3.22 | 3.59 | 3.56 |
| NW 1,024 | patched + barrier | 2.17 | 2.36 | 2.76 | 2.86 |

- **With both software fixes Hotspot's gap is 4.7x and flat from 1 to 8 SMs** (9.2x to 8.8x as
  shipped). Hotspot scales 7.31x on Vortex against 7.23x on GPGPU-Sim.
- **The barrier fix holds on several SMs.** It makes Hotspot 1.67-1.83x and NW 1.25-1.41x
  faster than the patch alone, at every SM count.
- NW 1,024 does not fill the cores (4.5 of 64 warps resident per core on 8 cores), so its
  scaling says little.

### What the long runs change

1. The loaded-memory result is now a curve with five points, not one: the two simulators agree
   within 20% from 1 to 32 channels, with patched Vortex.
2. The scaling ceiling and the fix are shown on three programs at sizes that fill 8 SMs
   (triad, BFS, Gaussian), not on triad alone.
3. Poor scaling of NW and Gaussian in the pilot was the input size on GPGPU-Sim. On Vortex,
   Gaussian and BFS still scale less than on GPGPU-Sim after the patch.
4. New open point: the second limit on BFS (3.83x on 8 cores, patched). The pilot's guess
   (launch cost) does not hold. Found the same day: the per-core data TLB, see "BFS's second
   limit" below.
5. Open at the time, explained since (see "Checks before the RTL work"): the 8-core ceiling of `triad_n` on 1 MiB (2.95x, shipped). The
   patch changes this kernel little at 32 MiB, so the set-up stores are probably not the cause;
   it was not rerun on 1 MiB with the patch except as the smoke test (1 MiB, 8 SMs only:
   Vortex 131,860 cycles at 8 and 4 channels, 139,038 at 1; GPGPU-Sim 41,006 / 45,241 /
   104,616).

## BFS's second limit: the per-core data TLB (16 Dec 2026)

Question from the long runs: patched BFS scales only 3.8-3.9x on 8 cores at every graph size.
Answer: address translation. Each core's data TLB has 16 entries (`DTLB_SIZE`), BFS's edge loop
reads and writes at random node numbers and misses it, and every miss goes to the one
second-level TLB shared by all cores. With a 256-entry data TLB, or with virtual memory off,
BFS 65,536 scales 5.55x on 8 cores (GPGPU-Sim 6.18x). All Vortex runs here use the patched
set-up code.

Folders under `results/`: `multicore-bfsdbg-20261216` (small graphs, 8 runs; debug logs and
script outputs), `-novm` (8 runs), `-tlb` (7 runs), `-novm262k` (2 runs). All passed. Tables in
`ubench/multicore-tables/`: `bfsdbg-points.txt`, `bfsnovm-points.txt`, `kfix-novm-knobs.txt`,
`bfstlb-knobs.txt`, `bfstlb-points.txt`, `kfix-novm-c1c8-knobs.txt`, `bfsnovm262k-points.txt`.
New graphs `rodinia/bfs/graph16384.txt` and `graph32768.txt` (`graphgen.py <nodes> 1`).

### A small graph that shows the limit

| Graph | 1 core | 2 cores | 4 cores | 8 cores |
| --- | --: | --: | --: | --: |
| BFS 16,384 | 938,309 | 556,176 (1.69x) | 367,740 (2.55x) | 289,603 (3.24x) |
| BFS 32,768 | 1,755,967 | 968,254 (1.81x) | 605,972 (2.90x) | 470,256 (3.73x) |

The 32,768-node graph (18 launches, 512 blocks of 64 work-items per launch) is used for the log.

### Debug log on 1 and 8 cores

Runner `ubench/vx-debuglog-lite`: as `vx-debuglog`, but it filters the log while the simulator
runs and keeps only the lines the scripts read (59.0M lines to 14.0M on 1 core, 86.5M to 21.4M
on 8 cores; 307 MB and 542 MB gzipped). The debug builds give the same cycle counts as the
normal builds (1,755,967 and 470,256). New script `ubench/dbglog-mem.py` splits each load and
store into its steps. Outputs in the folder: `l2lines-*.txt`, `gaps-*.txt`, `gaps-all-*.txt`,
`mem-*.txt`.

- **No hot L2 line this time.** The line at `0x80001000` gets 961 requests in the whole 8-core
  run (the patch works). The busiest L2 bank has 2.9% of the requests, and the L2 answers a
  load in about 100 cycles on 1 core and on 8.
- **Where the extra time goes.** If 8 cores scaled perfectly, all warps together would spend
  the same time as on one core (112.7M warp-cycles). They spend 253.1M:

| Part | Warp-cycles, 1 core | 8 cores | Share of the extra |
| --- | --: | --: | --: |
| Start-up code, run once per launch by every warp slot | 7.9M | 63.8M | 40% |
| Warp slot idle after its last block (`TMC x0`) | 3.3M | 40.8M | 27% |
| BFS_1 edge loop (`0x80000128`-`0x80000184`) | 34.6M | 70.5M | 26% |
| Everything else | 67.0M | 78.0M | 8% |

- **Start-up code.** 127 instructions (stack set-up and saves by all 32 threads, starting at
  `0x80000000`) run once per launch on each of a core's 64 warp slots, whatever the work:
  1,152 times on 1 core, 9,216 times on 8. This is the instruction growth with the core count
  seen since the pilot (2.07M to 3.09M here). Its stack lines miss the L1, so it takes about
  6,900 cycles per warp slot per launch. Thread-level stores rise from 1.21M to 3.54M and L2
  load requests from 95K to 269K.
- **Idle slots.** With 8 cores a core gets two rounds of blocks per launch, not sixteen, so a
  slot that finishes early waits for the launch to end (2,278 cycles on average against 179).
- These two are costs per launch. They are a large share on this small graph (a launch is
  26,000 cycles on 8 cores) and a small one on the 262,144-node graph (194,000 cycles a launch).
- **Edge loop: every load and store takes about twice as long on 8 cores**, and only there.
  Means, in cycles, 1 core -> 8 cores:

| Instruction (BFS_1) | Issue to LSU request | LSU request to commit, L1 hit | Issue to commit |
| --- | --: | --: | --: |
| `g_graph_edges[i]` load (`0x148`) | 42 -> 100 | 33 -> 58 | 118 -> 212 |
| `g_graph_visited[id]` load (`0x150`) | 42 -> 98 | 34 -> 58 | 114 -> 214 |
| `g_cost[tid]` load (`0x160`) | 43 -> 114 | 31 -> 65 | 105 -> 214 |
| `g_cost[id]` store (`0x174`) | 43 -> 114 | - | 38 -> 86 |
| node reload (`0x17c`) | 45 -> 123 | 32 -> 70 | 79 -> 202 |
| kernel argument load (`0x88`), for comparison | 49 -> 57 | 35 -> 36 | 92 -> 103 |

  The wait grows before the request leaves the load/store unit, and the L2's own time does not
  change (last L2 request to commit: about 100 cycles on both). So the delay is in the core's
  front end for memory, where addresses are translated, and it hits the instructions with random
  addresses.

### Tests: virtual memory off, and TLB settings

BFS 65,536, patched (GPGPU-Sim: 1,672,126 / 872,600 / 468,102 / 270,419 cycles, 6.18x):

| Vortex setting | 1 core | 2 cores | 4 cores | 8 cores |
| --- | --: | --: | --: | --: |
| Base (`DTLB_SIZE=16`) | 3,732,525 | 1,988,269 (1.88x) | 1,232,894 (3.03x) | 947,637 (3.94x) |
| Virtual memory off (`a100_ocl_novm`) | 3,316,851 | 1,750,848 (1.89x) | 975,220 (3.40x) | 597,848 (5.55x) |
| `DTLB_SIZE=64` | 3,440,134 | - | - | 659,373 (5.22x) |
| `DTLB_SIZE=256` | 3,414,657 | - | - | 614,983 (5.55x) |
| `PTW_NUM_WALKERS=8` (from 2) | - | - | - | 947,347 |
| `L2_TLB_LATENCY=1` (from 4) | - | - | - | 949,624 |
| `L2_TLB_SIZE=4096` (from 512) | - | - | - | 947,575 |

BFS 32,768 with virtual memory off: 1,610,322 / 887,785 (1.81x) / 534,389 (3.01x) / 354,596
(4.54x), against 3.73x with it on.

Cycle ratio, Vortex / GPGPU-Sim, BFS 65,536:

| Vortex version | 1 SM | 2 SMs | 4 SMs | 8 SMs |
| --- | --: | --: | --: | --: |
| Shipped | 2.60 | 2.66 | 3.96 | 6.77 |
| Patched | 2.23 | 2.28 | 2.63 | 3.50 |
| Patched, virtual memory off | 1.98 | 2.01 | 2.08 | 2.21 |
| Patched, `DTLB_SIZE=256` | 2.04 | - | - | 2.27 |

- **The limit is the per-core data TLB.** 64 entries recover most of the loss and 256 all of
  it: the same 5.55x as with virtual memory off.
- **The walkers and the shared TLB's size and latency are not the limit** (no change).
- **Mechanism, from the source, not measured directly:** the profile gives each core a 16-entry
  data TLB (`VX_CFG_DTLB_SIZE`). Misses go to one second-level TLB shared
  by the cluster (`sim/simx/mem/tlb_l2.h`: "one per tick" lookup, 512 entries), so all cores
  queue at it. On one core the small TLB costs 9-13%; on 8 cores it costs 44-58%. Counted
  directly in "Checks before the RTL work" below.
- **With it fixed the BFS gap is almost flat:** 2.0x on one SM and 2.2-2.3x on 8.
- **What is left** (5.55x against 6.18x) is the cost per launch: the start-up code on every
  warp slot and the idle slots.
- **This is a setting we could not match.** GPGPU-Sim has no TLB model. The 16-entry data TLB
  is the Vortex default kept in the `a100` profile, not an A100 figure.

### Larger TLB on the full-size BFS graph and on Gaussian

Folders `multicore-tlb2-20261216-bfs` and `-gaussian` (6 runs each, all passed); tables
`tlb2-bfs-knobs.txt`, `tlb2-bfs-points.txt`, `tlb2-gaussian-knobs.txt`,
`tlb2-gaussian-points.txt`. The virtual-memory-off BFS rows are from `multicore-bfsdbg-20261216-novm262k`.
All Vortex runs patched.

BFS 262,144:

| Setting | 1 SM | 8 SMs | Speed-up | Vortex / GPGPU-Sim, 1 SM | 8 SMs |
| --- | --: | --: | --: | --: | --: |
| GPGPU-Sim | 8,926,899 | 1,195,468 | 7.47x | - | - |
| Vortex, `DTLB_SIZE=16` (base) | 16,371,884 | 4,278,681 | 3.83x | 1.83 | 3.58 |
| Vortex, `DTLB_SIZE=64` | 15,011,103 | 3,323,518 | 4.52x | 1.68 | 2.78 |
| Vortex, `DTLB_SIZE=256` | 14,340,846 | 2,031,730 | 7.06x | 1.61 | 1.70 |
| Vortex, `DTLB_SIZE=1024` | 14,309,362 | 2,006,252 | 7.13x | 1.60 | 1.68 |
| Vortex, virtual memory off | 13,885,088 | 1,929,577 | 7.20x | 1.56 | 1.61 |

- **At full size the TLB is the whole of BFS's shortfall.** With 256 entries patched BFS scales
  7.06x against GPGPU-Sim's 7.47x, and the gap is 1.6x on one SM and 1.7x on 8 (1.8x to 3.6x
  with 16 entries).
- **The entries needed grow with the data.** 64 entries recovered most of the loss on the
  65,536-node graph (5.22x of 5.55x) but not here (4.52x of 7.20x). 256 are enough at both
  sizes; 1,024 add 1%.
- The 256-entry TLB makes BFS 14% faster on one core and 2.11x faster on 8.

Gaussian 256:

| Setting | 1 SM | 8 SMs | Speed-up | Vortex / GPGPU-Sim, 1 SM | 8 SMs |
| --- | --: | --: | --: | --: | --: |
| GPGPU-Sim | 11,423,728 | 1,689,500 | 6.76x | - | - |
| Vortex, `DTLB_SIZE=16` (base) | 43,477,702 | 8,990,281 | 4.84x | 3.81 | 5.32 |
| Vortex, `DTLB_SIZE=64` | 41,050,997 | 8,704,741 | 4.72x | 3.59 | 5.15 |
| Vortex, `DTLB_SIZE=256` | 40,366,561 | 8,676,687 | 4.65x | 3.53 | 5.14 |
| Vortex, virtual memory off | 40,013,389 | 8,253,345 | 4.85x | 3.50 | 4.89 |

- **The TLB is not Gaussian's limit.** Its speed-up on 8 cores stays at 4.7-4.9x with any TLB
  size and with virtual memory off. Gaussian reads its rows in order, so it misses the TLB far
  less than BFS. A larger TLB makes it 6-8% faster on one core and 3-4% on 8.
- **Gaussian's shortfall fits a fixed cost per launch.** Taking time = fixed + work / SMs from
  the 1- and 8-SM runs gives a fixed part of 4.06M cycles on Vortex (about 8,000 cycles for each
  of the 510 launches; 7,300 with virtual memory off) and 0.30M on GPGPU-Sim (about 600 per
  launch). The same fit gives the 2- and 4-SM runs within 4% on Vortex and 6% on GPGPU-Sim.
  This is a fit, not a direct measurement, but it agrees with the BFS debug log, where the
  start-up code takes about 6,900 cycles per warp slot per launch.
- So the remaining multi-SM loss on Gaussian is Vortex's launch cost, which is paid on every
  core and does not shrink with more cores. Not tested by changing the launch code.

### Checks before the RTL work (16 Dec 2026)

Folders: `multicore-bfsdbg-20261216/dbg4-bfs32k-c1`, `-c8` (debug logs at level 4) with
`tlb-c1.txt`, `tlb-c8.txt`; `multicore-chk-20261216-triadn` (12 runs) and `-mega` (6 runs), all
passed. Tables `chk-triadn-knobs.txt`, `chk-triadn-points.txt`, `chk-mega-knobs.txt`,
`chk-mega-points.txt`. All Vortex runs patched.

**1. The queue at the shared TLB, counted.** SimX prints every first-level TLB miss at debug
level 4 (`tlb-miss`). Runner: `vx-debuglog-lite` with `DEBUG_LEVEL=4
KEEP_EXTRA='tlb-miss:|walk-req:'`; script `ubench/dbglog-tlb.py`. BFS 32,768, same cycle counts
as the normal build (1,755,967 and 470,256). The shared TLB accepts one lookup and returns one
answer per cycle for the whole cluster (`sim/simx/mem/tlb_l2.cpp`, steps 2 and 5 of `on_tick`).

| | 1 core | 8 cores |
| --- | --: | --: |
| First-level TLB misses (all but 18 and 144 are data) | 188,656 | 176,207 |
| Pages they touch | 397 | 791 |
| Misses per cycle, whole run | 0.107 | 0.356 |
| Busiest 1,000-cycle window | 0.416 | 1.007 |
| Windows at 0.95 misses per cycle or more | 0 of 1,763 | 153 of 496 (31%) |
| Page walks (the shared TLB misses too) | 2,161 | 2,233 |

- **The shared TLB is at its limit for 31% of the 8-core run**, and about 87% of all misses
  happen in those windows. On one core it never passes 0.42 per cycle.
- The number of misses is the same on 1 and 8 cores; 8 cores ask for them 8 times faster, and
  the shared TLB serves one per cycle. Page walks are rare (about 1% of misses), which is why
  more walkers changed nothing.
- This confirms the mechanism given above, which was read from the source.

**2. The 16-elements-per-thread stream on 1 MiB (`triad_n`), with the patch.** Shipped figures
from `multicore-pilot-20261215-perf`. One warm launch = two launches minus one (3,145,728 bytes).

| Vortex version | 1 launch, 1 core | 1 launch, 8 cores | Warm launch, 1 core | Warm launch, 8 cores | Warm B/cycle, 8 cores |
| --- | --: | --: | --: | --: | --: |
| Shipped | 934,203 | 322,943 (2.89x) | 129,635 | 43,897 (2.95x) | 71.7 |
| Patched | 741,879 | 116,099 (6.39x) | 115,528 | 29,395 (3.93x) | 107.0 |
| Patched, `DTLB_SIZE=256` | 738,797 | 108,187 (6.83x) | 112,704 | 21,670 (5.20x) | 145.2 |
| Patched, 2 MB pages | 722,843 | 104,641 (6.91x) | 103,598 | 19,260 (5.38x) | 163.3 |

Patched, 1 / 2 / 4 / 8 cores: 741,879 / 389,081 / 209,114 / 116,099 for one launch, and
115,528 / 71,631 / 45,302 / 29,395 for a warm launch (1.61x / 2.55x / 3.93x).

- **The 2.95x ceiling is explained by the same three causes.** The set-up stores take it to
  3.93x and the TLB to 5.2-5.4x. The whole run with one launch scales 6.4-6.9x, because the
  initialisation kernel (262,144 work-items) was held back most by the set-up stores.
- **The rest fits the launch cost.** A warm launch on 8 cores with 2 MB pages (19,260 cycles)
  equals one eighth of the one-core launch plus a fixed 7,200 cycles, the same size as the
  fit on Gaussian (7,300 with virtual memory off). Not tested by changing the launch code.
- Each thread of this kernel covers 64 bytes of each array, so a core's 64 warps work on about
  96 pages at once, more than 16 TLB entries. The one-element triad stays within a few pages.

**3. 2 MB pages: a software fix for the TLB limit.** The Vortex runtime can map the whole heap
with 2 MB pages (`VORTEX_VM_MEGAPAGE_HEAP=1`, `sw/runtime/common/vm.cpp`; its comment says GPU
drivers back allocations this way). Passed with the new `VX_ENV` option of `sweep-job`. The
data TLB stays at 16 entries.

| BFS 65,536, patched | 1 core | 8 cores | Speed-up | Vortex / GPGPU-Sim, 1 SM | 8 SMs |
| --- | --: | --: | --: | --: | --: |
| 4 KB pages (base) | 3,732,525 | 947,637 | 3.94x | 2.23 | 3.50 |
| 2 MB pages | 3,396,557 | 605,698 | 5.61x | 2.03 | 2.24 |
| `DTLB_SIZE=256`, 4 KB pages | 3,414,657 | 614,983 | 5.55x | 2.04 | 2.27 |
| Virtual memory off | 3,316,851 | 597,848 | 5.55x | 1.98 | 2.21 |

- **2 MB pages remove the TLB limit without a hardware change** (BFS 1.56x faster on 8 cores,
  10% on one), as well as a 256-entry TLB does. Not run on the 262,144-node graph.
- So the TLB limit can be fixed in three ways: a larger first-level TLB (hardware setting), a
  shared TLB that serves more than one lookup per cycle (hardware, not tested), or 2 MB pages
  (runtime option). Which one is the fair match for an A100 is a choice for the write-up.

## Pitfalls

- A Vortex job sometimes writes empty `sim.log` and `time.log` to the shared folder when many
  containers start together (Colima virtiofs). The row says FAILED; rerunning the driver retries it.
- `FILTER` is matched against the whole job line, so end an id with `\|`, not `$`.
- SimX prints "SIMX-MT: parallel execution disabled" with more than one core and virtual memory
  on; the run is still correct, only single-threaded on the host.
- SimX reuses instruction ids (the `#number` at the end of a debug-log line), so a script must
  start a new record at each `schedule` line.
- A warp keeps several instructions in flight, so per-stage times overlap. Use the time from one
  fetch to the next (`dbglog-gaps.py`) to see where a warp waits.
- The debug logs are large (125 MB and 265 MB gzipped for a 32,768-element triad).
