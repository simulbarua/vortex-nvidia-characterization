# Vortex vs an A100 model in GPGPU-Sim: one-core characterization (CMPE214, Nov 2026)

## Summary

We ran the same OpenCL programs on two simulated GPUs configured to the same A100 values for one core
or SM: **Vortex** (an open-source RISC-V GPU, simulated by SimX) and **GPGPU-Sim's A100 model**.

- **The match holds where it was tested.** After calibration both simulators measure the same L1, L2
  and DRAM latencies (within 3%), keep the same 64 warps resident, apply the same shared-memory limit and
  respond the same way to latency changes.
- **Vortex is 2.6-9.8x slower** on four Rodinia applications (BFS, NW, Hotspot, Gaussian).
- **A large part of that gap is one piece of software.** The OpenCL runtime's `barrier()` is shipped as
  an unoptimised function call; inlining it makes Vortex 1.90x faster on Hotspot (gap 9.2x -> 4.9x) and
  1.48x on NW (2.9x -> 2.0x).
- **The rest is mostly the core's narrow units and fixed costs**: an 8-lane load/store unit, about 590
  cycles to start each work-group (GPGPU-Sim 49), and costly barriers and fences.
- **On large inputs Vortex loses to address translation, not to DRAM.** The two DRAM models agree;
  Vortex's TLBs miss on strided access, and turning virtual memory off makes it 1.2-6.3x faster there.
- **Improving Vortex**, in order of measured effect: fix the barrier in the runtime library, shorten the
  per-work-group start-up code, widen the load/store unit to 32 lanes, use 8 L1 banks, keep the issue
  width at 4 or more, and keep 64 L1 MSHRs per bank (section 7).

## 1. Goal and approach

**Question.** How does Vortex compare with an NVIDIA A100 when both have the same hardware resources,
where does Vortex lose cycles, and what would make it faster?

**Approach.**
1. Configure both simulators to the same A100 values for one core/SM (section 3).
2. Check the match with microbenchmarks whose answer is known in advance: latency, bandwidth, occupancy
   (sections 4 and 5, experiments 01-04).
3. Compare real kernels (Rodinia) and find where Vortex loses cycles (experiments 05-07).
4. Change one hardware setting at a time on both simulators to see what limits each machine
   (experiment 08, the sensitivity sweep), and turn the Vortex results into design changes (section 7).

Using the same OpenCL source on both sides keeps the work the same; what differs is the ISA, the
compiler, the runtime and the microarchitecture, which is what we want to compare.

## 2. Setup

| Part | Vortex side | GPGPU-Sim side |
|---|---|---|
| Simulator | SimX, cycle-level C++ model of Vortex, upstream `ccf811e1`, 64-bit (RV64) | GPGPU-Sim, Accel-Sim `dev` branch `91880c53`, execution-driven (no traces, no NVIDIA GPU) |
| GPU model | Vortex's own `a100` hardware profile, cut to one core, tensor cores off (`a100_ocl`) | `SM80_A100` tested config, edited to the Vortex values (`gpus/a100/gpgpusim/`) |
| OpenCL path | POCL compiles the kernel to RISC-V; Vortex's POCL runtime | clang 14 + libclc compile the kernel to PTX (`-O2`); CUDA 11.8 `ptxas` for resource usage |
| Memory model | Ramulator2, HBM2 | GPGPU-Sim's own DRAM model |
| Changes made | none to the timing model; profile overlays only | patches only to make OpenCL link and run (README, "Fixes built into the image") |

- Everything runs in one Docker image built from `env/` with pinned versions (README, "What is pinned").
  Runs were made on an x86_64 server and an Apple Silicon Mac (emulated); both give the same cycle
  counts (`results/a100/checks/`).
- **Cycles are core cycles** (1,410 MHz) on both. Each experiment driver records the scripts, profile,
  config and versions of a run in its `env/` folder.
- **Why one core:** GPGPU-Sim's run time grows with the number of SMs, and one core is enough to compare
  the core and its memory path. DRAM bandwidth is therefore never loaded (section 9).

## 3. The matched configuration

