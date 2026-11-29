# Where Vortex loses cycles in Hotspot and NW (24-25 Nov 2026)

Follow-up to the Rodinia baseline (`../../05-rodinia/rodinia-baseline-20261123/SUMMARY.md`). In the baseline, Vortex took
9.2-9.8x GPGPU-Sim's cycles on Hotspot and 2.9-3.6x on NW. This study looks for the causes on
Hotspot 256 x 256 (4 iterations) and NW 512, with the same image (`vnc-env:profile-test-cta64`),
profile (`a100_ocl`) and GPGPU-Sim config (`A100_VX1C`). All runs listed passed the host programs'
output checks except the one marked as hung.

## Answer in short
1. **The biggest single cause is POCL's `barrier()`, not the core.** In the POCL kernel library the
   Vortex toolchain ships, `barrier()` is compiled `noinline optnone` (at -O0, with a stack frame).
   Every barrier is a function call, and values live across it are spilled to the stack and
   reloaded. A diagnostic library with the same `barrier()` optimised and inlinable makes Vortex
   **1.90x faster on Hotspot** and **1.48x faster on NW**, with the same results. The gap to GPGPU-Sim
   drops from 9.21x to 4.86x (Hotspot) and from 2.92x to 1.97x (NW).
2. **Hotspot then runs into the narrow units.** Widening the load/store unit (8 to 32 lanes) and the SFU
   (1 to 4 blocks), which executes CSR reads, split/join/predicate and barrier instructions,
   gave 1.56x on the original code; with ALU and FPU also at 32 lanes, 1.66x.
   With the inlined barrier the wide core gains more (1.73x on top), and Hotspot ends at
   **2.80x GPGPU-Sim's cycles** (from 9.21x): 1.76x the instructions at 1.6x lower IPC.
3. **Each work-group costs Vortex more to start.** The runtime prologue that every work-group runs
   (`__vx_cta_entry`, TLS init, `__libc_init_array`, argument setup) costs about 590 cycles per
   256-item work-group against 49 on GPGPU-Sim (12x). For Hotspot 256 (968 work-groups) that is about
   10% of Vortex's cycles.
4. **NW is latency-bound on both simulators.** GPGPU-Sim's own counters show its schedulers waiting on
   results 54% of the time in NW, against 2% in Hotspot. No single Vortex setting changed NW by more
   than 10%. Its remaining gap after inlining (1.97x) comes from more instructions (1.32x) and lower
   IPC (0.61 vs 0.91).

## 1. Breakdown at the start

| | Hotspot 256 | NW 512 |
|---|---:|---:|
| Cycles Vortex / GPGPU-Sim | 5,475,917 / 594,577 (9.21x) | 3,956,348 / 1,355,580 (2.92x) |
| Warp instructions Vortex / GPGPU-Sim | 3,290,732 / 1,504,360 (2.19x) | 2,079,264 / 1,236,400 (1.68x) |
| IPC (warp instr./cycle) Vortex / GPGPU-Sim | 0.60 / 2.53 (4.2x) | 0.53 / 0.91 (1.7x) |
| Thread loads+stores Vortex / GPGPU-Sim | 24.3M / 6.8M (3.58x) | 6.07M / 2.55M (2.38x) |
| Resident warps Vortex / GPGPU-Sim | 63.9 / 62.1 | 16.6 / 19.0 |

The cycle ratio is the instruction ratio times the IPC ratio. Hotspot loses mostly on IPC: both
simulators hold 64 warps, but Vortex's scheduler finds no ready warp in 59% of cycles. GPGPU-Sim counts
loads/stores as global + shared + kernel-argument instructions (Hotspot reads its arguments from the
parameter space 3.07M times).

### GPGPU-Sim's scheduler counters (per scheduler and cycle, 4 schedulers)

| | Hotspot 256 | NW 512 |
|---|---:|---:|
| Issued a warp instruction | 63.3% | 22.8% |
| "Stall" (a warp was ready, the pipeline or unit was busy) | 34.3% | 17.6% |
| Scoreboard (warps waiting on results) | 2.1% | 54.3% |
| Idle (no warp) | 0.3% | 5.3% |

On GPGPU-Sim, Hotspot is limited by issue throughput and NW by latency (shared-memory bank conflicts:
430,080 stall cycles). On Vortex, Hotspot is latency-bound (scheduler idle 59%, scoreboard 86%), so
the difference in Hotspot is not the kernel's arithmetic but something on Vortex that makes warps wait.

## 2. Per-instruction time (SimX trace)
`ubench/vx-trace-profile.py` reads a SimX `DEBUG=3` trace. For every warp, the cycles between two
issues are charged to the instruction issued second. Run on smaller inputs, since traces are large
(`../vx-trace-20261124/`): Hotspot 64 x 64 (2 iterations, 61 warps resident on average) and NW 128
(4.9 warps, too small to fill the core).

