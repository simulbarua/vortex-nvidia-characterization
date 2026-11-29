# Profile-matched test: Vortex a100 profile vs GPGPU-Sim (21 Nov 2026)

Results of the A100 matched configuration (`gpus/a100`), one step per section. Each experiment's results are in
`results/a100/<experiment>/` (a README.md, then one folder per run with SUMMARY.md or FINDINGS.md, rows/CSV,
and `env/` with the scripts and configs as run); `results/README.md` lists them. Paths inside the older write-ups refer to
the pre-repo test layout (`ubench/` = `experiments/` and `bench/ubench/`, `configs/A100_VX1C` = `gpus/a100/gpgpusim`).

## Setup
- Vortex: upstream master `ccf811e1`, 64-bit (XLEN 64), toolchain v3.0.2 (`downloads/`, checksums in `downloads/vortex-toolchain-v3.0.2.sha256`).
- Profile: `vortex/profiles/a100_ocl.json` (local) = upstream `a100` with 1 core and tensor cores off
  (OpenCL does not use them; at `ccf811e1` SimX does not compile the A100 TCU path: `tcu_unit.cpp` calls
  `decode_descs` outside `VX_CFG_TCU_WGMMA_ENABLE`, from upstream commit eaea0c79 / #488).
- GPGPU-Sim: same build and OpenCL patch as vnc-env; config `configs/A100_VX1C` from `configs/make_a100_vx.sh`
  (SM80_A100 edited to the resolved Vortex values), latency knobs calibrated: l1 29, l2_rop 166, dram 36.
- Since 23 Nov 2026: 64 CTAs per SM (`-gpgpu_shader_cta 64`, patch `env/patches/gpgpu-sim/0002`, image
  `vnc-env:profile-test-cta64`). Results up to 22 Nov used 32 (`configs/A100_VX1C-cta32`, image
  `vnc-env:profile-test`); the limit did not bind in them except the 32-item resident-warp points.
- Extra stub: `clCreateImage` (upstream Gaussian host code now calls it).

## OpenCL on 64-bit SimX with the profile
All 7 smoke apps pass on Vortex (vecadd, bfs, hotspot, pathfinder, gaussian, nw, lud).

## Latency (cycles, one work-item pointer chase, (cycles(512) - cycles(256)) / 256)
Effective load-to-use latency of these chains on each simulator stack (the same kernel on both).

| Level | A100 reference (profile) | Vortex native chase (profile_check) | Vortex OpenCL `pchase` | GPGPU-Sim SM80_A100 latencies | GPGPU-Sim calibrated |
|---|---|---|---|---|---|
| L1 hit (64 KB, 1 warm pass) | 33 | 32.5 | 32.5 | 38.0 | 33.0 |
| L2 hit (4 MB, 1 warm pass) | 200 | 202.2 | 202.3 | 247.0 | 208.0 |
| DRAM (128 KB cold chain) | 290 | 292.5 | 291.3 | 484.1 | 291.2 |

The OpenCL device-pointer chase reproduces Vortex's native chase, so the same OpenCL kernel can
calibrate both simulators. The first OpenCL version (`ubench/chase`, array indices) measured
61 / 231 / 330 on Vortex and 54 on GPGPU-Sim L1: index arithmetic on the dependent path adds ALU
latency that differs between the simulators, so it is not a memory-latency test.

## Matched (nominal values)
Sizes and counts set to the same values; how each simulator uses them (issue, banking, queues) still differs.
Cores 1; 64 warps x 32 threads; 4 schedulers; ALU/FPU 2-cycle warp issue; L1 192 KB 6-way FIFO, 64 MSHRs;
shared memory 164 KB; up to 64 resident work-groups per core/SM (since 23 Nov); L2 40 MB 20-way 128 B lines FIFO, 64 banks, 32 MSHRs; 32 DRAM channels; 1410 MHz;
host copies land in L2 on both (CP_LLC_CLIENT / -gpgpu_perf_sim_memcpy); no launch latency.

## Not matched (known differences)
- L1 line: Vortex 64 B unsectored; GPGPU-Sim must keep 128 B lines of 32 B sectors (any unsectored L1
  asserts in gpu-cache.cc:1267 baseline_cache::fill on this Ampere path).
- L2 sector: Vortex 64 B, GPGPU-Sim 32 B.
- DRAM model (Ramulator2 HBM2 vs GPGPU-Sim's), DRAM bandwidth not calibrated yet.
- ISA/compiler (RISC-V via POCL vs PTX via clang/libclc -O2), scheduler policy (GPGPU-Sim `lrr`, its
  operand collectors and register banking), register file (GPGPU-Sim limits occupancy by registers),
  interconnect, coalescing, execution-unit widths and latencies, instruction cache (Vortex 16 KB 4-way,
  GPGPU-Sim 128 KB), shared-memory banks (16 vs 32), L2 bank vs sub-partition queueing.
- The 4 schedulers stand for Vortex's issue width 4; the issue models are not the same.
- Clocks: GPGPU-Sim core/L2 1,410 MHz and DRAM 1,512 MHz; Vortex Ramulator2 at its profile's 3,038 MT/s.
- Vortex virtual memory is on (profile default); GPGPU-Sim models no address translation. Tested off
  (`a100_ocl_novm`) from 22 Nov; see the DRAM section.

## Bandwidth (BabelStream kernels, 22 Nov 2026)
Full write-up, CSV, environment snapshot and raw logs: `results/a100/02-bandwidth/bandwidth-20261122/`
(results based on a variant of the BabelStream benchmark code). Effective bytes per core cycle (algorithm bytes / cycles one extra launch adds), one core:

| Array size | GPGPU-Sim copy / triad | Vortex copy / triad |
|---|---|---|
| 1 KiB (launch overhead) | 4.03 / 5.41 (~510-570 cycles per launch) | 0.32 / 0.47 (~6,430-6,530 cycles per launch) |
| 32 KiB (L1) | 16.26 / 14.54 | 2.57 / 3.61 |
| 1 MiB (L2) | 18.91 / 16.94 | 3.84 / 5.15 |
| 32 MiB (DRAM) | 14.84 / 10.95 | 3.78 / 4.96 |

GPGPU-Sim drops from L2 to DRAM; Vortex does not, so one Vortex core is limited before the memory
system. Cause found the same day (`results/a100/03-vortex-limits/limits-20261122/FINDINGS.md`): Vortex's OpenCL path runs
55 warp instructions per warp for triad (GPGPU-Sim 18), 19 of them loads/stores (3 needed), once per
work-group, through an 8-lane LSU. Both issue ~0.75 warp instructions per cycle. One-setting tests at
1 MiB: VM off 1.00x, 16 L1 banks 1.18x, 32 LSU lanes 2.14x; a diagnostic triad with 16 elements per
work-item reaches 24.4 B/cycle on Vortex (GPGPU-Sim 17.5).

## Resident warps (22 Nov 2026)
Full write-up: `results/a100/04-resident-warps/rwarp-20261122/SUMMARY.md`. Latency-bound kernel (each warp chases its own
chain of loads), 8 to 192 warps on one core, work-group 32 to 1024, `__local` 0 to 48 KB.
- Both keep 64 warps resident: the time steps exactly after 64 and 128 warps (GPGPU-Sim 1.00/2.00/3.00
  waves, Vortex the same steps).
- `__local` limit matches: floor(164 KB / bytes per work-group) on both (22 KB: 7, 32 KB: 5, 48 KB: 3).
- Differed: GPGPU-Sim (as the A100) held at most 32 work-groups per SM, Vortex has no such limit; with
  32-item work-groups GPGPU-Sim kept 32 warps (6 waves), Vortex 64 (3 waves). Matched on 23 Nov by raising
  GPGPU-Sim to 64 (`results/a100/04-resident-warps/rwarp-20261123-cta64/`): now 3 waves and 64 warps on both, other points unchanged.
- Still differs: GPGPU-Sim limits by registers, Vortex does not (not tested: our kernel uses 18-20 registers).
- Vortex `barrier(CLK_GLOBAL_MEM_FENCE)`: each fence drains, flushes and invalidates the L1 and holds
  its load/store block; about 600 extra cycles per warp (120k with 192 warps), GPGPU-Sim under 100
  (`results/a100/04-resident-warps/rwarp-20261122-barrier/`). Local-memory fences cost about a tenth of that.

## Rodinia baseline (24 Nov 2026)
Full write-up: `results/a100/05-rodinia/rodinia-baseline-20261123/SUMMARY.md` (CSV with all counters, sources as run,
raw logs). Rodinia 3.1 OpenCL kernels; host programs set to Rodinia's work-group sizes; 45 runs, all passed.

| App, input | Cycles Vortex / GPGPU-Sim | Warp instructions Vortex / GPGPU-Sim | IPC Vortex / GPGPU-Sim |
|---|---:|---:|---|
| BFS 4,096 / 65,536 nodes | 3.47 / 2.60 | 2.71 / 1.89 | 0.97, 0.94 / 1.25, 1.30 |
| NW 512 / 1,024 / 2,048 | 2.92 / 3.05 / 3.58 | 1.68 / 1.68 / 1.65 | 0.51-0.54 / 0.91-1.10 |
| Hotspot 256 / 512 (4 iterations) | 9.21 / 9.80 | 2.19 / 2.17 | 0.60, 0.57 / 2.53, 2.57 |
| Gaussian 64 / 128 | 7.12 / 5.13 | 4.13 / 3.10 | 1.15, 1.46 / 1.98, 2.42 |

- Vortex does 2.4-5.5x the per-thread loads and stores; `__local` accesses are identical on both, the
  extra traffic is elsewhere. Half of the load/store instructions in Hotspot's kernel binary address the
  stack, and `barrier()` is a function call on Vortex (static count; dynamic share not measured).
- Hotspot has the largest gap (IPC 0.57 vs 2.57 with 64 warps on both); cause not isolated.
- NW shows the register limit: GPGPU-Sim holds 42 work-groups (registers), Vortex up to 64.
- Gaussian's 2(n-1) launches make Vortex's launch overhead an estimated 22-50% of its cycles.
- All inputs fit in the 40 MB L2, so this baseline does not exercise DRAM.

## Where Vortex loses cycles in Hotspot and NW (24-25 Nov 2026)
Full write-up: `results/a100/06-vortex-knobs/rodinia-followup-20261124/FINDINGS.md` (one-setting tests, SimX trace
analysis, a work-group/barrier cost microbenchmark, a barrier-library diagnostic).
- Biggest single cause: POCL's Vortex `barrier()` is compiled `noinline optnone` (at -O0) in the
  shipped kernel library, so every barrier is a call and live values are spilled around it. With only
  that function optimised and inlinable (its inline asm kept `convergent`), Vortex is 1.90x faster
  on Hotspot 256 and 1.48x on NW 512: 19-22% fewer instructions, 44-47% fewer thread loads/stores.
  Gap to GPGPU-Sim: Hotspot 9.21x to 4.86x, NW 2.92x to 1.97x.
- Hotspot is then held back by narrow units: LSU 8 to 32 lanes plus SFU 1 to 4 blocks (CSR reads,
  split/join, barriers) plus ALU/FPU 32 lanes, together with the inlined barrier, gives 3.29x and leaves
  2.80x to GPGPU-Sim (1.76x instructions, IPC 1.59 vs 2.53). NW: 1.62x, leaving 1.80x.
- Each work-group costs Vortex about 590 cycles to start (256 items; GPGPU-Sim 49), about 10% of
  Hotspot 256. A barrier call costs 201 cycles with 256-item work-groups (105 inlined; GPGPU-Sim 8.5).
- NW is latency-bound on both simulators (GPGPU-Sim scoreboard 54% of scheduler slots); Hotspot is
  throughput-bound on GPGPU-Sim (63% issue) but latency-bound on Vortex (scheduler idle 59%).
- The baseline numbers above use the library as shipped. A second Vortex run of the whole baseline with
  the inlined barrier (`results/a100/05-rodinia/rodinia-baropt-20261125/SUMMARY.md`, 36 runs, all passed): cycles
  Vortex/GPGPU-Sim BFS 3.47 / 2.60 and Gaussian 7.12 / 5.13 (unchanged, no barriers), NW 1.97 / 2.20 /
  2.62 (was 2.92 / 3.05 / 3.58), Hotspot 4.86 / 5.00 (was 9.21 / 9.80). `__local` traffic is unchanged;
  L1 requests drop about 62% in NW and Hotspot, Hotspot's L2 requests 70%.

## DRAM (25-26 Nov 2026)
Full write-ups: `results/a100/07-dram/dram-bw-20261125/SUMMARY.md` (bandwidth, counters) and
`results/a100/07-dram/rodinia-dram-20261125/SUMMARY.md` (Rodinia inputs above 40 MB).
- One core streams 32 MiB arrays (diagnostic triad, 16 elements per work-item) at 11.93 B/cycle on
  GPGPU-Sim and 4.32 on Vortex. Both move the same DRAM bytes, use 0.4-1.1% of the DRAM bandwidth, and
  see short DRAM queues; peak bandwidth (1,555 / 1,548 GB/s) and unloaded latency (291 / 291) already
  match. **GPGPU-Sim's DRAM model is left unchanged**: one core cannot load DRAM enough to calibrate its
  bandwidth further (that needs a multi-core slice).
- Vortex's loss is address translation, not DRAM: TLB hit rate under 10% and 575k page walks per launch
  for this kernel (its 2 MiB stride most likely maps the pages into the same TLB sets). With virtual
  memory off (`a100_ocl_novm`) Vortex streams 27.06 B/cycle, 2.27x GPGPU-Sim. BabelStream triad
  (contiguous) keeps a 97% TLB hit rate and stays at 4.95 B/cycle, held by the core.
- Rodinia, cycles Vortex / GPGPU-Sim: NW 3,072 4.24 shipped, 3.21 inlined barrier, 2.64 inlined with VM
  off (L2-sized n2048: 3.58 / 2.62); BFS 2M nodes 2.99, 1.77 with VM off (g65536: 2.60); Hotspot 2048
  9.18 shipped, 4.85 inlined, but it barely reads DRAM (GPGPU-Sim no reads, Vortex about 1,800 requests
  in the whole run; 50 MB, one array per launch rewritten), so it is not a DRAM test. VM costs Vortex 1.21x on NW and 1.69x on BFS at these sizes.
- GPGPU-Sim does not model address translation, so Vortex with VM off is the like-for-like setting;
  VM on is the setting for judging Vortex as a design (a real A100 translates). Both are reported;
  `results/a100/REPORT.md` section 8 discusses when to use which.
- Since 25 Nov runs also go on a second host (a Mac running the same image through Colima + Rosetta),
  cycle-identical to the build server on six check runs (`results/a100/checks/mac-verify-20261125`).

## Sensitivity sweep (26 Nov 2026)
Full write-up: `results/a100/08-sweep/sweep-20261126/SUMMARY.md` (all tables, CSV, per-setting GPGPU-Sim configs).
One setting at a time from the matched configuration: 20 settings on both simulators (L1/L2/DRAM
latency, L1/L2 size, L1/L2 MSHRs, warps, DRAM channels), 14 Vortex-only, 1 GPGPU-Sim-only. Points:
NW 512/1024, Hotspot 256, BFS 65536, Gaussian 64, triad 1 MiB, and for DRAM-side settings triad_n
32 MiB (Vortex VM off). 421 runs, all passed. Base runs reproduce the baseline to the cycle.
- The pointer chase confirms each latency setting moves the same level by nearly the same amount on
  both (L2 ±100 cycles: ±93 on Vortex, ±97 on GPGPU-Sim).
- L2 latency is the shared knob with the biggest effect on NW (±100 cycles: about ±20% on both). L2 4 MB
  slows NW 1024 on both (1.11 / 1.16). L2 MSHRs, DRAM latency and channels do nothing at L2-sized points.
- GPGPU-Sim BFS and triad are latency- and MSHR-bound (16 L1 MSHRs: 2.90x / 3.84x; 16 warps: 2.44x /
  2.17x; L2 +100: 1.41x / 1.53x). Vortex barely moves on those and instead follows LSU width (32 lanes:
  0.64x / 0.47x), issue width and L1 banks (16 warps does slow Vortex BFS 1.29x). On the VM-on DRAM
  stream 32 LSU lanes are slower (2.69 vs 4.32 B/cycle).
- **L1 MSHRs are not matched**: SimX's `DCACHE_MSHR_SIZE` is per bank, so Vortex has 256 outstanding
  L1 misses against GPGPU-Sim's 64. At the DRAM point, with 64 total on both, Vortex streams 9.08
  B/cycle and GPGPU-Sim 11.93. Vortex's VM-off 27.06 comes mostly from the 4x MSHRs. A future comparison
  should match the total (`results/a100/REPORT.md` section 8).
- Vortex Hotspot gets faster with fewer warps (0.75-0.78) and a larger L1 (0.76) and slower with a
  smaller L1 (1.22). GPGPU-Sim Hotspot ignores both. The likely cause is barrier-spill stack traffic
  thrashing Vortex's L1 (inferred).
- GPGPU-Sim NW and BFS slow 1.34-1.43x with a 96 KB L1; Vortex by 4% or less.
- Rerun of the Vortex NW and Hotspot points with the inlined barrier library
  (`results/a100/08-sweep/sweep-20261126-baropt/SUMMARY.md`, 99 runs, all passed): the Hotspot oddities go away
  (32 warps 0.75 -> 1.05, 384 KB L1 0.76 -> 0.99, 96 KB L1 1.22 -> 1.05), supporting the spill-traffic
  explanation (inferred; stack traffic was not counted in these runs). NW's L2-latency sensitivity drops
  to about ±13%. Issue (and fetch) width 2 costs 18-32% (10-36% shipped), SFU 4 helps
  only 5-12%, and 32 LSU lanes still give Hotspot 0.73.

## Not done yet
Scope kept small (26 Nov): no multi-core slice, no DRAM-sized Hotspot, L2 left at 208 vs 202 (3%).
The three modelling choices (barrier library, VM on/off, L1 MSHR total) are run both ways and discussed in
`results/a100/REPORT.md` section 8.
(Done 27 Nov: final write-up `results/a100/REPORT.md`; the move into this repo, checked in `results/a100/checks/repo-verify-20261127`.)
