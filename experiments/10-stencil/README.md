# 10 · Parboil stencil on the full A100 chip

**What.** Parboil's 7-point 3D Jacobi stencil (`bench/parboil/stencil`, kernel unchanged from Parboil as ported
in Vortex `tests/opencl`), one OpenCL source on both simulators, on the **whole chip: 108 Vortex cores / 108
GPGPU-Sim SMs**. The kernel has no `__local` memory and no barriers, the two costs that hurt Vortex most in
01-09, and at grids above the 40 MB L2 it is bound by DRAM bandwidth, which both simulators model to the same
peak (1,555 / 1,548 GB/s) and latency (291 cycles).

**Configuration** (fixes from `redo/REVIEW.md`):

| | Vortex | GPGPU-Sim |
|---|---|---|
| Config | `gpus/a100/vortex/a100_full_novm.json`: upstream `a100` (108 cores), tensor cores off, **VM off** | `gpus/a100/gpgpusim-full/` (`gpus/a100/make-full-config`): the matched config with 108 SMs and **256 L1 MSHRs** |
| Why | GPGPU-Sim has no address translation | Vortex has 64 MSHRs per bank x 4 banks = 256 |

Calibrated latencies, cache sizes and DRAM are the matched A100 values from `gpus/a100/` (see `CALIBRATION.md`).
The calibration was done on one SM; L2 and DRAM under 108 cores are not calibrated (the s128/m256 points vs l256
show how far that matters).

**Points** (`POINTS`, lines `label nx ny nz tx`; work-group = `tx` work-items):

| Label | Grid | Two grids | Where the data lives | Work-groups (tx=128) |
|---|---|---:|---|---:|
| `s128` | 128x128x32 (Parboil's own small input) | 4 MB | L2 | 3,780 |
| `m256` | 256x256x32 | 16 MB | L2 | 15,120 |
| `l256` | 256x256x128 | 64 MB | DRAM | 63,500 |

Each point runs with 1 and 2 launches; **per launch = 2 launches - 1 launch**, so set-up, copies and the first
launch's cold misses cancel, on both simulators the same way. Vortex runs once per counter class (1 core,
4 L1, 5 L2, 7 DRAM), since SimX reports one class per run; GPGPU-Sim once. 10 runs per point.

**Metrics saved** (`table.py`): every counter each simulator prints goes to `metrics/<run>.json`; `results.csv`
has per-launch cycles, warp instructions, IPC (chip and per SM), active threads per warp, resident warps per
SM, L1 and L2 accesses/misses/hit rate, DRAM read/write bytes, DRAM bandwidth (GB/s, % of peak),
effective (algorithm) bandwidth, GFLOP/s, average load and DRAM latency, thread loads/stores, branch
divergence, and the stall breakdown (Vortex: fetch/ibuf/scoreboard/operands/unit stalls, scheduler idle;
GPGPU-Sim: warp-scheduler stall/idle/scoreboard, shader memory stalls, DRAM-full and interconnect stalls).
`checks.txt` must be all OK: Vortex cycles agree across classes, GPGPU-Sim's 1-launch run equals launch 1 of
its 2-launch run, counters are cumulative, and DRAM bytes match the algorithm's bytes above the L2.

**Run** (Docker image from `env/build.sh`; from the repo root):

```bash
POINTS="s128 128 128 32 128" experiments/10-stencil/run probe     # first: times the smallest point
experiments/10-stencil/run                                        # all points -> results/a100/10-stencil/stencil-<date>/
python3 experiments/10-stencil/table.py results/a100/10-stencil/stencil-<date> --md
```

- **Resumable.** Rerun the same command (same name) after an interruption: PASSED runs are skipped; a resume
  with changed sources, configs or image stops (`env/FINGERPRINT`).
- **Short jobs.** Each run is limited to `TIME_LIMIT` (default 3600 s). If the probe shows a point would take
  longer, shrink `nz` (work scales linearly with it), not the x/y size.
- **`CHECKPOINT=git`** commits and pushes the run folder after every finished run, so a lost container loses
  at most the runs in progress.
- The first Vortex run in each container rebuilds SimX for the `a100_full_novm` profile (a few minutes).
  To skip it: `VX_PROFILE=a100_full_novm env/build.sh`.
- Raw logs are kept, gzipped (`raw/<run>/sim.log.gz`), so the table can be recomputed and audited.
- Other work-group sizes: add points with another `tx` (e.g. `m256 256 256 32 64`).

**Not yet run.** The scaffolding was tested without the simulators: the host and check on CPU OpenCL
(PASSED; a deliberately wrong kernel FAILS), and `table.py` on synthetic logs in both simulators' formats.
