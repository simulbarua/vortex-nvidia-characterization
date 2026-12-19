# Reproducing the results

This guide takes you from a fresh clone to every number of the project report: what to run, how
long it takes, where the recorded result is, and which numbers to expect.

Both simulators are deterministic. A rerun gives the **same cycle counts** as the recorded runs, to
the cycle, on any host. Only wall time differs.

## 1. What you need

- Docker, on x86-64 Linux or on an Apple Silicon Mac with x86-64 emulation (for example Colima
  with `--vm-type vz --vz-rosetta`).
- About 15 GB of disk for the image and its build, and 8 GB of memory (12 GB for the debug logs).
- No NVIDIA GPU, no CUDA installation and no traces. GPGPU-Sim runs the programs itself.
- `git`, `bash`, `python3` and `curl` on the host.

## 2. Set up

```bash
git clone --recurse-submodules https://github.com/simulbarua/vortex-nvidia-characterization.git
```

```bash
cd vortex-nvidia-characterization
```

Build the image `vnc-env:latest`. This downloads the Vortex toolchain (checked against
`env/vortex-toolchain-v3.0.2.sha256`) and builds both simulators:

```bash
env/build.sh
```

Check that both simulators run OpenCL programs:

```bash
env/shell.sh smoke-test
```

Make the BFS graphs that are not kept in git (a few seconds; each is checked against its sha256):

```bash
bench/rodinia/bfs/make-graphs small
```

Everything below runs from the repository root. Each driver starts one container per run and
writes `results/a100/<experiment>/<name>/`. `PAR=<n>` sets how many containers run at a time
(default 8; use the number of CPUs Docker has).

## 3. A short check first (about 20 minutes)

Run the 1 MiB triad on one and on eight SMs, on both simulators, with Vortex as shipped:

```bash
FILTER='\|(vx|gs)-triad-1m-r[12]-c[18]\|' experiments/10-multi-sm/run pilot check
```

Then on Vortex with the patched set-up code:

```bash
FILTER='\|vx-triad-1m-r[12]-c[18]\|' experiments/10-multi-sm/run pilot-patched check-patched
```

Print the tables:

```bash
python3 experiments/10-multi-sm/table.py results/a100/10-multi-sm/check
```

```bash
python3 experiments/10-multi-sm/table.py results/a100/10-multi-sm/check-patched
```

Cycles to expect (whole run, one launch):

| Run | 1 SM | 8 SMs | Speed-up |
|---|--:|--:|--:|
| A100 model (`gs-triad-1m-r1-c1`, `-c8`) | 302,717 | 39,926 | 7.58x |
| Vortex as shipped (`vx-triad-1m-r1-c1`, `-c8`) | 1,416,328 | 554,475 | 2.55x |
| Vortex, set-up code patched | 1,096,572 | 151,233 | 7.25x |

These twelve runs show the main multi-SM result: Vortex as shipped stops near 2.5x, and one change
to the kernel set-up code removes that limit.

Checked on 18 December 2026: an image built from this repository's `env/Dockerfile` with the
arguments of `env/build.sh`, on a 4-CPU x86-64 Linux server, gave all twelve runs with the same
cycle counts as the recorded runs. The test used a copy of the repository files with both
simulators at their pinned commits, not a new `git clone`.

## 4. Every result of the report

"Recorded run" is the folder under `results/a100/` that holds the rows the report used. Times are
those of the recorded runs (an 8-CPU laptop under emulation unless noted; a 4-CPU x86-64 server is
about as fast).

### One SM

| Result | Command | Time | Recorded run | Numbers to expect |
|---|---|---|---|---|
| Load latency per level (calibration) | `experiments/01-latency/run` | 20 min | `01-latency/`, `checks/repo-verify-20261127/latency` | L1 / L2 / DRAM: Vortex 32.5 / 202.3 / 291.3 cycles, A100 model 33.0 / 208.0 / 291.2 |
| Resident warps and blocks | `experiments/04-resident-warps/run` | 15 min | `04-resident-warps/rwarp-20261123-cta64` | both hold 64 warps; time steps up after 64 and 128 warps |
| Triad bandwidth, 1 KiB to 32 MiB | `experiments/02-bandwidth/run` | 4 h | `02-bandwidth/bandwidth-20261122` | bytes per cycle at 1 KiB / 32 KiB / 1 MiB / 32 MiB: Vortex 0.47 / 3.61 / 5.15 / 4.96, A100 model 5.41 / 14.54 / 16.94 / 10.95 |
| Triad-16 on 1 MiB arrays | `experiments/03-vortex-limits/run-limits` | 30 min | `03-vortex-limits/limits-20261122` | Vortex 24.4, A100 model 17.5 bytes per cycle |
| Unloaded DRAM, 96 MiB stream | `experiments/07-dram/run-bw` | 1.5 h | `07-dram/dram-bw-20261125` | Vortex 4.3 bytes per cycle with virtual memory on, 27.1 with it off; A100 model 11.9 |
| Rodinia above the L2 size | `bench/rodinia/bfs/make-graphs`, then `experiments/07-dram/run-rodinia` | 10 h | `07-dram/rodinia-dram-20261125`, `rodinia-dram2-20261125` | virtual memory on makes Vortex 1.21x slower on NW 3,072 and 1.69x on BFS 2M |
| Nine Rodinia inputs, as shipped; the split into instruction count and IPC | `experiments/05-rodinia/run`, then `python3 experiments/05-rodinia/table.py <run folder>` | 1.5 h | `05-rodinia/rodinia-baseline-20261123` | Vortex takes 2.6x to 9.8x the cycles of the A100 model |
| The same with `barrier()` fixed | `VX_LIB=bench/libs/kernel-riscv64-barrier-opt2.bc SIMS=vortex experiments/05-rodinia/run rodinia-inl` | 40 min | `05-rodinia/rodinia-baropt-20261125` | Hotspot 256: 9.21x to 4.86x; NW 512: 2.92x to 1.97x |
| Sensitivity sweep | `experiments/08-sweep/run`, then `python3 experiments/08-sweep/table.py <run folder>` | 6 h | `08-sweep/sweep-20261126` | 32 LSU lanes: triad 0.47, BFS 0.64, Hotspot 0.76 of the base cycles |
| Sweep points with `barrier()` fixed | the command below this table | 1.1 h | `08-sweep/sweep-20261126-baropt` | 99 runs |

