# Rodinia baseline, Vortex with an inlined `barrier()` (25 Nov 2026)

Second Vortex variant of the Rodinia baseline (`../rodinia-baseline-20261123/SUMMARY.md`). Same image
(`vnc-env:profile-test-cta64`), profile (`a100_ocl`), apps, inputs, driver and counter classes; the
only change is the POCL kernel library: `env/kernel-riscv64-barrier-opt2.bc`, the shipped library with
`barrier()` optimised and inlinable (recipe and reason: `../../06-vortex-knobs/rodinia-followup-20261124/FINDINGS.md`,
section 5, and `env/barrier-lib-recipe.txt` there). Run 2026-11-25 00:43 to 01:40 UTC, Vortex only
(36 runs: 9 points x 4 counter classes); GPGPU-Sim is not affected by the library and its numbers are
the baseline's. All 36 runs passed the host programs' output checks, and the four classes of each
point agree on cycles and instructions exactly.

## Results

| App, input | Vortex cycles, shipped | Vortex cycles, inlined | Speed-up | GPGPU-Sim cycles | Cycles VX/GS shipped → inlined | Warp instr. VX/GS shipped → inlined | IPC inlined VX / GS | Thread loads+stores VX/GS shipped → inlined |
|---|---:|---:|---:|---:|---|---|---|---|
| BFS 4,096 | 364,246 | 364,246 | 1.00 | 104,888 | 3.47 → 3.47 | 2.71 → 2.71 | 0.97 / 1.25 | 5.65 → 5.65 |
| BFS 65,536 | 4,344,830 | 4,344,830 | 1.00 | 1,672,126 | 2.60 → 2.60 | 1.89 → 1.89 | 0.94 / 1.29 | 4.35 → 4.35 |
| NW 512 | 3,956,348 | 2,665,739 | 1.48 | 1,355,580 | 2.92 → **1.97** | 1.68 → 1.32 | 0.61 / 0.91 | 2.38 → 1.34 |
| NW 1,024 | 15,320,919 | 11,029,461 | 1.39 | 5,017,218 | 3.05 → **2.20** | 1.68 → 1.31 | 0.59 / 0.99 | 2.38 → 1.34 |
| NW 2,048 | 64,576,194 | 47,327,027 | 1.36 | 18,029,588 | 3.58 → **2.62** | 1.65 → 1.29 | 0.54 / 1.10 | 2.35 → 1.31 |
| Hotspot 256 | 5,475,917 | 2,887,314 | 1.90 | 594,577 | 9.21 → **4.86** | 2.19 → 1.76 | 0.92 / 2.53 | 3.58 → 1.91 |
| Hotspot 512 | 22,061,909 | 11,263,161 | 1.96 | 2,251,698 | 9.80 → **5.00** | 2.17 → 1.75 | 0.90 / 2.57 | 3.51 → 1.88 |
| Gaussian 64 | 1,625,966 | 1,625,966 | 1.00 | 228,349 | 7.12 → 7.12 | 4.13 → 4.13 | 1.15 / 1.97 | 6.69 → 6.69 |
| Gaussian 128 | 7,395,467 | 7,395,467 | 1.00 | 1,441,758 | 5.13 → 5.13 | 3.10 → 3.10 | 1.46 / 2.42 | 5.48 → 5.48 |

Loads+stores: Vortex thread loads + stores; GPGPU-Sim global + shared + kernel-argument instructions.

## Observations
1. **Only the apps with barriers change.** BFS and Gaussian call no `barrier()`; their runs are identical
   to the cycle and counter, which also shows the library swap changes nothing else.
2. **The gap to GPGPU-Sim roughly halves for Hotspot and drops by a quarter to a third for NW.**
   With the inlined barrier the Vortex/GPGPU-Sim ratio is 2.0-2.6x for NW, 4.9-5.0x for Hotspot, 2.6-3.5x
   for BFS and 5.1-7.1x for Gaussian.
3. **Where the time went.** `__local` requests are identical before and after (for example 12,437,792
   for Hotspot 512, the same as GPGPU-Sim), so the kernel work is the same. What drops is stack
   traffic: L1 requests fall by about 61% in Hotspot and 62% in NW, Hotspot's L2 requests by 70%
   (7.64M to 2.26M at 512), so many of the spills around the barrier call were missing L1. Hotspot's
   scheduler idle share falls from 59-60% to 45-46%.
4. **NW gains less at larger sizes** (1.48x at 512, 1.36x at 2,048). Its warp-instruction ratio falls the
   same way at every size (to about 1.3x); the IPC gap grows with size (0.54 vs 1.10 at 2,048). NW's TLB hit
   rate also falls (53% to 41% at 2,048), most likely because the removed accesses were stack hits; page-table walks
   stay the same (about 800k at 2,048).
5. Vortex simulation time drops with the cycles (NW 2,048: 35 to 26 min per run).

## Which numbers to use
The shipped-library numbers measure the Vortex OpenCL stack as it is distributed; the inlined numbers
come closer to measuring the core, since GPGPU-Sim's barrier is one instruction. Both are kept; the
change is a software fix in POCL's Vortex library, not a hardware or simulator setting.

## Files
- `results.csv`: Vortex rows from `env/rodinia-table.py` (the GPGPU-Sim rows there are empty by
  design; use the baseline's `results.csv`).
- `compare.md`: the table above as produced by `env/rodinia-compare.py <baseline csv> <this csv> inlined`.
- `rows/`, `raw/` (server) / `raw-logs.tar.gz`: per-run rows and logs.
- `env/`: driver (`rodinia-baseline`, new optional `VX_LIB` setting), `rodinia-one`, `jobs.txt`,
  `VERSIONS` (records the library and its sha256 prefix), the library itself, sources and configs as in
  the baseline.
