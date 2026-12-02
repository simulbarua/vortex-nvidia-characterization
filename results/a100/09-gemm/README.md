# A100 · 09 GEMM, SGEMM naive and tiled (2 Dec 2026)

What and how: `experiments/09-gemm/README.md`. 17 runs, all passed their own result check.

**Setup.** SGEMM from Vortex's `tests/opencl`, kernel code unchanged (`bench/gemm`), on one core / one
SM with the matched a100 configuration. `sgemm`: naive, 16×16 work-groups (host option `-l 16`;
upstream uses 1×1). `sgemm2`: tiled with static `__local`, upstream `TILE_SIZE=4` (16-thread
work-groups, two barriers per tile). Vortex variants: `inl` = `barrier()` inlined
(`bench/libs/kernel-riscv64-barrier-opt2.bc`), `alu32` = ALU/FPU lanes 16→32, `lsu32` = LSU lanes 8→32.
All inputs fit in the 40 MB L2 (N=512: 3 MB). Wall time on a 4-CPU x86_64 host, 2-4 runs at a time.

| App | N | Simulator (variant) | Cycles | Warp instructions | IPC | VX/GS cycles | Wall (s) | Check |
|---|---:|---|---:|---:|---:|---:|---:|---|
| sgemm | 128 | Vortex | 361,611 | 501,184 | 1.386 | 1.48 | 12 | PASSED |
| sgemm | 128 | GPGPU-Sim | 244,216 | 574,976 | 2.354 |  | 22 | PASSED |
| sgemm | 256 | Vortex | 3,527,533 | 3,815,360 | 1.082 | 1.62 | 86 | PASSED |
| sgemm | 256 | GPGPU-Sim | 2,180,054 | 4,528,128 | 2.077 |  | 192 | PASSED |
| sgemm | 512 | Vortex | 28,636,422 | 29,917,120 | 1.045 | 1.65 | 634 | PASSED |
| sgemm | 512 | GPGPU-Sim | 17,339,401 | 35,938,304 | 2.073 |  | 1,320 | PASSED |
| sgemm2 | 128 | Vortex | 2,683,023 | 1,955,776 | 0.729 | 4.36 | 51 | PASSED |
| sgemm2 | 128 | Vortex (inl) | 2,052,538 | 1,165,248 | 0.568 | 3.33 | 31 | PASSED |
| sgemm2 | 128 | GPGPU-Sim | 615,896 | 921,600 | 1.496 |  | 40 | PASSED |
| sgemm2 | 256 | Vortex | 25,916,640 | 15,138,752 | 0.584 | 5.27 | 362 | PASSED |
| sgemm2 | 256 | Vortex (inl) | 22,122,374 | 8,830,912 | 0.399 | 4.50 | 229 | PASSED |
| sgemm2 | 256 | Vortex (alu32) | 25,951,810 | 15,138,752 | 0.583 | 5.28 | 308 | PASSED |
| sgemm2 | 256 | Vortex (lsu32) | 23,274,947 | 15,138,752 | 0.650 | 4.74 | 334 | PASSED |
| sgemm2 | 256 | GPGPU-Sim | 4,913,654 | 7,225,344 | 1.470 |  | 317 | PASSED |
| sgemm2 | 512 | Vortex | 205,082,553 | 119,250,880 | 0.581 | 5.26 | 2,647 | PASSED |
| sgemm2 | 512 | Vortex (inl) | 176,764,833 | 68,853,696 | 0.390 | 4.53 | 1,975 | PASSED |
| sgemm2 | 512 | GPGPU-Sim | 38,978,348 | 57,212,928 | 1.468 |  | 2,289 | PASSED |

Warp instructions are RISC-V on Vortex and PTX on GPGPU-Sim, so their ratio is not an efficiency ratio.
VX/GS cycles divides by the GPGPU-Sim run of the same app and N.

**Result.**

- **Naive GEMM gives the smallest gap measured so far: Vortex 1.48-1.65x slower**, against 2.6-9.8x on
  Rodinia (`05-rodinia`). Vortex runs fewer warp instructions than GPGPU-Sim (0.83-0.87x) but at half the
  IPC (1.05-1.39 vs 2.07-2.35); its scheduler stalls are 95-100% scoreboard (waiting on load results).
