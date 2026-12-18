# 10-stencil with the argument-store fix (18 Dec 2026)

**Change.** POCL's Vortex `kernel_main.c` (`__vx_kernel_setup`), run by every warp of every work-group,
stored `work_dim` and the 3 global offsets into 4 globals unconditionally, so all warps on all cores
wrote the same 16 bytes and the L2 serialized them (`../stencil-trace/`). The patched copy,
`bench/libs/vortex-kernel_main-setup-nostore.c` (also in `env/`), stores each value only when the
value it reads differs, so after the first write the warps only read (L1 hits). It is mounted over
`/opt/vortex-tools/pocl/share/pocl/vortex/kernel_main.c`, which POCL compiles into every program
(`KMAIN=... experiments/10-stencil/run-diag`). The Vortex submodule and the kernel are unchanged.

**Runs.** 128x128x16, one launch, `a100_full_novm`, all PASSED the CPU check. GPGPU-Sim and the
unpatched Vortex numbers are from `../stencil-diag/` and `../stencil-diag2/` (same grid and settings).

| Cores / SMs | Vortex before | Vortex patched | Speed-up | GPGPU-Sim | Gap before | Gap patched | Patched load latency |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 968,560 | 859,633 | 1.13x | 184,092 | 5.3x | 4.7x | 32 |
| 8 | 242,902 | 125,370 | 1.94x | 30,389 | 8.0x | 4.1x | 49 |
| 27 | 243,626 | 49,976 | 4.87x | 10,550 | 23.1x | 4.7x | 56 |
| 108 | 259,784 | 39,734 | 6.54x | 6,096 | 42.6x | 6.5x | 98 (was 437) |
| 108, 32 LSU lanes | 137,372 | 27,477 | 5.00x | 6,096 | 22.5x | 4.5x | 145 |

**Result.**

- The fix removes the floor: Vortex now scales 21.6x from 1 to 108 cores (was 3.7x; GPGPU-Sim 30x),
  and the full-chip gap drops from 42.6x to 6.5x, close to the 4.1-4.7x per-core gap at 1-27 cores.
- Load latency at 108 cores falls from 437 to 98 cycles. The 430-cycle loads were the queue behind
  the argument stores.
- It costs 28K extra warp instructions (+1.6%, the compares). Results are unchanged (CPU check).
- What is left at 108 cores: Vortex still runs 1.79M warp instructions against 0.96M on one core
  (per-core start-up, 3.7x GPGPU-Sim's 0.48M), and 27 -> 108 cores gains only 1.26x (GPGPU-Sim 1.73x)
  because each core now has ~16 work-groups and the start-up is a larger share.
- Correctness note: a core skips the store only if its own L1 view already holds the new value, and
  every warp reads these globals through the same L1, so each core sees the launch's values. A launch
  with a different `work_dim`/offset still writes them.
- Not rerun yet: the larger `stencil-full` grids (50-52x before) and GEMM.
