# A100 · 10 Convolution, 3×3 conv3 (2 Dec 2026)

What and how: `experiments/10-conv/run` (uses the `09-gemm` driver and `table.py`). 8 runs, all passed
their own result check.

**Setup.** `conv3` from Vortex's `tests/opencl`, kernel unchanged (`bench/conv/conv3`): one output per
work-item, 9 input loads and 9 weight loads, 9 multiply-adds, no `__local`, no barriers. 16×16
work-groups (`-l 16`; upstream 1×1). One core / one SM, matched a100 configuration. Inputs fit in the L2
(N=2048: 16 MB). Vortex variants: `alu32` = ALU/FPU lanes 16→32, `lsu32` = LSU lanes 8→32.

| App | N | Simulator (variant) | Cycles | Warp instructions | IPC | VX/GS cycles | Wall (s) | Check |
|---|---:|---|---:|---:|---:|---:|---:|---|
| conv3 | 512 | Vortex | 1,385,594 | 1,007,552 | 0.727 | 4.89 | 34 | PASSED |
| conv3 | 512 | GPGPU-Sim | 283,349 | 442,368 | 1.561 |  | 22 | PASSED |
| conv3 | 1024 | Vortex | 4,767,722 | 4,005,824 | 0.840 | 4.24 | 130 | PASSED |
| conv3 | 1024 | Vortex (alu32) | 4,766,359 | 4,005,824 | 0.840 | 4.24 | 137 | PASSED |
| conv3 | 1024 | Vortex (lsu32) | 2,177,783 | 4,005,824 | 1.839 | 1.94 | 159 | PASSED |
| conv3 | 1024 | GPGPU-Sim | 1,124,362 | 1,769,472 | 1.574 |  | 109 | PASSED |
| conv3 | 2048 | Vortex | 18,969,908 | 15,998,912 | 0.843 | 4.15 | 483 | PASSED |
| conv3 | 2048 | GPGPU-Sim | 4,568,377 | 7,077,888 | 1.549 |  | 449 | PASSED |

Warp instructions are RISC-V on Vortex and PTX on GPGPU-Sim, so their ratio is not an efficiency ratio.

**Result.**

- **Vortex is 4.2-4.9x slower**, close to tiled GEMM (4.4-5.3x) and far from naive GEMM (1.5-1.7x),
  although conv3 has no barriers and the same 16×16 work-groups as naive GEMM.
- **conv3 on Vortex is LSU-bound**: 32 LSU lanes cut cycles to 0.46x (gap 4.24x → 1.94x); 32 ALU/FPU
  lanes do nothing (1.00x). This is the largest single-setting gain on any application in this project
  (Rodinia's best LSU result: BFS 0.64x).
- Vortex issues 31 thread loads per output against GPGPU-Sim's 18 (32.5M vs 18.9M at N=1024; the 18 are
  the kernel's 9 input + 9 weight loads). The extra loads are likely kernel-argument and stack accesses
  (inferred, as in `03-vortex-limits`). Vortex runs 2.3x GPGPU-Sim's warp instructions.
- The gap shrinks slightly with N (4.89 → 4.24 → 4.15), consistent with a fixed per-launch cost on Vortex.

**Comparable counters, Vortex vs GPGPU-Sim.**
Counters that measure the same thing on both simulators (`experiments/09-gemm/compare.py`; pairs as in
`05-rodinia` SUMMARY): warp instructions (RISC-V / PTX), IPC, resident warps (Vortex scheduler occupancy /
GPGPU-Sim `gpu_tot_occupancy` × 64), active threads per warp (Vortex `simt_util` / GPGPU-Sim
`gpu_tot_sim_insn` per warp instruction), per-thread loads+stores (Vortex core loads+stores / GPGPU-Sim global +
shared + kernel-argument instructions). L1/L2 hit rates are not paired (different line formats and counting),
and the Vortex cache counters were not collected (one counter group per run). Full table: `results.csv`.

| Run | App | N | Cycles VX | Cycles GS | VX/GS | Warp instr. VX | Warp instr. GS | VX/GS | IPC VX | IPC GS | Resident warps VX | GS | Active threads/warp VX | GS | Thread ld+st VX | GS | VX/GS |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| conv-20261202 | conv3 | 512 | 1.39M | 0.28M | 4.89 | 1.01M | 0.44M | 2.28 | 0.73 | 1.56 | 63.9 | 53.1 | 32.0 | 32.0 | 9.74M | 6.03M | 1.61 |
| conv-20261202 | conv3 | 1024 | 4.77M | 1.12M | 4.24 | 4.01M | 1.77M | 2.26 | 0.84 | 1.57 | 64.0 | 52.9 | 32.0 | 32.0 | 38.83M | 24.12M | 1.61 |
| conv-20261202 | conv3 | 2048 | 18.97M | 4.57M | 4.15 | 16.00M | 7.08M | 2.26 | 0.84 | 1.55 | 64.0 | 54.3 | 32.0 | 32.0 | 155.23M | 96.47M | 1.61 |

Resident warps: GPGPU-Sim holds 53-54 of 64 (Vortex 64).

**Runs.** `conv-20261202/`: rows, `results.csv`, `env/`. Raw logs are not in git.
