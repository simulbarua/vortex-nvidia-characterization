# Bandwidth sweep, BabelStream kernels: Vortex a100_ocl vs GPGPU-Sim A100_VX1C (22 Nov 2026)

These results are based on a variant of the BabelStream benchmark code
(UoB-HPC/BabelStream, commit a992a272; see `env/BABELSTREAM_LICENSE`).

Run 2026-11-22 07:49 to 11:31 UTC on the build server (4 vCPU), image `vnc-env:profile-test`.
All 32 rows passed BabelStream's gold-value check. Versions, sources and configs: `env/`
(`VERSIONS`, `kernel.cl`, `main.cc`, `a100_ocl.json`, `vortex_a100_ocl_resolved.h`,
`gpgpusim.config`, `make_a100_vx.sh`, the two scripts). Raw logs: `raw.tar.gz`.

## Method
- Kernels copy, mul, add, triad, unchanged from BabelStream's OpenCL version. Type float
  (BabelStream `--float`; Vortex's OpenCL device has no fp64). `mul`/`add` built under the names
  `stream_mul`/`stream_add` (GPGPU-Sim's PTX parser reads `mul`/`add` as instructions). `dot` and
  `nstream` not run (`dot` needs a `__local` kernel argument that GPGPU-Sim's OpenCL does not support).
- Host: our C-API program (`env/main.cc`), device-side init as in BabelStream, 1-D NDRange of
  one work-item per element, work-group size 256 on both.
- Cycles per launch = total cycles with 2 launches minus total cycles with 1 launch (two processes;
  init, setup and read-back cancel). Bytes per launch as BabelStream counts them: copy/mul 2 arrays,
  add/triad 3 arrays.
- One core / one SM. Both configs: 64 warps x 32 threads, L1 192 KB write-through, L2 40 MB,
  32 DRAM channels, 1410 MHz; L1/L2/DRAM latencies calibrated to 33/200/290 cycles
  (Vortex 32.5/202/291, GPGPU-Sim 33/208/291; see `../../RESULTS.md`).
- Sizes are per array: 1 KiB (one work-group: per-launch overhead), 32 KiB (all arrays fit L1),
  1 MiB (fits L2), 32 MiB (2-3 arrays = 64-96 MiB > 40 MB L2: DRAM).

## Results (bytes per core cycle; GB/s at 1410 MHz in brackets)

| Array size | Kernel | GPGPU-Sim cycles/launch | GPGPU-Sim B/cycle | Vortex cycles/launch | Vortex B/cycle | GPGPU-Sim / Vortex |
|---|---|---:|---:|---:|---:|---:|
| 1 KiB | copy | 508 | 4.03 (5.7) | 6,432 | 0.32 (0.5) | 12.6x |
| 1 KiB | mul | 517 | 3.96 (5.6) | 6,479 | 0.32 (0.5) | 12.4x |
| 1 KiB | add | 568 | 5.41 (7.6) | 6,520 | 0.47 (0.7) | 11.5x |
| 1 KiB | triad | 568 | 5.41 (7.6) | 6,526 | 0.47 (0.7) | 11.5x |
| 32 KiB | copy | 4,030 | 16.26 (22.9) | 25,480 | 2.57 (3.6) | 6.3x |
| 32 KiB | mul | 4,053 | 16.17 (22.8) | 26,064 | 2.51 (3.5) | 6.4x |
| 32 KiB | add | 6,761 | 14.54 (20.5) | 26,860 | 3.66 (5.2) | 4.0x |
| 32 KiB | triad | 6,761 | 14.54 (20.5) | 27,209 | 3.61 (5.1) | 4.0x |
| 1 MiB | copy | 110,897 | 18.91 (26.7) | 546,684 | 3.84 (5.4) | 4.9x |
| 1 MiB | mul | 111,650 | 18.78 (26.5) | 569,032 | 3.69 (5.2) | 5.1x |
| 1 MiB | add | 185,323 | 16.97 (23.9) | 587,481 | 5.35 (7.5) | 3.2x |
| 1 MiB | triad | 185,701 | 16.94 (23.9) | 610,611 | 5.15 (7.3) | 3.3x |
| 32 MiB | copy | 4,522,240 | 14.84 (20.9) | 17,737,219 | 3.78 (5.3) | 3.9x |
| 32 MiB | mul | 4,564,931 | 14.70 (20.7) | 18,447,252 | 3.64 (5.1) | 4.0x |
| 32 MiB | add | 9,198,114 | 10.94 (15.4) | 19,576,099 | 5.14 (7.2) | 2.1x |
| 32 MiB | triad | 9,193,792 | 10.95 (15.4) | 20,315,370 | 4.96 (7.0) | 2.2x |

## Observations
1. Per-launch overhead (1 KiB, one work-group): about 510-570 cycles on GPGPU-Sim and about
   6,430-6,530 on Vortex (GPGPU-Sim's kernel launch latency is set to 0; what makes up Vortex's
   figure is not broken down yet).
2. GPGPU-Sim follows the memory hierarchy: highest at 1 MiB (L2, 17-19 B/cycle), lower at
   32 MiB (DRAM, 11-15 B/cycle). At 32 KiB the launch overhead still costs about 12%.
3. Vortex barely changes between L2 and DRAM (copy 3.84 vs 3.78, triad 5.15 vs 4.96): one Vortex
   core does not reach the point where the memory system limits it. The limit is in the core or the
   L1 path, not identified yet. Its 32 KiB rows are lower than 1 MiB because the ~6.5k-cycle
   launch overhead is a quarter of the time there.
4. On Vortex the 3-array kernels (add, triad) move about 40% more bytes per cycle than the
   2-array kernels; on GPGPU-Sim the 2-array kernels are faster. Same kernels and work-group size,
   so this is a difference in how the two cores handle the load/store stream.
5. The gap is 2-6x for L1/L2/DRAM sizes and about 12x for launch overhead, with latencies matched.

## Not covered / next checks
- Vortex was run without its detailed performance counters (sim.log gives only instructions,
  cycles, IPC; e.g. triad 32 MiB R=1 IPC 0.606). A rerun with the memory/LSU counters on would show
  where Vortex's core stalls.
- DRAM peak bandwidth not calibrated between the two models; with one core neither reaches it.
- One core only; the multi-core (or full 108-SM) bandwidth is not measured.
- Work-group size fixed at 256; other sizes not tried.
- Simulation time: 32 MiB runs took 34-75 min (Vortex) and 24-62 min (GPGPU-Sim) per process.
