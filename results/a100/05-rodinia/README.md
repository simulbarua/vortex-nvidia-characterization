# A100 · 05 Rodinia, L2-sized inputs (23-25 Nov 2026)

What and how: `experiments/05-rodinia/README.md`. 45 baseline runs and 36 inlined-barrier runs, all passed.

**Setup.** Rodinia 3.1 OpenCL kernels (BFS, NW, Hotspot, Gaussian) with Rodinia's own work-group sizes,
on inputs that fit in the 40 MB L2, so the DRAM models do not take part. Same source on both. Vortex runs
each point four times, once per counter class (core, L1, L2, memory); GPGPU-Sim once. Vortex ran with
the POCL kernel library as shipped and again with `barrier()` inlined.

**Expected.** Vortex slower by some factor, from its ISA, compiler, runtime and core; counters that measure
the same work (for example `__local` accesses) should agree, and the others should show where the gap
comes from.

**Cycles, Vortex / GPGPU-Sim** (higher = Vortex slower):

| App, inputs (warp instructions are RISC-V vs PTX) | POCL library as shipped | `barrier()` inlined | Warp instructions VX / GS (shipped) | IPC VX / GS (shipped) |
|---|---|---|---:|---|
| BFS 4,096 / 65,536 nodes | 3.47 / 2.60 | same (no barriers) | 2.71 / 1.89 | 0.97, 0.94 / 1.25, 1.30 |
| NW 512 / 1,024 / 2,048 | 2.92 / 3.05 / 3.58 | 1.97 / 2.20 / 2.62 | 1.68 / 1.68 / 1.65 | 0.51-0.54 / 0.91-1.10 |
| Hotspot 256 / 512 (4 iterations) | 9.21 / 9.80 | 4.86 / 5.00 | 2.19 / 2.17 | 0.60, 0.57 / 2.53, 2.57 |
| Gaussian 64 / 128 | 7.12 / 5.13 | same (no barriers) | 4.13 / 3.10 | 1.15, 1.46 / 1.98, 2.42 |

**Result.**

- Vortex is 2.6-9.8x slower. It does 2.35-6.69x the per-thread loads and stores (GPGPU-Sim side: global,
  shared and kernel-argument instructions); `__local` accesses are
  identical on both, so the extra traffic is elsewhere
  (half the load/store instructions in Hotspot's binary address the stack; `barrier()` is a call).
- The biggest single software cause is POCL's `barrier()`, compiled `noinline optnone` in the shipped
  library: inlining it halves the Hotspot gap and cuts NW's by a third (L1 requests −62%, Hotspot's L2
  requests −70%). Found in `06-vortex-knobs`.
- NW shows the register limit: GPGPU-Sim holds 42 work-groups (registers), Vortex up to 64.
- Gaussian's 2(n−1) launches make Vortex's launch cost an estimated 22-50% of its cycles.
- All inputs fit in the 40 MB L2; DRAM-sized inputs are in `07-dram`.

**Runs.**

| Folder | What |
|---|---|
| `rodinia-baseline-20261123/` | both simulators, library as shipped: `SUMMARY.md`, `results.csv` (all counters) |
| `rodinia-baropt-20261125/` | Vortex with the inlined barrier: `SUMMARY.md`, `compare.md` (three-way table) |
| `rodinia-timing/` | short timing pass used to pick the input sizes within the run-time budget |