- **Tiled sgemm2 widens the gap to 4.4-5.3x** (shipped library), in Hotspot's range. With 4×4 tiles it is
  slower than the naive kernel on both simulators (16-thread work-groups fill half a warp; two barriers
  per 4-step tile). Vortex runs 2.1x GPGPU-Sim's warp instructions. At N=256 it does 25.8M thread stores
  with the shipped `barrier()` and 8.9M inlined, close to the kernel's 8.4M `__local` stores.
- **Inlining `barrier()` cuts Vortex cycles 14-24%** (gap 3.33-4.53x), less than Hotspot's ~50%, and
  removes 40-42% of the warp instructions.
- **ALU/FPU lanes still do not matter: 16→32 gives 1.00x** (+0.1%), as on Rodinia (0.96-1.02x).
  LSU lanes 8→32 give 0.90x (Rodinia 0.47-0.98x). At these sizes GEMM on Vortex is limited by load
  latency and issue, not ALU/FPU width.
- The gap grows with N up to 256 and then levels off (naive 1.48→1.62→1.65, tiled 4.36→5.27→5.26).

**Comparable counters, Vortex vs GPGPU-Sim** (base points; `gemm-108sm-*` = full chip).
Counters that measure the same thing on both simulators (`experiments/09-gemm/compare.py`; pairs as in
`05-rodinia` SUMMARY): warp instructions (RISC-V / PTX), IPC, resident warps (Vortex scheduler occupancy /
GPGPU-Sim `gpu_tot_occupancy` × 64), active threads per warp (Vortex `simt_util` / GPGPU-Sim
`gpu_tot_sim_insn` per warp instruction), per-thread loads+stores (Vortex core loads+stores / GPGPU-Sim global +
shared + kernel-argument instructions). L1/L2 hit rates are not paired (different line formats and counting),
and the Vortex cache counters were not collected (one counter group per run). Full table: `results.csv`.

| Run | App | N | Cycles VX | Cycles GS | VX/GS | Warp instr. VX | Warp instr. GS | VX/GS | IPC VX | IPC GS | Resident warps VX | GS | Active threads/warp VX | GS | Thread ld+st VX | GS | VX/GS |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| gemm-20261202 | sgemm | 128 | 0.36M | 0.24M | 1.48 | 0.50M | 0.57M | 0.87 | 1.39 | 2.35 | 63.9 | 63.7 | 32.0 | 30.1 | 4.54M | 4.28M | 1.06 |
| gemm-20261202 | sgemm | 256 | 3.53M | 2.18M | 1.62 | 3.82M | 4.53M | 0.84 | 1.08 | 2.08 | 63.8 | 64.0 | 32.0 | 30.1 | 34.84M | 33.88M | 1.03 |
| gemm-20261202 | sgemm2 | 128 | 2.68M | 0.62M | 4.36 | 1.96M | 0.92M | 2.12 | 0.73 | 1.50 | 63.8 | 63.8 | 16.0 | 16.0 | 11.00M | 6.37M | 1.73 |
| gemm-20261202 | sgemm2 | 256 | 25.92M | 4.91M | 5.27 | 15.14M | 7.23M | 2.10 | 0.58 | 1.47 | 63.9 | 63.6 | 16.0 | 16.0 | 85.87M | 50.66M | 1.70 |
| gemm-n512-20261202 | sgemm | 512 | 28.64M | 17.34M | 1.65 | 29.92M | 35.94M | 0.83 | 1.04 | 2.07 | 63.9 | 64.0 | 32.0 | 30.1 | 273.45M | 269.75M | 1.01 |
| gemm-n512-20261202 | sgemm2 | 512 | 205.08M | 38.98M | 5.26 | 119.25M | 57.21M | 2.08 | 0.58 | 1.47 | 1.1 | 63.9 | 16.0 | 16.0 | 678.97M | 403.96M | 1.68 |
| gemm-108sm-test | sgemm | 256 | 0.17M | 0.06M | 2.66 | 4.07M | 4.53M | 0.90 | 23.59 | 69.96 | 19.3 | 18.9 | 32.0 | 30.1 | 35.98M | 33.88M | 1.06 |
| gemm-108sm-test | sgemm2 | 256 | 0.40M | 0.07M | 6.02 | 15.65M | 7.23M | 2.17 | 38.96 | 108.20 | 36.8 | 37.3 | 16.0 | 16.0 | 87.03M | 50.66M | 1.72 |
| gemm-108sm-n512 | sgemm2 | 512 | 6.19M | 0.59M | 10.42 | 120.12M | 57.21M | 2.10 | 19.41 | 96.33 | 61.8 | 62.8 | 16.0 | 16.0 | 680.94M | 403.96M | 1.69 |