`tools/make-matched-config` reads every resolved Vortex setting and writes them into GPGPU-Sim's A100
config. The same tool works for the other NVIDIA GPUs Vortex has a profile for (README, "Compare another
NVIDIA GPU").

**Set to the same value on both:**

| Parameter | Vortex `a100_ocl` | GPGPU-Sim (edited `SM80_A100`) |
|---|---|---|
| Cores / SMs | 1 | 1 cluster x 1 core |
| Threads | 64 warps x 32 threads | `shader_core_pipeline 2048:32` |
| Issue | issue width 4 | 4 schedulers |
| Resident work-groups | up to 64 (one per free warp) | `shader_cta 64` (patch 0002 raises GPGPU-Sim's cap from 32) |
| L1 data cache | 192 KB, 6-way, FIFO, 4 banks, 64 MSHRs (per bank) | 192 KB (256 sets x 128 B x 6 ways), FIFO, 4 banks, 64 MSHRs (total) |
| Shared memory | 164 KB | `shmem_size 167936` |
| L2 | 40 MB, 20-way, FIFO, 128 B lines, 64 banks, 32 MSHRs per bank | 40 MB (64 slices x 256 sets x 128 B x 20 ways), FIFO, 32 MSHRs per slice |
| DRAM | 32 channels, HBM2, 1,555 GB/s peak | 32 memory channels, 1,548 GB/s peak |
| Core clock | 1,410 MHz | 1,410 MHz (core, interconnect, L2) |
| Host-to-device copies | land in the L2 | land in the L2 (`perf_sim_memcpy`) |
| Launch overhead | none modelled | `kernel_launch_latency 0`, `TB_launch_latency 0` |

**Calibrated** (set so that both measure the same, experiment 01): GPGPU-Sim's `l1_latency` 29,
`l2_rop_latency` 166 and `dram_latency` 36 (the shipped A100 config has 34 / 200 / 190). The A100's
published latencies (33 / 200 / 290 cycles) are already in Vortex's profile.

**Not matched** (each simulator keeps its own model):
- **Cache organisation.** Vortex's L1 has 64 B unsectored lines; GPGPU-Sim's must keep 128 B lines of
  32 B sectors (its Ampere path asserts otherwise). L2 sectors: 64 B vs 32 B.
- **L1 MSHRs.** SimX's setting is per bank, so Vortex has 4 x 64 = 256 outstanding L1 misses against
  GPGPU-Sim's 64 (found by the sweep; section 8).
- **Core.** GPGPU-Sim keeps its scheduler policy (`lrr`), operand collectors and register-file banking,
  and limits occupancy by registers; Vortex does not limit by registers. Execution-unit widths and
  latencies, coalescing, the instruction cache (16 KB vs 128 KB) and shared-memory banks (16 vs 32)
  differ.
- **Memory system.** Interconnect, L2 queueing, DRAM controller and timing (GPGPU-Sim's DRAM runs on its
  own 1,512 MHz clock).
- **Address translation.** Vortex has TLBs and page walks (virtual memory is on in its profile);
  GPGPU-Sim models none (section 8).
- **Software.** RISC-V from POCL vs PTX from clang/libclc, so instruction counts are not comparable
  one-to-one.

The microbenchmarks (experiments 01-04) check what these remaining differences do.

## 4. Experiments

| # | Experiment | Question | Programs | Expected if the match is good |
|---|---|---|---|---|
| 01 | Latency | Do both see the same load-to-use latency per level? | pointer chase, one work-item | equal after calibration |
| 02 | Bandwidth | How fast does one core stream from L1, L2 and DRAM? | BabelStream copy/mul/add/triad, 1 KiB to 32 MiB | similar rates, dropping from L2 to DRAM |
| 03 | Vortex limits | What limits Vortex's streaming? | triad with one setting changed, counters | (diagnostic) |
| 04 | Resident warps | Same occupancy and occupancy limits? | each warp chases its own chain, 8-192 warps | the same steps at the same warp counts |
| 05 | Rodinia | How far apart on real kernels, and why? | BFS, NW, Hotspot, Gaussian, L2-sized inputs | a gap from ISA, runtime and core, explained by counters |
| 06 | Vortex knobs | Software or hardware cause? | Hotspot, NW with one Vortex setting changed | (diagnostic) |
| 07 | DRAM | Do the DRAM models agree; what happens above the L2? | streaming at 32 MiB; NW, BFS, Hotspot above 40 MB | same DRAM traffic and rate |
| 08 | Sweep | What limits each machine? | 34 settings x Rodinia and streaming points, 421 runs + 99 reruns | both respond alike to the shared settings |

Measurement rules: per-launch numbers subtract a run with one launch from a run with two (or four), so
start-up costs cancel; bandwidths are algorithm bytes over those cycles (effective rates). Every
published run passed its own result check. How to run each step: `experiments/<step>/README.md`.

## 5. Results and findings

### 5.1 Latency: the calibration holds (01)
| Level | A100 reference | Vortex | GPGPU-Sim (A100 config as shipped) | GPGPU-Sim calibrated |
|---|---:|---:|---:|---:|
| L1 hit | 33 | 32.5 | 38.0 | 33.0 |
| L2 hit | 200 | 202.3 | 247.0 | 208.0 |
| DRAM | 290 | 291.3 | 484.1 | 291.2 |

As expected after calibration, all three levels agree within 3% (the L2 is 6 cycles high; left as is).
The OpenCL chase also reproduces Vortex's own native chase, so the same kernel can calibrate both.

### 5.2 Bandwidth: one Vortex core is limited before its memory system (02, 03)
Bytes per cycle, triad (all four kernels in `results/a100/02-bandwidth/`):

| Size | GPGPU-Sim | Vortex |
|---|---:|---:|
| 32 KiB (L1) | 14.54 | 3.61 |
| 1 MiB (L2) | 16.94 | 5.15 |
| 32 MiB (DRAM) | 10.95 | 4.96 |

Expected: similar rates, dropping at DRAM. GPGPU-Sim does that; Vortex is 2.2-4.0x slower on triad and
does not drop at DRAM, so its limit is inside the core. The limits study (03) found why: Vortex's OpenCL
code runs 55 warp instructions per warp for triad, 19 of them loads/stores (GPGPU-Sim 18 and 3). The
extra work is set-up paid once per work-group, through an 8-lane load/store unit; both simulators issue
about 0.75 warp instructions per cycle, so the instruction count sets the gap. With 16 elements per
work-item, which spreads that set-up cost, Vortex streams 24.4 B/cycle, above GPGPU-Sim's 17.5. With
32 load/store lanes it is 2.14x faster.

### 5.3 Occupancy matches (04)
As expected, both keep 64 warps resident (time steps at 64 and 128 warps) and limit work-groups by shared
memory the same way (floor(164 KB / bytes per work-group)). One difference was found and fixed:
GPGPU-Sim held at most 32 work-groups per SM, so its limit was raised to 64. Still different: GPGPU-Sim
also limits by registers (NW in 5.4). A barrier with a global-memory fence costs Vortex 210-620 extra
cycles per warp (8 to 192 warps), because each fence drains, flushes and invalidates the L1; GPGPU-Sim
under 100.

### 5.4 Rodinia: Vortex is 2.6-9.8x slower (05)
Cycles, Vortex / GPGPU-Sim, inputs that fit in the 40 MB L2:

| App, inputs | POCL library as shipped | `barrier()` inlined |
|---|---:|---:|
| BFS 4,096 / 65,536 nodes | 3.47 / 2.60 | same (no barriers) |
| Gaussian 64 / 128 | 7.12 / 5.13 | same (no barriers) |
| NW 512 / 1,024 / 2,048 | 2.92 / 3.05 / 3.58 | 1.97 / 2.20 / 2.62 |
| Hotspot 256 / 512 | 9.21 / 9.80 | 4.86 / 5.00 |

- Vortex runs 1.65-4.13x the warp instructions (RISC-V vs PTX) and 2.35-6.69x the per-thread loads and
  stores. Shared-memory (`__local`) accesses are identical on both, so the extra memory operations are
  elsewhere: half of the load/store instructions in Hotspot's kernel binary address the stack.
- Hotspot has the largest gap: Vortex IPC 0.57-0.60 against GPGPU-Sim's 2.53-2.57 with 64 warps on both.
- NW shows the register limit: GPGPU-Sim holds 42 work-groups, Vortex up to 64.
- Gaussian launches 2(n-1) kernels; launch cost is an estimated 22-50% of Vortex's cycles.

### 5.5 Where Vortex loses the cycles (06)
| Cause | Kind | Evidence |
|---|---|---|
| POCL's `barrier()` compiled `noinline optnone`: every barrier is a call, live values are spilled around it | software | inlining it: Hotspot 1.90x, NW 1.48x faster; 19-22% fewer instructions, 44-47% fewer loads/stores |
| Per-work-group start-up code | software | about 590 extra cycles per 256-item work-group (GPGPU-Sim 49), about 10% of Hotspot |
| 8-lane load/store unit | hardware | 32 lanes: triad 0.47x, BFS 0.64x, Hotspot 0.73-0.76x cycles |
| Barrier cost | software + hardware | 201 cycles per barrier (105 inlined; GPGPU-Sim 8.5) |
| Address translation on strided access | hardware | experiment 07 |

With the inlined barrier plus a wider core (32 LSU lanes, 4 SFU blocks, 32 ALU/FPU lanes) Hotspot is
3.29x and NW 1.62x faster than the shipped baseline, leaving 2.80x and 1.80x to GPGPU-Sim. The two
machines also stall differently: NW is latency-bound on both; Hotspot is throughput-bound on GPGPU-Sim
(issuing 63% of the time) but latency-bound on Vortex (scheduler idle 59%).

### 5.6 DRAM: the models agree; Vortex's TLB does not keep up (07)
- Streaming 32 MiB arrays (16 elements per work-item): GPGPU-Sim 11.93 B/cycle, Vortex 4.32. Both move
  the same DRAM bytes at 0.4-1.1% of peak, and unloaded latency (291 / 291) and peak bandwidth
  (1,555 / 1,548 GB/s) already match, so **GPGPU-Sim's DRAM model was left unchanged**.
- Vortex's loss is translation: its TLB hit rate is under 10% with 575k page walks per launch on this
  2 MiB-stride stream. With virtual memory off it streams 27.06 B/cycle, 6.3x faster and 2.27x GPGPU-Sim.
- Rodinia above the L2, cycles Vortex / GPGPU-Sim: NW 3,072 4.24 (shipped), 3.21 (inlined), 2.64
  (inlined, VM off); BFS 2M nodes 2.99, 1.77 with VM off. Virtual memory costs Vortex 1.21x on NW and
  1.69x on BFS. Hotspot 2,048 barely reads DRAM on either simulator, so it is not a DRAM test.

## 6. The sensitivity sweep

**What it is.** Starting from the matched configuration, one setting is changed at a time and seven
points are rerun: NW 512 and 1,024, Hotspot 256, BFS 65,536, Gaussian 64, triad 1 MiB, and for
memory-side settings a 32 MiB stream (Vortex with VM off). 20 settings exist on both simulators, 14 only
on Vortex, 1 only on GPGPU-Sim; 421 runs, all passed. The Vortex NW and Hotspot points were rerun with the
inlined barrier (99 runs). Each number below is cycles relative to that simulator's own base run
(below 1 = faster). All settings and values: `gpus/a100/sweep-knobs.txt`.

**Both simulators.**
- **Latency settings act alike**: the pointer chase moves by the same amount on both (L2 ±100 cycles:
  ±93 on Vortex, ±97 on GPGPU-Sim). L2 latency moves NW by about ±20% on both, the main shared
  sensitivity (about ±13% on Vortex with the inlined barrier).
- **The machines are limited by different things.** GPGPU-Sim's BFS and triad depend on latency hiding:
  16 L1 MSHRs make them 2.90x / 3.84x slower, 16 warps 2.44x / 2.17x, L2 +100 cycles 1.41x / 1.53x.
  Vortex barely moves on MSHRs and L2 latency there (at most 1.04x; 16 warps does slow its BFS 1.29x).
  Vortex is limited by its core instead.
- GPGPU-Sim's NW and BFS slow 1.34-1.43x with a 96 KB L1; Vortex by 4% or less.

**Vortex settings.** Cycles relative to the a100 profile. Triad, BFS and Gaussian: shipped library.
Hotspot: shipped / inlined. NW: 512, 1,024 shipped / 512, 1,024 inlined.

| Setting | Change | triad 1 MiB | BFS | Gaussian | Hotspot | NW |
|---|---|---:|---:|---:|---:|---|
| LSU lanes 32 | 8 -> 32 | 0.47 | 0.64 | 0.85 | 0.76 / 0.73 | 0.97, 0.97 / 0.98, 0.94 |
| LSU lanes 16 | 8 -> 16 | 0.90 | 0.91 | 0.96 | 0.90 / 0.84 | 1.00, 1.03 / 1.03, 1.06 |
| L1 banks 8 | 4 -> 8 | 0.83 | 0.86 | 0.93 | 0.94 / 0.95 | 1.02, 0.99 / 1.03, 0.98 |
| L1 banks 16 | 4 -> 16 | 1.00 | 0.84 | 0.93 | 1.24 / 1.13 | 1.00, 1.01 / 1.02, 1.01 |
| Issue width 8 | 4 -> 8 | 0.91 | 0.88 | 0.90 | 0.99 / 0.95 | 0.96, 1.00 / 0.97, 0.96 |
| Issue + fetch width 2 | 4 -> 2 | 1.35 | 1.36 | 1.33 | 1.10 / 1.32 | 1.12, 1.11 / 1.20, 1.18 |
| SFU blocks 4 | 1 -> 4 | 1.00 | 1.00 | 1.00 | 0.85 / 0.93 | 0.93, 0.83 / 0.95, 0.88 |
| ALU/FPU lanes 32 | 16 -> 32 | 1.00 | 0.99 | 0.96 | 1.02 / 0.99 | 0.98, 0.99 / 0.97, 0.97 |
| ALU/FPU lanes 8 | 16 -> 8 | 1.00 | 1.02 | 1.04 | 1.02 / 1.11 | 1.02, 1.01 / 1.03, 1.02 |
| Local-memory banks 32 | 16 -> 32 | 1.00 | 1.00 | 1.00 | 1.00 / 1.00 | 0.95, 0.96 / 0.93, 0.92 |
| L1 MSHRs 16 per bank | 64 -> 16 | 1.03 | 1.04 | 1.14 | 0.98 / 1.01 | 1.02, 1.03 / 1.03, 1.02 |
| L1 MSHRs 128 per bank | 64 -> 128 | 1.00 | 1.00 | 0.99 | 0.99 / 1.00 | 0.99, 1.00 / 0.99, 0.99 |
| Warps 32 | 64 -> 32 | 1.00 | 1.02 | 0.96 | 0.75 / 1.05 | 1.00, 0.98 / 1.01, 1.02 |
| Virtual memory off | on -> off | 0.99 | 0.93 | 0.98 | 0.97 / 0.99 | 0.92, 0.89 / 0.93, 0.82 |
| Larger TLBs | data TLB 16 -> 64, L2 TLB 512 -> 2,048 | 1.00 | 0.94-1.00 | 1.00 | 0.98-1.01 | 0.96-1.01 |

At the 32 MiB stream (VM off): 16 L1 MSHRs per bank make Vortex 2.98x slower, 128 per bank 0.93x; DRAM
latency +90 cycles costs it 1.15x (GPGPU-Sim 1.34x). With the shipped library Vortex Hotspot also got
faster with fewer warps (0.75) and a larger L1 (0.76) and slower with a smaller one (1.22); with the
inlined barrier these go away, so the likely cause is the barrier's spill traffic thrashing the L1
(inferred: stack traffic was not counted in these runs).

## 7. What will improve Vortex, and how

Ranked by measured effect. **Tested** means the change was simulated; **candidate** means it follows from
the measurements but was not simulated. The `VX_CFG_` names are Vortex profile settings.

1. **Ship the runtime library with an inlinable `barrier()`** (software, tested). In POCL's Vortex kernel
   library, `barrier()` is compiled `noinline optnone`, so each call spills the kernel's live registers to
   the stack and reloads them. Building the library with that one function optimised and inlinable (its
   inline assembly kept `convergent`; recipe in `bench/libs/barrier-lib-recipe.txt`) makes Hotspot 1.90x
   and NW 1.39-1.48x faster, with 44-47% fewer loads/stores. It needs no hardware and should come first.
2. **Shorten the per-work-group start-up path** (software, candidate). Each work-group runs set-up code
   (kernel arguments and work-item IDs) that costs about 590 cycles for 256 items against GPGPU-Sim's 49,
   and makes triad run 55 instead of 18 warp instructions per warp. Spreading the same set-up over 16
   elements per work-item made Vortex's L2 streaming 4.7x faster (5.15 -> 24.4 B/cycle), which shows the
   size of the prize. How: generate less per-work-group code in POCL's Vortex back end (for example, keep
   kernel arguments and work-item IDs in registers instead of reloading them), or let the hardware start
   work-groups with their IDs already set.
3. **Widen the load/store unit from 8 to 32 lanes** (hardware, tested: `VX_CFG_NUM_LSU_LANES=32`). The
   largest hardware effect: triad 0.47x, BFS 0.64x, Hotspot 0.73x (inlined barrier), Gaussian 0.85x; NW
   little (0.94-0.98x). A warp's 32 memory accesses then go out in one pass instead of four. 16 lanes give
   only 0.84-0.91x. Exception: on the 32 MiB stream with virtual memory on, 32 lanes are slower (2.69 vs
   4.32 B/cycle; cause not measured, the TLB is the likely suspect), so widen the LSU together with item 7.
4. **Use 8 L1 banks instead of 4** (hardware, tested: `VX_CFG_DCACHE_NUM_BANKS=8`). BFS 0.86x, triad 0.83x,
   Gaussian 0.93x, Hotspot 0.94-0.95x, NW unchanged. Not 16: it helps BFS about as much (0.84x) but not
   triad (1.00x in the sweep; the 22 Nov limits test, which averaged three launches, gave 0.84x) and slows
   Hotspot (1.24x shipped, 1.13x inlined).
5. **Keep the issue width at 4 or more** (hardware, tested: `VX_CFG_ISSUE_WIDTH`). Halving issue and fetch
   width costs 10-36% (18-32% with the inlined barrier). Doubling it to 8 gains up to 12% (BFS 0.88x,
   Gaussian 0.90x), less on NW and Hotspot (0.95-0.97x inlined): 4 is a reasonable point, 8 a modest gain.
6. **Keep 64 L1 MSHRs per bank** (hardware, tested: `VX_CFG_DCACHE_MSHR_SIZE`). 16 per bank makes DRAM
   streaming 2.98x slower; 128 per bank gains 7% there and nothing at L2-sized points. 64 is the tested
   baseline, not a searched optimum.
7. **Fix TLB behaviour on strided access** (hardware, candidate). A 2 MiB stride touches 512 pages per pass,
   which would fall into few sets of the 128-set L2 TLB under low-bit indexing; the hit rate drops under 10%
   and virtual memory costs 1.2-6.3x at DRAM size. Bigger TLBs did not help at L2 size (at most 6%). How:
   hash the TLB set index, or map large device buffers with large pages. Neither was simulated.
8. **Make global-memory fences cheaper** (hardware, candidate). A `barrier(CLK_GLOBAL_MEM_FENCE)` costs
   210-620 cycles per warp because the fence drains, flushes and invalidates the whole L1. A fence that
   only waits for the core's outstanding writes, without invalidating the L1, would remove most of it.
9. **4 SFU blocks instead of 1** (hardware, tested: `VX_CFG_NUM_SFU_BLOCKS=4`) help NW and Hotspot 5-17%
   (0.83-0.95x), where the SFU handles control-register reads, thread split/join and barriers, and nothing
   elsewhere: worth it only if cheap.

**Not worth extra area for one core** (tested, each 8% or less): ALU/FPU lanes above 16 (0.96-1.02x),
32 local-memory banks (NW 0.92-0.96x, nothing elsewhere), larger TLBs at L2-sized inputs, more L2 MSHRs
or DRAM channels. Fewer ALU/FPU lanes (8) or fewer warps (32) are not free once the barrier is inlined
(Hotspot 1.11x and 1.05x). Area and power were not measured.

**Combined.** Items 1 and 3 plus 4 SFU blocks and 32 ALU/FPU lanes make Hotspot 3.29x and NW 1.62x
faster. The remaining gap to GPGPU-Sim (2.80x and 1.80x) is mostly extra instructions (Hotspot 1.76x),
which item 2 targets.

## 8. Three modelling choices, and what they mean for the numbers

Three settings change the comparison itself rather than either machine. Each was run both ways and both
results are reported.

**1. Which runtime library Vortex uses.** The shipped POCL library is what a Vortex user gets today; the
inlined-barrier library is a one-function software fix. With the shipped library, part of what looks
like a hardware gap is software (spills around barriers), and it also distorts the hardware
sensitivities (the Hotspot warp and L1 results in section 6). For judging Vortex's *hardware* against
the A100 model, the inlined library is the fairer reference, because GPGPU-Sim's `barrier()` is a single
PTX instruction; the shipped numbers describe Vortex as distributed.

**2. Virtual memory on or off.** A real A100 translates addresses, and Vortex's profile models that
(TLBs, page walks). GPGPU-Sim does not model translation at all, so with virtual memory on Vortex pays a
cost the GPGPU-Sim model never pays: small at L2-sized inputs (0.89-0.98x when turned off) but 1.2-6.3x at
DRAM-sized ones. **VM off is the like-for-like simulator comparison** (used for the 32 MiB sweep point and
reported for every DRAM-sized run); **VM on is the right setting for evaluating Vortex as a design**,
since a real GPU must translate. The TLB finding (section 7, item 7) only appears with VM on.

**3. L1 MSHR count.** The matched configuration copied Vortex's MSHR value (64) to GPGPU-Sim, but SimX
applies it per bank, so Vortex can have 256 L1 misses outstanding against GPGPU-Sim's 64. At L2-sized
points this barely matters for Vortex (at most 1.14x even with 16 per bank), but it matters for
streaming: with 64 entries on both, Vortex streams 9.08 B/cycle at 32 MiB (VM off) instead of 27.06,
against GPGPU-Sim's 11.93. GPGPU-Sim is sensitive to it: with 128 entries its BFS is 0.84x and triad
0.67x, so with 256 it would likely be faster still on those points, and the reported Vortex gaps there
are lower bounds. A future comparison should match the total: 16 per bank on Vortex or 256 on GPGPU-Sim
(`tools/matched_config.py` documents the gap).

## 9. Limitations

- **One core/SM.** DRAM bandwidth is never loaded (0.4-1.1% of peak), and L2/DRAM sizing results do not
  carry over to a full chip.
- **Simulators, not hardware.** SimX is a cycle-level C++ model of Vortex, not its RTL; GPGPU-Sim is a
  model of the A100, not the A100. Area and power were not measured.
- **Compilers differ.** RISC-V from POCL vs PTX from clang/libclc; instruction counts are not
  machine-instruction ratios, and the two simulators count memory operations at different points.
- **One setting at a time.** Some settings move two values (cache capacity also changes associativity;
  issue width also fetch width), and only one combination was tested. Fixed costs (work-group start,
  barrier, fence) are marginal costs from small benchmarks and include a little kernel work.
- **Remaining differences**: GPGPU-Sim's L2 chase reads 208 cycles against Vortex's 202 (3%); the L1
  MSHR total (section 8); Hotspot 2,048 barely reaches DRAM.
- Only the A100 has been run; the tools for other GPUs are in place but untested.

## 10. Where the data is

- `results/a100/README.md`: one line per experiment; `results/a100/<experiment>/README.md`: setup,
  expectation, results and the run folders.
- `results/a100/RESULTS.md`: every step in one file, in the order it was done.
- Each run folder: its write-up (SUMMARY.md or FINDINGS.md), per-run rows and CSV, and `env/` with the
  scripts, profile, config and versions as run. Raw simulator logs are not in git.
- How to rerun or extend to another GPU: `README.md` and `experiments/README.md`.