Hotspot 64, share of warp-cycles spent waiting:

| Code | Warp-cycles | Instructions |
|---|---:|---:|
| Kernel body | 60.0% | 76.1% |
| Waiting for the barrier to release (the `ld ra,8(sp)` after the hardware barrier) | 14.9% | 0.9% |
| Rest of `barrier()` (frame, CSR reads, `vx_bar`, return) | 11.3% | 10.8% |
| Per-work-group runtime prologue | 13.9% | 12.2% |

By instruction type (all code): Vortex extension instructions (split/join/predicate/barrier) 24.5% of
the waiting at about 197 cycles each, stack loads 18.3% at 189 each, CSR reads 10.8% at 229 each.
ALU instructions are 48% of instructions but 19% of the waiting. Stack loads and stores were 13% of the
instructions. In NW 128 the largest single item was the gap between kernel launches (16.9%; the
analyser charges a warp's idle time between launches to the first instruction of the next one); with
4.9 warps resident it does not represent NW 512, so we use it only qualitatively.

## 3. One-setting tests (Vortex)
`ubench/vx-knobs`, `ubench/vx-knobs-combo`; rows in `../vx-knobs-20261124/rows/`. Speed-up = base
cycles / cycles. Instruction counts do not change with these settings.

| Setting (profile default) | Hotspot 256 | NW 512 |
|---|---:|---:|
| Base | 5,475,917 (1.00) | 3,956,348 (1.00) |
| LSU lanes 32 (8) | 1.31 | 1.03 |
| SFU blocks 4 (1) | 1.17 | 1.08 |
| ALU lanes 32 (16) | 1.01 | |
| FPU lanes 32 (16) | 1.00 | |
| L1 banks 16 (4) | 0.80 | 1.00 |
| `__local` banks 32 (16) | 1.00 | 1.05 |
| VM off | 1.03 | 1.08 |
| Stack interleave off | 0.63 | 1.09 |
| LSU 32 + SFU 4 | 1.56 | |
| LSU 32 + SFU 4 + ALU 32 + FPU 32 ("wide") | 1.66 (still 5.5x GPGPU-Sim) | 1.13 |

16 L1 banks is slower; we did not look into why. Turning the stack interleave off (each thread's stack
contiguous, 8 KB apart) slows Hotspot by 1.58x, so the interleave matters for stack traffic; NW is
slightly faster without it.

## 4. Cost per work-group and per barrier (`ubench/wgcost`)
A kernel of `n` rounds, each `buf[lid] = v; barrier(LOCAL); v = buf[(lid+1) & (lsz-1)] + 1;
barrier(LOCAL)`, then one store per work-item (`../wgcost-20261124/`). Costs from differences between
points (one core, same input on both):

| | Vortex | Vortex, inlined barrier | GPGPU-Sim |
|---|---:|---:|---:|
| Per extra work-group, 256 items (n = 0) | 590 | 590 | 49 |
| Per extra work-group, 16 items (n = 0) | 39 | 39 | 4.2 |
| Per `barrier()` call, 64 work-groups of 256 | 201 | 105 | 8.5 |
| Per `barrier()` call, 256 work-groups of 16 | 24.9 | 13.6 | 1.2 |

Per extra 256-item work-group, Vortex runs 42 warp instructions per warp (GPGPU-Sim 12); per
`barrier()` call 18.6 (GPGPU-Sim 3.1). The rest of the gap is Vortex's lower IPC on that code.

## 5. The barrier library diagnostic
POCL's Vortex `barrier(unsigned)` in `kernel-riscv64.bc` carries
`noinline optnone noduplicate convergent "frame-pointer"="all"`. Like 5,237 of the library's 10,844
functions it is compiled without optimisation. It executes about 12-13 instructions: a stack frame,
the fence test, two CSR reads (0xcd0, 0xcd2), the `vx_bar` instruction and the return.
GPGPU-Sim runs one `bar.sync`.

The diagnostic library (`diag/kernel-riscv64-barrier-opt2.bc`) is the shipped library with only that
function changed:
1. its attributes replaced with `convergent nounwind` (inlinable, optimisable);
2. the inline-asm calls inside it (fence, csrr, `vx_bar`) marked `convergent` as well;
3. `opt -passes="function(sroa,early-cse,instcombine,simplifycfg)"`.

A first version without step 2 passed NW and `wgcost` but hung Hotspot (the host waited on the
kernel for an hour): once inlined, the barrier's asm was free to move into divergent code. With step 2
Hotspot passes. In Hotspot's kernel binary the stack loads/stores drop from 35 to 7 of 71 and 43
load/store instructions (`diag/disasm-hotspot-baropt2.txt` vs the baseline's `env/disasm/`).

| | Hotspot 256 base | inlined | NW 512 base | inlined |
|---|---:|---:|---:|---:|
| Cycles | 5,475,917 | 2,887,314 (1.90x) | 3,956,348 | 2,665,739 (1.48x) |
| Warp instructions | 3,290,732 | 2,654,228 (-19%) | 2,079,264 | 1,626,768 (-22%) |
| IPC | 0.60 | 0.92 | 0.53 | 0.61 |
| Thread loads+stores | 24.3M | 13.0M (-47%) | 6.07M | 3.42M (-44%) |
| Scheduler idle | 59% | 45% | 67% | 63% |
| Average load latency | 33.9 | 22.7 | 57.2 | 67.5 |
| Cycles vs GPGPU-Sim | 9.21x | **4.86x** | 2.92x | **1.97x** |
| Warp instructions vs GPGPU-Sim | 2.19x | 1.76x | 1.68x | 1.32x |
| Thread loads+stores vs GPGPU-Sim | 3.58x | 1.91x | 2.38x | 1.34x |

Inlined barrier together with the wide core (`ubench/diag-baropt2-wide`):

| | Hotspot 256 | NW 512 |
|---|---:|---:|
| Base | 5,475,917 | 3,956,348 |
| Wide core only | 3,294,592 (1.66x) | 3,507,413 (1.13x) |
| Inlined barrier only | 2,887,314 (1.90x) | 2,665,739 (1.48x) |
| Inlined barrier + wide core | 1,664,456 (3.29x) | 2,446,392 (1.62x) |
| IPC, inlined + wide (GPGPU-Sim) | 1.59 (2.53) | 0.66 (0.91) |
| Scheduler idle, inlined + wide | 19% | 63% |
| Cycles vs GPGPU-Sim, inlined + wide | **2.80x** | **1.80x** |

The two changes compound on Hotspot: with the barrier inlined, the wide core gains 1.73x instead of
1.66x. NW barely gains from width (1.13x, 1.09x after inlining); it has about 17 resident warps, which
mostly wait on results, as on GPGPU-Sim (54% scoreboard).

## What this means for the comparison
- The baseline's Hotspot gap is about half software: the Vortex OpenCL stack compiles a library
  `barrier()` at -O0 and never inlines it. That is a property of POCL's Vortex library as shipped, not
  of the Vortex core. Results so far are with the library as shipped; whether to use the inlined
  barrier for the comparison is a choice to make and report either way.
- The rest of Hotspot's gap is the core: an 8-lane LSU, a single SFU block through which every CSR read,
  divergence instruction and barrier passes, and more instructions per work-group (runtime prologue).
- With both changes Hotspot is at 2.80x and NW at 1.80x. What remains is mostly instruction count
  (1.76x and 1.32x: RISC-V code from POCL against PTX, plus the per-work-group prologue) and, in
  Hotspot, lower IPC (1.59 against 2.53).
- NW's remaining gap is modest and NW is latency-bound on both simulators.

## Not done
- (Done 25 Nov: the whole baseline rerun with the inlined barrier, `../../05-rodinia/rodinia-baropt-20261125/SUMMARY.md`;
  Hotspot 512 1.96x faster, NW 1,024 / 2,048 1.39x / 1.36x, BFS and Gaussian unchanged.)
- The traces are of small inputs; per-instruction shares at 256 x 256 may differ.
- Why 16 L1 banks slows Hotspot, and why the stack interleave helps Hotspot and slightly hurts NW.
- The per-work-group prologue was measured, not reduced (it is in Vortex's runtime start code).

## Files
In this folder:
- `FINDINGS.md` (this file).
- `env/`: scripts (`vx-knobs`, `vx-knobs-combo`, `rodinia-one`, `diag-baropt`, `diag-baropt2`,
  `diag-baropt2-wide`, `diag-baropt-wg`, `diag-baropt-dis`, `vx-trace-profile.py`, `wgcost-sweep`,
  `wgcost/` source), the VM-off and stack-interleave-off profiles, the diagnostic library
  `kernel-riscv64-barrier-opt2.bc` with `barrier-lib-recipe.txt`, and Hotspot's disassembly with it
  (`disasm-hotspot-baropt2.txt`).
- `knob-rows/`: one line per Vortex run of sections 3 and 5 (cycles, instructions, wall time).
- `trace-profile-*.txt`: analyser output for the two traces.
- `wgcost-summary.txt`: section 4 runs with the shipped library (the inlined-barrier wgcost runs are
  in `../wgcost-20261124/raw/vortex-baropt2-*`).

On the build server only (large): `../vx-knobs-20261124/raw/` (full logs), `../vx-trace-20261124/raw/`
(traces of 184-614 MB), `../wgcost-20261124/raw/`, and the v1 library in `../../diag/`.
