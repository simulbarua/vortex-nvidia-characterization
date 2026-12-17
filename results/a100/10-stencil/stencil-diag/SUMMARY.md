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
2. **The 430-630-cycle loads are queueing behind a chip-wide throughput ceiling that Vortex reaches at
   ~8 cores.** At 1 core the same loads take 35 cycles. The ceiling scales with the number of memory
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
