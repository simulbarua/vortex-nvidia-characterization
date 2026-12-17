# 10-stencil commit trace: what caps Vortex at 8+ cores (17 Dec 2026)

SimX with `experiments/10-stencil/trace/simx-commit-trace.patch` (one line per committed warp instruction:
commit cycle, core, warp, PC, unit, cycle it entered the instruction buffer, cycle it issued, disassembly).
128x128x16 grid, one launch, `a100_full_novm` at 108 cores (`c108`) and `NUM_CORES=8` (`c8`). Cycle
counts match the untraced runs (259,784 and 242,902). Raw traces (20 MB and 12 MB gzipped) are not in
git; `traces.sha256` identifies them. Rerun: `experiments/10-stencil/trace/run-trace <dir>`, then
`analyse.py <dir>/c108.trace.gz 0 8000022c,80000230,80000234,80000238`.

Files: `c8-core0.txt`, `c108-core0.txt` (core 0 timeline, where its warps wait, chip-wide count of the
argument-copy stores), `c108-core0-warp0-excerpt.txt` (warp 0 of core 0 around the stall), `*-run.txt`.

## Finding

Before every work-group batch, each warp runs a short start-up routine (PC 0x8000020c-0x8000023c, in the
kernel binary's entry code) that loads 4 words of the launch-argument block (address in `mscratch`) and
**stores them into one global variable**: `SW` to `[x11]`, `[x11+4]`, `[x11+8]`, `[x11+12]`, with `x11` a
fixed PC-relative address. All 32 threads of every warp on every core write the same 16 bytes.

- The stores are made per batch, not per core, so the chip-wide count is fixed by the grid:
  **28,224 stores (7,056 warp batches x 4) at both 8 and 108 cores.**
- They complete one every **8.2-8.5 cycles** chip-wide over the whole run (8 cores: 40K-273K;
  108 cores: 46K-285K), i.e. they are serialized on one address: 28,224 x 8.4 = ~237K cycles, the
  ~243-260K floor seen at 8, 27 and 108 cores. With 8 LSU lanes a 32-thread store is 4 requests, so
  ~2 cycles per request at the one L2 bank that holds the line (L1 is write-through).
- At 108 cores each store takes 1,897 cycles median (p90 6,271, max 14,484) from issue to commit, against
  109 at 8 cores, and the core's other loads queue behind them. Core 0 commits 5,239 instructions in its
  first 13K cycles, then 60-350 per 13K cycles for ~200K cycles, then 5,150 in the last 13K when its
  stores drain. 33% of its warp time is LSU instructions averaging 1,762 cycles; most of the rest is
  ALU instructions waiting on them.
- At 1 core the same 28,224 stores fit easily in the 968K-cycle run, so the floor never shows.

This explains every earlier result: more L2 banks, L2 MSHRs, DRAM channels or no L2 link delay don't
help (one hot line, one bank); 32 LSU lanes halve the time (1 request per store instead of 4); the
floor is the same at 8, 27 and 108 cores; and GEMM, with far more work per batch, hides it (10.4x).
An A100 passes kernel arguments in a constant bank and does no such stores, and GPGPU-Sim models none,
so this floor is a Vortex software-stack cost (POCL kernel entry on SimX), not an A100 property.