The sweep's NW and Hotspot points on Vortex with `barrier()` fixed:

```bash
VX_LIB=bench/libs/kernel-riscv64-barrier-opt2.bc FILTER='\|vx-(nw-n512|nw-n1024|hotspot-r256)-' experiments/08-sweep/run sweep-inl
```

### One to eight SMs

All of these are parts of `experiments/10-multi-sm/run` (see
[`experiments/10-multi-sm/README.md`](experiments/10-multi-sm/README.md)). After a part finishes,
`python3 experiments/10-multi-sm/table.py results/a100/10-multi-sm/<name>` prints cycles and
speed-up.

| Result | Parts to run | Time | Recorded run (`10-multi-sm/...`) | Numbers to expect (8 SMs over 1 SM) |
|---|---|---|---|---|
| Speed-up and gap, triad and Hotspot | `pilot`, `pilot-patched` | 50 + 30 min | `multicore-pilot-20261215`, `-kfix` | triad: A100 model 7.58x, shipped 2.55x, patched 7.25x; Hotspot: 7.23x, 7.60x, 8.01x |
| Speed-up and gap, BFS 262,144, Gaussian 256, NW 2,048 | `scaling`, `scaling-patched` | 2.5 + 1.2 h | `multicore-full-20261215-scaling`, `-scaling-kfix` | BFS: 7.47x, 2.38x, 3.83x; Gaussian 256: 6.76x, 2.44x, 4.84x; NW: 4.24x, 3.83x, 3.83x |
| Hotspot with both fixes | `barrier-patched` | 10 min | `multicore-full-20261215-baropt-kfix` | Hotspot 256: 2,813,271 cycles on 1 SM, 385,107 on 8 |
| Settings that do not move the limit | `pilot-l2`, `pilot-ports`, `pilot-novm` | 15 + 30 + 10 min | `multicore-pilot-20261215-l2`, `-ports`, `-novm` | each changes a warm 8-SM triad launch by less than 1% |
| Loaded memory, 1 to 32 DRAM channels | `loaded-patched` | 6 h | `multicore-full-20261215-loaded-kfix` | warm launch on 8 SMs, Vortex / A100 model cycles: 1.07, 0.87, 0.88, 1.05, 0.80 at 32, 8, 4, 2, 1 channels |
| BFS and the data TLB, 65,536 nodes | `bfs-tlb`, `bfs-novm`, `megapages` | 15 + 10 + 10 min | `multicore-bfsdbg-20261216-tlb`, `-novm`, `multicore-chk-20261216-mega` | 16 entries 3.94x, 64 entries 5.22x, 256 entries 5.55x, virtual memory off 5.55x, 2 MiB pages 5.61x |
| BFS and the data TLB, 262,144 nodes | `tlb-bfs-large`, `bfs-novm-large` | 30 + 20 min | `multicore-tlb2-20261216-bfs`, `multicore-bfsdbg-20261216-novm262k` | 64 entries 4.52x, 256 entries 7.06x, 1,024 entries 7.13x, virtual memory off 7.20x |
| Gaussian and the cost per launch (the fit) | `scaling-patched`, `tlb-gaussian`, `triad16` | 1.2 h + 50 + 15 min | `multicore-full-20261215-scaling-kfix`, `multicore-tlb2-20261216-gaussian`, `multicore-chk-20261216-triadn` | Gaussian 256 patched: 43,477,702 / 22,909,061 / 13,591,182 / 8,990,281 cycles on 1 / 2 / 4 / 8 SMs |

### Debug logs

