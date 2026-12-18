# 10-stencil diagnostics: why is the full-chip gap ~50x? (17 Dec 2026)

Question: Vortex waits 430-630 cycles per load at 108 cores and runs ~50x GPGPU-Sim's cycles, while
full-chip GEMM (`gemm-trial`) was 10.4x. Is it L2 contention?

Setup: Parboil stencil, 128x128x16 grid, one launch per run (start-up included), all runs PASSED the
CPU check. One change at a time on top of the full-chip profiles (`a100_full_novm`, `gpgpusim-full`).
Runs: `stencil-diag/` (22 runs) and `stencil-diag2/` (8 runs, core-count sweep). Driver:
`experiments/10-stencil/run-diag`.

## Results

**Core-count scaling (the key result)**

| Cores / SMs | Vortex cycles | GPGPU-Sim cycles | VX/GS | Vortex warp instr. | Vortex load latency |
|---:|---:|---:|---:|---:|---:|
| 1 | 968,560 | 184,092 | 5.3x | 935,544 | 35 |
| 8 | 242,902 | 30,389 | 8.0x | 989,304 | 83 |
| 27 | 243,626 | 10,550 | 23.1x | 1,135,224 | n/a (class 1 per-core max) |
| 108 | 259,784 | 6,096 | 42.6x | 1,757,304 | 437 (core max 489) |

GPGPU-Sim speeds up 30x from 1 to 108 SMs. **Vortex speeds up 4x from 1 to 8 cores and then not at
all**: 8, 27 and 108 cores all take ~243-260K cycles. Past 8 cores each core gets less work but runs it
proportionally slower (core IPC 0.51 at 8, 0.17 at 27, 0.064 at 108), so the chip delivers a fixed
~3.7 useful warp-IPC. Load latency rises because the same total work queues behind the same ceiling.

**One-change variants at 108 cores (Vortex)**

| Variant | Cycles | vs base | L2 requests |
|---|---:|---:|---:|
| base | 259,784 | 1.00 | 1.12M |
| L2 banks 64 -> 128 | 249,988 | 0.96 | 1.12M |
| L2 MSHRs 32 -> 128 per bank | 260,189 | 1.00 | 1.12M |
| LSU lanes 8 -> 32 per block | 137,372 | 0.53 | 0.69M |
| work-group 32 (vs 128) | 260,636 | 1.00 | (same instructions) |
| 1 core, LSU 32 | 493,349 (vs 968,560) | 0.51 | 0.26M (vs 0.45M) |

(Work-group 256 is not comparable: the 126-wide rows are padded to 256 threads, 2.3M instructions.)

## Answers

1. **L2 contention is ruled out as the cause.** Doubling the L2 banks gives 4%, quadrupling the L2 MSHRs
   gives nothing. The L2 runs at 4.3 requests/cycle against 64 banks.
2. **The 430-630-cycle loads come with a chip-wide ceiling that Vortex reaches at ~8 cores** (the
   follow-up below shows the long loads are a symptom, and the ceiling is not in the memory path). At 1 core the same loads take 35 cycles. The ceiling scales with the number of memory
   requests, not with L2 size: 32 LSU lanes (fewer, wider requests, -38% L2 requests) halve the time at
   both 1 and 108 cores. Where exactly it sits in the shared core-to-L2-to-memory path (L2 input
   arbitration over 432 core ports, the L2 link, or DRAM) is not pinned down yet. Vortex's DRAM counter
   is not usable here: it reports 21 requests on every small-grid run while the L2 reports 34K-171K
   read misses.
3. **Vortex also runs start-up code on every core.** 108 cores run 1.76M warp instructions against
   0.94M on one core: ~7.6K extra per core (+88%), plus 2M extra stores. GPGPU-Sim runs 0.48M at every
   SM count.
4. **Why 50x here and 10.4x on GEMM.** Both start at ~5.3x on one core (the usual Vortex/GPGPU-Sim
   per-SM gap). GEMM does many FMAs per memory request and reuses data in L1, so it reaches Vortex's
   chip-wide request ceiling late and the gap only doubles. The stencil does ~1 FLOP per 8 loads and
   each core sees only ~16 work-groups with cold L1s (hit 85% -> 58%), so it hits the ceiling by 8
   cores; past that GPGPU-Sim keeps scaling and Vortex does not: 5.3 x (30 / 3.7) = 43x on this grid,
   50-52x on the larger ones.

## Caveats

- One small grid, one launch (start-up included). The larger grids in `stencil-full` give the same
  50-52x, so the ceiling holds there too.
- LSU 32 is a diagnostic, not a calibration: the A100 has 8 LD/ST units per processing block, as the
  profile says.
- Next step to pin the ceiling: split the 108 cores into sockets/clusters (fewer L2 input ports) and
  fix or work around the DRAM counter.

## Follow-up: where is the ceiling? (`stencil-diag3/`, 17 Dec)

Vortex only, class 1 (and 5 at 8 cores). Same grid, one launch.

| Change | 8 cores: cycles (load lat.) | 108 cores: cycles (load lat.) |
|---|---:|---:|
| base | 242,902 (83) | 259,784 (437) |
| L2 link delay 61 -> 0 cycles | 241,252 (45) | 256,437 (344) |
| DRAM channels 32 -> 64 | 242,896 (83) | 260,433 (438) |
| 4 cores per socket (shared L1, 1/4 the L2 ports) | 653,749 (103) | 268,988 (399) |
| 2 / 4 clusters | SimX hangs (issue timeout) | SimX hangs (issue timeout) |

- **DRAM is ruled out** (2x channels: no change). With the L2 results above, so are L2 banks, L2 MSHRs and
  the L2 link.
- **Load latency does not set the run time.** Removing the L2 link cuts load latency 45% at 8 cores and
  21% at 108, yet cycles move 1%. The 430-cycle loads are a symptom of warps waiting, not the cause.
- Sharing L1s (4 cores per socket) costs 2.7x at 8 cores but only 3.5% at 108: at 108 cores the
  memory path is not the limit at all.
- Multi-cluster configs deadlock in SimX at ccf811e1 (`cluster*-core0 issue timeout` after 200K
  cycles), so the cluster split could not be measured.
- What remains: the ~240-260K-cycle floor from 8 to 108 cores is insensitive to every memory-side
  resource tried and moves only with the LSU width (8 -> 32 lanes halves it). The next step would be a
  SimX cycle trace of one core at 108 cores (heavy: GBs of trace) to see what its warps wait on.

## Resolved by the commit trace (`../stencil-trace/`)

The ceiling is a hot spot on **one global address**: before each work-group batch every warp's start-up
code copies 4 launch-argument words into the same global variable. That is 28,224 stores at any core
count, serialized at one every ~8.4 cycles chip-wide = ~237K cycles, the 8-to-108-core floor. Details and
numbers in `../stencil-trace/README.md`. Not L2 capacity, banks, MSHRs, link or DRAM.

## Fixed (`../stencil-nostore/`)

Storing the arguments only when they differ (patched POCL `kernel_main.c`) takes 108 cores from 259,784
to 39,734 cycles: the gap falls from 42.6x to 6.5x and Vortex scales 21.6x from 1 to 108 cores.
