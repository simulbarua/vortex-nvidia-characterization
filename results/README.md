# Results

One folder per GPU (`results/<gpu>/`), holding that GPU's report (`REPORT.md`), its step-by-step results
(`RESULTS.md`) and an index (`README.md`); one folder per experiment inside it (`01-latency` … `11-debug-log`, the
same names as `experiments/`, plus `checks/`), and one folder per run inside that. The drivers write
`results/<gpu>/<experiment>/<name>/`. Each experiment folder has a README.md: what was found, and a
table of its runs. Each run folder keeps its write-up (SUMMARY.md, FINDINGS.md or README.md), its per-run rows and CSV tables, and `env/`: the
scripts, Vortex profile, GPGPU-Sim config and versions exactly as run. Raw simulator logs are not in
git (about 225 MB of logs for the A100 runs), so `raw/...`, `raw-logs*.tar.gz`, trace folders and the
`vx-trace-*`, `vx-knobs-*`, `wgcost-*` folders named in older write-ups exist only on the machines that
ran them. The table scripts (`table.py`, `perf-table.py`) read those raw logs; `rows/` keeps a one-line
summary per run, and the CSVs and tables here are the scripts' output from the raw logs.

The A100 runs (20-26 Nov 2026) were made before the code moved into this repo. Their `env/` copies
use the old test-folder layout:

| Old path (in `env/` and the write-ups) | Now |
|---|---|
| `results/<run>` | `results/a100/<experiment>/<run>` (table below) |
| `ubench/<driver>` | `experiments/<step>/run*` (table below) |
| `ubench/<app>/`, `rodinia/<app>/` | `bench/ubench/<app>/`, `bench/rodinia/<app>/` |
| `configs/A100_VX1C` (`make_a100_vx.sh 1 29 166 36`) | `gpus/a100/gpgpusim/` (`tools/make-matched-config a100`, same options) |
| `vortex/profiles/a100_ocl.json`, `vortex-profiles/*.json` | `gpus/a100/vortex/` |
| `diag/kernel-riscv64-barrier-opt2.bc` | `bench/libs/` (copies in `env/` replaced by a `.sha256` note) |
| image `vnc-env:profile-test-cta64` | `env/Dockerfile` (same sources; the repo image has not been rebuilt and compared yet) |
| `env/Dockerfile.cta64`, `env/0002-max-cta-per-shader-64.patch` | `env/Dockerfile`, `env/patches/gpgpu-sim/0002-max-cta-per-shader-64.patch` |
| `downloads/vortex-toolchain-v3.0.2.sha256` | `env/vortex-toolchain-v3.0.2.sha256` |
| `<server-test-dir>`, `<mac-test-dir>` in `env/jobs.txt` | the old test folder on the build server and on the Mac (host paths replaced) |

Runs up to 22 Nov used image `vnc-env:profile-test` and a config with 32 CTAs per SM
(`A100_VX1C-cta32`); from 23 Nov, 64 CTAs per SM (GPGPU-Sim patch 0002), as `gpus/a100` now has.
That limit changed only the 32-item resident-warp points (`rwarp-20261123-cta64`).

## A100 runs

| Folder | What | Driver now |
|---|---|---|
| `01-latency/` | 21 Nov latency calibration (numbers in the README; the run is in `results/a100/RESULTS.md`) | `experiments/01-latency/run`, `tools/calibrate` |
| `02-bandwidth/bandwidth-20261122` | BabelStream bandwidth, L1/L2/DRAM | `experiments/02-bandwidth/run` |
| `03-vortex-limits/limits-20261122`, `vxperf-20261122` | why Vortex streaming is slow: one-setting tests, counters | `experiments/03-vortex-limits/run-limits`, `run-perf` |
| `04-resident-warps/rwarp-20261122`, `-p128`, `-barrier`, `rwarp-20261123-cta64` | resident warps, work-group limits, barrier cost | `experiments/04-resident-warps/run` |
| `05-rodinia/rodinia-timing` | run-time estimates used to pick the Rodinia inputs | (one-off) |
| `05-rodinia/rodinia-baseline-20261123` | Rodinia BFS/NW/Hotspot/Gaussian, L2-resident | `experiments/05-rodinia/run` |
| `05-rodinia/rodinia-baropt-20261125` | Rodinia on Vortex with the inlined barrier | `VX_LIB=bench/libs/... SIMS=vortex experiments/05-rodinia/run` |
| `06-vortex-knobs/rodinia-followup-20261124` | where Vortex loses cycles in Hotspot and NW | `experiments/06-vortex-knobs/run`, `diag/`, `04-resident-warps/run-wgcost` |
| `07-dram/dram-bw-20261125` | DRAM bandwidth, TLB effect | `experiments/07-dram/run-bw` |
| `07-dram/rodinia-dram-20261125`, `rodinia-dram2-20261125`, `-mac` | DRAM-sized Rodinia inputs (two queues, one job moved to a second host) | `experiments/07-dram/run-rodinia` (one queue) |
| `08-sweep/sweep-20261126` | one-setting sensitivity sweep, both simulators | `experiments/08-sweep/run` |
| `08-sweep/sweep-20261126-baropt` | the sweep's NW/Hotspot points on Vortex with the inlined barrier | `VX_LIB=... FILTER=... experiments/08-sweep/run` |
| `checks/mac-verify-20261125` | second host gives the same cycles as the first | (check only) |
| `checks/repo-verify-20261127` | the repo's drivers rerun 11 sweep points, Rodinia NW 512 (inlined) and the latency test: same cycles | (check only) |
| `09-gemm/gemm-20261202`, `gemm-n512-20261202` | SGEMM, naive and tiled (exploratory; not used in the report) | `experiments/09-gemm/run` |
| `10-multi-sm/multicore-*` (19 folders, 15-16 Dec) | 1 to 8 SMs: scaling, the set-up patch, TLB settings, loaded memory. Index and old names: `a100/10-multi-sm/README.md` | `experiments/10-multi-sm/run <part>` |
| `10-multi-sm/multicore-pilot-20261215-dbg`, `multicore-bfsdbg-20261216` | outputs of the debug-log scripts (the logs are not in git) | `experiments/11-debug-log/run <log>` |

New runs from `experiments/04-resident-warps/run-wgcost` go to `04-resident-warps/`; the A100 one was part of
the Rodinia follow-up and is in `06-vortex-knobs/`.
