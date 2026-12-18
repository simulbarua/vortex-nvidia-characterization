# Experiments

Each driver runs on the host, starts one container per job (`experiments/common/env.sh` sets up the image,
mounts and GPU), and writes `results/<gpu>/<experiment>/<name>/` (e.g. `results/a100/05-rodinia/rodinia-<date>/`) with an
`env/` record of what was run. Each experiment folder has a README.md (what it measures, how to run it);
the results of each GPU are summarised in `results/<gpu>/<experiment>/README.md`. Every driver takes
`--gpu <name>` (default `a100`, from `gpus/<name>/`) and an optional result name. `IMAGE` picks the image
(default `vnc-env:latest`), and `PAR` sets how many containers run at a time.

| Step | Driver | What it measures | Time on A100, 8 CPUs |
|---|---|---|---|
| 01 | `01-latency/run` | L1/L2/DRAM load latency, pointer chase, both simulators; suggests GPGPU-Sim knobs | ~20 min |
| 02 | `02-bandwidth/run` | BabelStream copy/mul/add/triad bandwidth, 1 work-group to DRAM sizes | ~4 h (DRAM sizes) |
| 03 | `03-vortex-limits/run-limits`, `run-perf` | Vortex streaming limits: one-setting tests, perf counters (`perf-table.py`, `trace-profile.py`) | ~30 min each |
| 04 | `04-resident-warps/run`, `run-wgcost` | resident warps and work-group limits; work-group start and barrier cost | ~15 min, ~10 min |
| 05 | `05-rodinia/run` | Rodinia BFS/NW/Hotspot/Gaussian, L2-resident (`table.py`, `compare.py`) | ~1.5 h |
| 06 | `06-vortex-knobs/run` | Vortex one-setting tests on Rodinia points | ~30 min |
| 07 | `07-dram/run-bw`, `run-rodinia` | DRAM bandwidth (TLB, VM off); DRAM-sized Rodinia inputs | ~1.5 h; ~10 h (GPGPU-Sim BFS 2M) |
| 08 | `08-sweep/run` | one-setting sensitivity sweep, both simulators (`table.py`, `compare.py`) | ~6 h (421 runs) |
| 09 | `09-gemm/run` | SGEMM naive and tiled, N=128-512, both simulators; Vortex lane and barrier variants (`table.py`). Exploratory; not used in the report | ~20 min (N≤256, 4 CPUs); N=512 ~1 h |
| 10 | `10-multi-sm/run <part>` | the same programs on 1, 2, 4 and 8 SMs, both simulators; Vortex as shipped and with the patched set-up code; TLB settings; loaded memory with 1 to 32 DRAM channels (`table.py`) | 5 min to 6 h per part; ~16 h for all 19 parts |
| 11 | `11-debug-log/run <log>` | SimX debug logs on 1 and 8 SMs and the scripts that read them: L2 requests per line, where a warp waits, TLB misses per cycle | ~10 min (triad); ~1.5 h per BFS log |

Examples:

```bash
experiments/05-rodinia/run                                   # A100, results/a100/05-rodinia/rodinia-<date>/
python3 experiments/05-rodinia/table.py results/a100/05-rodinia/rodinia-<date>
VX_LIB=bench/libs/kernel-riscv64-barrier-opt2.bc SIMS=vortex experiments/05-rodinia/run rodinia-inl
experiments/08-sweep/run --gpu h100                          # after tools/new-gpu h100 and tools/calibrate h100 --apply
experiments/10-multi-sm/run pilot                            # 1, 2, 4, 8 SMs; `run` alone lists the parts
```

[`../REPRODUCE.md`](../REPRODUCE.md) lists, for every result, the command, the time and the numbers to expect.

The table scripts read the raw logs under `<run>/raw/`, which stay on the machine that ran them (not in
git); `rows/` keeps one summary line per run. A sweep resumed under the same name checks that its
inputs (image, `gpus/<gpu>/` files, `VX_LIB`) have not changed (`env/FINGERPRINT`).

`common/` holds the scripts that run inside the container (one run each: `rodinia-one`, `sweep-one`,
`sweep-chase`, `rwarp-one`, `stream-bandwidth`, `chase-latency`) and `env.sh`.

Vortex settings: `CONFIGS="-DVX_CFG_<NAME>=<v> ..."` (or `VXCFG=NAME=v,...` in the sweep) on top of the
GPU's profile; `PROFILE=<overlay>` picks another profile. Vortex counters: `VORTEX_PROFILING=<class>`
(1 core, 4 dcache, 5 L2, 7 memory). A run whose settings differ from the last build rebuilds SimX first
(3-5 min under emulation).
