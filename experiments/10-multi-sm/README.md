# 10-multi-sm: the same programs on 1, 2, 4 and 8 SMs

What it measures: how run time changes when both simulators get more cores (SMs), and how the two
compare when memory is loaded. The matched one-SM configuration is kept; only the number of cores
changes.

- Vortex: `-DVX_CFG_NUM_CORES=N` on the matched profile (`a100_ocl`).
- GPGPU-Sim: the matched config with `-gpgpu_n_clusters N`.
- The L2 (40 MiB) and DRAM (32 channels) keep their full-chip values and are shared by all cores.

The experiment is split into **parts**. A part is one line of [`parts.txt`](parts.txt): a settings
table, a programs table and the Vortex software to use. One part gives one run folder.

```bash
experiments/10-multi-sm/run                    # list the parts
experiments/10-multi-sm/run pilot              # results/a100/10-multi-sm/pilot-<date>/
python3 experiments/10-multi-sm/table.py results/a100/10-multi-sm/pilot-<date>
```

Options (environment variables): `FILTER=<regex>` runs only the job lines that match, `DRY=1` writes
the job list and the GPGPU-Sim configs and runs nothing, `PAR=<n>` sets how many containers run at a
time (default 8), `IMAGE=<image>` picks the image. A rerun with the same name skips jobs that have
already passed.

## Parts

Times are those of the recorded runs: an 8-CPU laptop under x86-64 emulation, mostly 8 jobs at a time. "Patched" is the set-up
code of `bench/libs/kernel_main.nostore.c`; "inlined" is the barrier library of `bench/libs/`.

| Part | Programs | Settings | Vortex software | Runs | Time |
|---|---|---|---|--:|---|
| `pilot` | triad 1 MiB (1 and 2 launches), BFS 65,536, Hotspot 256, NW 512 and 1,024, Gaussian 64 | 1, 2, 4, 8 SMs, both simulators | as shipped | 63 | 50 min |
| `pilot-patched` | same | 1, 2, 4, 8 SMs, Vortex | patched | 28 | 30 min |
| `pilot-l2` | triad 1 MiB | 8 SMs; L1 write-back, L2 response queue, L2 MSHRs, L2 link latency, L2 banks | as shipped | 10 | 15 min |
| `pilot-ports` | triad 1 MiB, BFS 65,536 | 1 to 8 SMs with 1, 2 and 4 L2 ports per core | as shipped | 33 | 30 min |
| `pilot-novm` | triad 1 MiB, BFS 65,536 | 2, 4, 8 SMs, virtual memory off | as shipped | 9 | 10 min |
| `pilot-loaded` | Triad-16, three 32 MiB arrays | 8 SMs, 32 and 2 DRAM channels, both simulators | as shipped | 8 | 1.6 h |
| `scaling` | BFS 262,144, Gaussian 128 and 256, NW 2,048 | 1, 2, 4, 8 SMs, both simulators | as shipped | 32 | 2.5 h |
| `scaling-patched` | same | 1, 2, 4, 8 SMs, Vortex | patched | 16 | 1.2 h |
| `barrier-patched` | Hotspot 256, NW 1,024 | 1, 2, 4, 8 SMs, Vortex | patched, inlined | 8 | 10 min |
| `loaded-patched` | Triad-16, three 32 MiB arrays | 1 SM with 32 channels; 8 SMs with 32, 8, 4, 2 and 1 channels; both simulators | patched | 24 | 6 h |
| `loaded-smoke` | Triad-16, 1 MiB | 8 SMs with 8, 4 and 1 channels (a check of the settings) | patched | 6 | 5 min |
| `bfs-small` | BFS 16,384 and 32,768 | 1, 2, 4, 8 SMs, Vortex | patched | 8 | 10 min |
| `bfs-novm` | BFS 32,768 and 65,536 | 1, 2, 4, 8 SMs, virtual memory off | patched | 8 | 10 min |
| `bfs-novm-large` | BFS 262,144 | 1 and 8 SMs, virtual memory off | patched | 2 | 20 min |
| `bfs-tlb` | BFS 65,536 | data TLB 64 and 256 entries; 8 page-table walkers; shared TLB 4,096 entries; shared TLB latency 1 | patched | 7 | 15 min |
| `tlb-bfs-large` | BFS 262,144 | 1 and 8 SMs; data TLB 64, 256 and 1,024 entries | patched | 6 | 30 min |
| `tlb-gaussian` | Gaussian 256 | 1 and 8 SMs; data TLB 64 and 256 entries; virtual memory off | patched | 6 | 50 min |
| `triad16` | Triad-16, 1 MiB | 1, 2, 4, 8 SMs; data TLB 256 entries on 1 and 8 | patched | 12 | 15 min |
| `megapages` | Triad-16 1 MiB, BFS 65,536 | 1 and 8 SMs, heap on 2 MiB pages (`VORTEX_VM_MEGAPAGE_HEAP=1`) | patched | 6 | 10 min |

The BFS graphs with 16,384, 32,768 and 262,144 nodes are not in git. Make them first:

```bash
bench/rodinia/bfs/make-graphs small
```

## Files

| File | What |
|---|---|
| `run` | the driver (host side). Builds the job list, starts one container per job |
| `job` | one job. Mounts the patched set-up code or the barrier library when the part asks for it |
| `parts.txt` | the parts, and the recorded run folder of each |
| `tables/<name>-knobs.txt` | settings: `setting \| both, vx or gs \| Vortex overrides \| Vortex profile \| GPGPU-Sim edits` |
| `tables/<name>-points.txt` | programs: `name \| app folder \| options \| host sources \| minutes on Vortex \| minutes on GPGPU-Sim` |
| `table.py` | cycles, speed-up over one SM, and the warm launch (two launches minus one) of a run folder |

A job id is `<vx or gs>-<program>-<setting>`, for example `vx-bfs-g262144-c8-dtlb256`. Each job writes
one line to `rows/<id>.txt` (`status`, `wall`, `instrs`, `cycles`); the raw simulator output goes to
`raw/<id>/` and is not kept in git.

To add a part, write a settings table and a programs table in `tables/` and add a line to
`parts.txt`. The Vortex setting names are those of Vortex's `VX_config.h` without the `VX_CFG_`
prefix; the GPGPU-Sim edits are option names of `gpgpusim.config` without the leading dash,
separated by `;`.

## How the Vortex software variants are applied

Nothing in the image is rebuilt. The driver mounts a file over the one in the image:

| Variant | File mounted | Over |
|---|---|---|
| patched set-up code | `bench/libs/kernel_main.nostore.c` | `/opt/vortex-tools/pocl/share/pocl/vortex/kernel_main.c` (POCL compiles it into every kernel) |
| inlined barrier | `bench/libs/kernel-riscv64-barrier-opt2.bc` | `/opt/vortex-tools/pocl/share/pocl/kernel-riscv64.bc` |

`bench/libs/kernel_main.orig.c` is the file as shipped, for comparison:

```bash
diff bench/libs/kernel_main.orig.c bench/libs/kernel_main.nostore.c
```

## Timing

A stream program runs an initialization kernel and then the measured kernel. To time one warm
launch, the tables run each stream point with one launch and with two (`-r 1`, `-r 2`) and
`table.py` takes the difference. Rodinia programs are timed as whole runs.

Results of the recorded runs: [`results/a100/10-multi-sm/README.md`](../../results/a100/10-multi-sm/README.md).