- **Naive sgemm does no extra memory work on Vortex**: per-thread loads+stores are 1.01-1.06x GPGPU-Sim's
  and warp instructions 0.83-0.90x, so its gap is IPC alone (about half). sgemm2 does 1.7x the loads+stores
  and 2.1x the warp instructions, and conv3 1.6x and 2.3x: extra memory work goes with the larger gaps.
- Vortex sgemm2 at N=512 reports 1.1 resident warps (log: `occupancy=1.1`) against 63.9 at N=128-256; most
  likely a counter overflow in that long run (inferred), not a real drop.

**Full chip: 108 SMs / 108 Vortex cores** (`GS_CONFIG=gpus/a100/gpgpusim-108sm VXCFG_ALL=NUM_CORES=108`).
Only the core count changes; caches, latencies, the 40 MB L2 and 32 memory channels stay matched. The
single-SM calibration does not cover shared-L2 or DRAM contention across 108 cores.

| App | N | Simulator | Cycles | Warp instructions | IPC | VX/GS cycles | Speedup vs 1 core | Wall (s) | Check |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|
| sgemm | 256 | Vortex | 172,416 | 4,067,328 | 23.59 | 2.66 | 20.5x | 456 | PASSED |
| sgemm | 256 | GPGPU-Sim | 64,727 | 4,528,128 | 69.96 |  | 33.7x | 346 | PASSED |
| sgemm2 | 256 | Vortex | 401,679 | 15,650,816 | 38.96 | 6.02 | 64.5x | 962 | PASSED |
| sgemm2 | 256 | GPGPU-Sim | 66,775 | 7,225,344 | 108.20 |  | 73.6x | 425 | PASSED |
| sgemm2 | 512 | Vortex | 6,188,001 | 120,120,576 | 19.41 | 10.42 | 33.1x | 10,664 | PASSED |
| sgemm2 | 512 | GPGPU-Sim | 593,945 | 57,212,928 | 96.33 |  | 65.6x | 3,853 | PASSED |

- **The gap widens on the full chip**: naive 1.62x → 2.66x at N=256; tiled 5.27x → 6.02x at N=256 and
  5.26x → **10.42x** at N=512. Vortex gains less from 108 cores than GPGPU-Sim (tiled N=512: 33.1x vs 65.6x;
  naive N=256: 20.5x vs 33.7x).
- At N=512 tiled, Vortex's average load latency rises 6.4x from one core to 108 (8.8 → 56.4 cycles) and its
  scheduler is idle 96% of cycles; GPGPU-Sim's average memory latency rises 2.1x (202 → 417). Both feel
  the shared L2, Vortex much more (inferred from these averages; L2 queueing was not traced).
- Vortex's naive-sgemm load latency doubles (65 → 125 cycles), consistent with 108 cores sharing the L2
  (inferred). Each Vortex core also runs its own start-up, so warp instructions rise 3-7%.
- Naive sgemm at N=256 has 256 work-groups for 108 SMs (about 2.4 each), so neither simulator fills the chip;
  larger N is the better full-chip test.

**Runs.**

| Folder | What |
|---|---|
| `gemm-20261202/` | N=128 and 256, both simulators, plus the Vortex `inl`, `alu32` and `lsu32` points: `results.csv`, rows, `env/` |
| `gemm-108sm-test/` | full chip (108 SMs / cores), N=256, both simulators |
| `gemm-108sm-n512/` | full chip, tiled sgemm2 N=512, both simulators |
| `gemm-n512-20261202/` | N=512, both simulators, plus Vortex `inl` (relaunched after a container restart; `env/jobs.txt`) |

Raw logs are not in git; `rows/` holds one line per run.
