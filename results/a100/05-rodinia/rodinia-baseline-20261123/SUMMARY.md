# Rodinia baseline: Vortex a100_ocl vs GPGPU-Sim A100_VX1C (23-24 Nov 2026)

Run 2026-11-24 07:52 to 09:32 UTC on the build server (4 vCPU), image `vnc-env:profile-test-cta64`
(GPGPU-Sim with 64 work-groups per SM, matching Vortex). One core / one SM on both.
All 45 runs passed the host programs' own output checks: 9 points x (4 Vortex runs, one per
counter group, + 1 GPGPU-Sim run). The four Vortex runs of each point agree on cycles and
instructions exactly. Per-point table with every counter: `results.csv`. Sources, scripts, configs and
versions: `env/`. Raw logs: `raw/` (on the server; `raw-logs.tar.gz` holds the `sim.log`/`time.log` files).

## Workloads
Kernels are the Rodinia 3.1 OpenCL kernels (Vortex's `tests/opencl` copies, checked line by line:
identical apart from formatting). The host programs are Vortex's rewrites, with these changes so both
simulators run the Rodinia configuration (`env/rodinia-src.tar.gz`):

| App | Inputs | Host changes |
|---|---|---|
| BFS | 4,096 nodes (proposal size, Vortex's graph file), 65,536 nodes (Rodinia's standard size) | work-group 256 as in Rodinia (Vortex test used 16); 65,536-node graph from our re-implementation of Rodinia's graphgen (`env/graphgen.py`, seed 214, 2-4 random edges per node both ways, average degree 6.0) |
| NW | 512, 1,024, 2,048 (proposal size), penalty 10 | `__local` tiles made static arrays in the kernel (GPGPU-Sim's OpenCL path cannot pass `__local` kernel arguments); work-group 16 as in Rodinia |
| Hotspot | 256 x 256 and 512 x 512, 4 iterations, pyramid 2 (2 launches) | none; block 16 x 16 as in Rodinia; input from a fixed seed, same on both |
| Gaussian | 64 x 64 and 128 x 128 (2(n-1) launches) | explicit work-groups 512 (Fan1) and 4 x 4 (Fan2), Rodinia's CUDA defaults (Rodinia's OpenCL leaves them to the runtime; Vortex's test used 1 and 1 x 1) |

Sizes came from a timing pass (`../rodinia-timing/`) against the proposal budget of 30 min per run
(1 h maximum). Gaussian 256 would take about 50 min per Vortex run and was left out. The largest
point, NW 2,048, took 35 min on Vortex and 36 min on GPGPU-Sim.

## Main results

| App, input | Vortex cycles | GPGPU-Sim cycles | Cycles VX/GS | Warp instr. VX/GS | IPC (warp instr./cycle) VX / GS | Avg resident warps VX / GS | Launches |
|---|---:|---:|---:|---:|---:|---:|---:|
| BFS 4,096 | 364,246 | 104,888 | 3.47 | 2.71 | 0.97 / 1.25 | 58.3 / 47.0 | 16 |
| BFS 65,536 | 4,344,830 | 1,672,126 | 2.60 | 1.89 | 0.94 / 1.30 | 63.4 / 49.1 | 20 |
| NW 512 | 3,956,348 | 1,355,580 | 2.92 | 1.68 | 0.53 / 0.91 | 16.6 / 19.0 | 63 |
| NW 1,024 | 15,320,919 | 5,017,218 | 3.05 | 1.68 | 0.54 / 0.99 | 36.0 / 30.7 | 127 |
| NW 2,048 | 64,576,194 | 18,029,588 | 3.58 | 1.65 | 0.51 / 1.10 | 48.4 / 36.2 | 255 |
| Hotspot 256 | 5,475,917 | 594,577 | 9.21 | 2.19 | 0.60 / 2.53 | 63.9 / 62.1 | 2 |
| Hotspot 512 | 22,061,909 | 2,251,698 | 9.80 | 2.17 | 0.57 / 2.57 | 64.0 / 62.4 | 2 |
| Gaussian 64 | 1,625,966 | 228,349 | 7.12 | 4.13 | 1.15 / 1.98 | 48.7 / 49.9 | 126 |
| Gaussian 128 | 7,395,467 | 1,441,758 | 5.13 | 3.10 | 1.46 / 2.42 | 57.2 / 59.1 | 254 |

Warp instructions: Vortex `instrs`, GPGPU-Sim `gpgpu_n_tot_w_icount`. Resident warps: Vortex
scheduler occupancy, GPGPU-Sim `gpu_tot_occupancy` x 64; both are averages over the whole run.

**Short reading.** Vortex takes 2.6x to 9.8x the cycles of GPGPU-Sim on the same kernels. Two things
add up to that: Vortex executes 1.65x to 4.1x the warp instructions, and it completes fewer of them
per cycle (0.5-1.5 against 0.9-2.6). Hotspot has the largest gap (about 9.5x), with the lowest Vortex
IPC against the highest GPGPU-Sim IPC.

## Observations
1. **Extra memory operations on Vortex.** Per-thread loads and stores (Vortex core counters; GPGPU-Sim
   global + shared + kernel-argument instructions):

   | App, input | Vortex | GPGPU-Sim | Ratio | Outside `__local`: Vortex / GPGPU-Sim |
   |---|---:|---:|---:|---|
   | BFS 65,536 | 27.5M | 6.3M | 4.35 | (no `__local`) |
   | NW 2,048 | 96.0M | 40.8M | 2.35 | 66.1M / 10.9M |
   | Hotspot 512 | 93.5M | 26.7M | 3.51 | 81.0M / 14.2M (2.4M global + 11.8M argument reads) |
   | Gaussian 128 | 46.9M | 8.6M | 5.48 | (no `__local`) |

   `__local` accesses match exactly (Vortex `lmem reqs` = GPGPU-Sim `gpgpu_n_shmem_insn`: 29,900,800 for
   NW 2,048, 12,437,792 for Hotspot 512), which also confirms both ran the same kernel work. The
   difference is in other memory traffic. Static check of the kernel binaries Vortex runs
   (`env/disasm/`): in Hotspot's kernel 35 of its 71 load/store instructions address the stack (`sp`),
   in NW's first kernel 42 of 134. `barrier()` is a function call on Vortex (it saves and restores its
   own frame), so values live across a barrier are saved and reloaded around it. This matches the
   bandwidth limit study (`../../03-vortex-limits/limits-20261122/FINDINGS.md`: kernel setup and stack traffic per
   work-group). We counted these instructions statically only; how many of the extra dynamic
   operations are stack traffic was not measured.