| Result | Command | Time | Recorded outputs (`10-multi-sm/...`) | Numbers to expect |
|---|---|---|---|---|
| The cache line that receives one store per thread | `experiments/11-debug-log/run triad` | 10 min | `multicore-pilot-20261215-dbg/l2lines-c8.txt` | on 8 SMs the line at `0x80001000` gets 98,283 of 323,089 L2 requests (30.4%) |
| BFS edge loop: where loads and stores wait | `experiments/11-debug-log/run bfs` | 1.5 h | `multicore-bfsdbg-20261216/mem-c1.txt`, `mem-c8.txt` | same cycle counts as the normal build: 1,755,967 and 470,256 |
| TLB misses per cycle at the shared TLB | `experiments/11-debug-log/run bfs-tlb` | 1.5 h | `multicore-bfsdbg-20261216/tlb-c8.txt`, `tlb-windows-c8.txt` | 176,207 misses on 8 SMs; 151 of 496 windows at 0.95 per cycle or more |

Running everything takes about two days of machine time. The short check of section 3 and the
parts `pilot`, `pilot-patched`, `bfs-tlb` and `tlb-bfs-large` (about 2.5 hours together) cover the
main multi-SM findings.

## 5. Reading a run folder

```
results/a100/10-multi-sm/<name>/
  rows/<id>.txt     one line per run: status, wall time, warp instructions, cycles
  env/              the job list, the scripts and tables as run, the Vortex profile, the
                    GPGPU-Sim config, and VERSIONS (image id, repository and simulator commits)
  configs/<setting> the GPGPU-Sim config of each setting that changes it
  raw/<id>/         simulator output (sim.log, build.log); not kept in git
```

A run id is `<vx or gs>-<program>-<setting>`: `vx` is Vortex, `gs` is GPGPU-Sim (the A100 model).
Cycles are SimX's cycle count and GPGPU-Sim's `gpu_tot_sim_cycle`. Every program checks its own
output, and a row says `PASSED` only if that check passed.

To compare a rerun with the recorded run, print the cycle counts of both:

```bash
grep -o 'cycles=[0-9]*' results/a100/10-multi-sm/{check,multicore-pilot-20261215}/rows/gs-triad-1m-r1-c8.txt
```

The two lines must show the same number.

## 6. The Vortex software variants

Three versions of the Vortex software appear in the results. The hardware model is the same in
all three, and nothing is rebuilt in the image: the drivers mount one file over another.

| Variant | What differs from upstream | How it is selected |
|---|---|---|
| as shipped | nothing | default |
| `barrier()` fixed | POCL's kernel library with `barrier()` optimized and inlinable (`bench/libs/kernel-riscv64-barrier-opt2.bc`, built by `bench/libs/barrier-lib-recipe.txt`) | `VX_LIB=bench/libs/kernel-riscv64-barrier-opt2.bc` for experiments 05 to 08; the part `barrier-patched` of experiment 10 |
| set-up code patched | four stores in `__vx_kernel_setup` made conditional (`bench/libs/kernel_main.nostore.c`; `kernel_main.orig.c` is the file as shipped) | the parts of experiment 10 marked "patched" |

Vortex hardware settings are compile-time options. A driver passes them as
`-DVX_CFG_<NAME>=<value>` on top of the profile `gpus/a100/vortex/a100_ocl.json`; the profile
`a100_ocl_novm` turns virtual memory off. The GPGPU-Sim settings are in
`gpus/a100/gpgpusim/gpgpusim.config`, which `tools/make-matched-config a100` generates from the
Vortex profile.

## 7. If something goes wrong

- **`env/build.sh` stops with `unknown flag: --platform`.** Docker did not find its build plugin
  (`docker buildx version` prints no version). Repair the Docker installation, or in
  `env/build.sh` replace `docker build` with the plugin's path followed by `build`, for example
  `/usr/libexec/docker/cli-plugins/docker-buildx build`, and add `--load` before the final `.`.
- **A row says `FAILED` and `raw/<id>/sim.log` is empty.** This happens now and then when many
  containers start together on a Mac. Run the same command again with the same name: it reruns
  only the jobs that have not passed.
- **The first Vortex run of a setting is slow.** Vortex settings are compile-time, so a run whose
  settings differ from the image's build rebuilds SimX first (3 to 5 minutes under emulation).
- **`FILTER`** is matched against the whole job line of `env/jobs.txt`, so end an id with `\|`,
  not `$`.
- **SimX prints "SIMX-MT: parallel execution disabled"** with more than one core and virtual
  memory on. The run is correct; SimX only runs on one host thread.
- **A cycle count differs.** Check `env/VERSIONS` of your run against the recorded one: the
  simulator commits must be `ccf811e1` (Vortex) and `91880c53` (GPGPU-Sim), and the Vortex
  toolchain v3.0.2.

## 8. Other experiments in this repository

`experiments/03-vortex-limits`, `04-resident-warps` and `06-vortex-knobs` hold the one-SM
follow-up tests (counters, resident warps, work-group start and barrier cost).
`experiments/09-gemm` is an exploratory SGEMM comparison; it is not used in the report.
`experiments/README.md` lists all of them.
