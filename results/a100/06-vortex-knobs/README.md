# A100 · 06 Vortex knobs: where Vortex loses cycles in Hotspot and NW (24-25 Nov 2026)

What and how: `experiments/06-vortex-knobs/README.md`. One-setting tests, SimX trace analysis, the
work-group/barrier cost test (`04-resident-warps/run-wgcost`) and a barrier-library diagnostic.

**Setup.** Vortex on the points with the largest gaps (Hotspot 256, NW 512), one profile setting changed
per run (load/store, SFU and ALU/FPU widths, L1 and local-memory banks, virtual memory, stack layout),
with the shipped and the inlined-barrier library; SimX instruction traces; and a small benchmark that
measures what starting a work-group and a barrier cost.

**Expected.** To separate software causes (library, start-up code) from hardware ones (unit widths,
memory): a software cause changes the instruction count, a hardware one the cycles per instruction.

**Result.**

- **Software first.** POCL's Vortex `barrier()` is compiled `noinline optnone` in the shipped kernel
  library, so every barrier is a call and live values are spilled around it. With only that function
  optimised and inlinable (`bench/libs/`; this also changes its attributes and optimisation level together), Vortex is 1.90x faster on Hotspot 256 and 1.48x on NW 512
  (19-22% fewer instructions, 44-47% fewer loads/stores). Gap to GPGPU-Sim: Hotspot 9.21x → 4.86x, NW 2.92x → 1.97x.
- **Then narrow units.** With the inlined barrier, LSU 8 → 32 lanes plus SFU 1 → 4 blocks plus ALU/FPU
  32 lanes gives Hotspot 3.29x, leaving 2.80x to GPGPU-Sim (1.76x instructions, IPC 1.59 vs 2.53). NW: 1.62x, leaving 1.80x.
- **Fixed costs** (marginal costs from a small benchmark, so they include a minimal kernel body). Each
  256-item work-group adds about 590 cycles on Vortex (GPGPU-Sim 49), an estimated 10% of Hotspot 256.
  A barrier adds 201 cycles with 256-item work-groups (105 inlined; GPGPU-Sim 8.5), including the
  benchmark's extra local stores and loop work.
- **Different bottlenecks.** NW is latency-bound on both (GPGPU-Sim scoreboard stalls 54% of scheduler
  slots). Hotspot is throughput-bound on GPGPU-Sim (63% issue) but latency-bound on Vortex (scheduler idle 59%).

**Runs.**

| Folder | What |
|---|---|
| `rodinia-followup-20261124/` | `FINDINGS.md` (the analysis), `knob-rows/` (one-setting tests), `trace-profile-*.txt` (SimX trace summaries), `wgcost-summary.txt` |

The diagnostic scripts are in `experiments/06-vortex-knobs/diag/` as run. Full traces and logs were not kept in git.