2. **Hotspot is the outlier.** Both simulators keep 64 warps resident, yet Vortex reaches IPC 0.57
   (GPGPU-Sim 2.57). Vortex counters: scheduler idle 60% of cycles, scoreboard (waiting on a result)
   stalls 86%, L1 bank stalls in 30% of cycles (6.7M), `__local` bank stalls 0.53M (GPGPU-Sim reports no
   shared-memory bank conflicts here). Hotspot's kernel has three `barrier(CLK_LOCAL_MEM_FENCE)` calls (one
   after loading, two per pyramid step); on Vortex a local fence costs about a tenth of a global one (`../../04-resident-warps/rwarp-20261122-barrier/`), but
   that was not measured for Hotspot itself. The cause of the gap is not isolated.
3. **NW: the register limit now shows.** GPGPU-Sim holds at most 42 NW work-groups per SM, limited by
   registers (printed: `CTA/core = 42, limited by: regs`); NW's work-groups are 16 items, one warp each.
   Vortex has no register limit and keeps up to 64. At 1,024 and 2,048 Vortex averages 36-48 resident
   warps, GPGPU-Sim 31-36. This is the difference the resident-warp test predicted but could not
   trigger. Both simulators see `__local` bank conflicts of similar size in NW (Vortex 6.46M bank stalls,
   GPGPU-Sim 6.88M bank conflicts at 2,048). Half of each warp's 32 lanes are unused on both (16-item
   work-groups; Vortex averages 12.8 active threads per warp).
4. **Launch overhead matters for Gaussian.** Gaussian launches 2(n-1) small kernels. With the per-launch
   overhead measured in the bandwidth test (Vortex about 6,500 cycles, GPGPU-Sim about 540), launches
   would be roughly 50% of Vortex's cycles at 64 and 22% at 128 (GPGPU-Sim 30% and 10%). Without them the
   ratio would be about 5.0x and 4.4x instead of 7.1x and 5.1x. This is an estimate: the overhead was
   measured with a different kernel. For NW (63-255 launches) it is 3-10% on Vortex; for BFS 65,536 and
   Hotspot it is negligible.
5. **DRAM is barely used by these inputs.** All inputs fit in the 40 MB L2, and host copies are placed in
   L2 on both simulators. GPGPU-Sim reports no L2 misses except in Hotspot (8,192 and 32,768; not
   traced). So this baseline measures the cores, L1 and L2, not the DRAM model. To exercise DRAM,
   inputs above 40 MB are needed (for example NW 4,096 or BFS with about 1M nodes), at several times
   the run time.
6. **Vortex virtual memory is busy in NW.** NW's TLB hit rate on Vortex is 53-71%, with 803k page-table
   walks at 2,048 (other apps 84-100%). The bandwidth test found VM off made no difference for streaming
   kernels; for NW it was not tested.

## Not comparable or not used
- L1 hit rates: Vortex has 64 B unsectored lines and counts per-bank requests; GPGPU-Sim has 128 B lines of
  32 B sectors and counts sector accesses. Both are in `results.csv` but are not compared here.
- Vortex counter group 7 `memory: reqs` (we read it as DRAM requests) is not used: it reports 31 for both
  Hotspot sizes while the L2 read misses grow from 15,689 to 52,625, so it does not count what we expected.
- GPGPU-Sim `gpgpu_n_tot_thrd_icount` is warp instructions x 32 (it counts inactive lanes too); the active
  thread count is `gpu_tot_sim_insn`.

## Files
- `results.csv`: one row per simulator and point, all parsed counters (`env/rodinia-table.py` builds it).
- `env/`: `rodinia-baseline` (driver), `rodinia-one` (one run), `jobs.txt`, `VERSIONS`, `a100_ocl.json`,
  `gpgpusim.config`, `make_a100_vx.sh`, `rodinia-src.tar.gz` (apps as run, graphs excluded),
  `graphgen.py`, `graphs.sha256`, `disasm/` (Vortex kernel disassembly of Hotspot and NW).
- `raw/` (server) / `raw-logs.tar.gz`: every run's `sim.log` and `time.log`.
