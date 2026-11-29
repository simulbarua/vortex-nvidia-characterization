# Repo check (27 Nov 2026): the reorganised drivers reproduce the A100 results

Drivers from this repo (`experiments/`, `gpus/a100`, generated `gpgpusim.config`), image
`vnc-env:profile-test-cta64` (the image of the 23-26 Nov runs; the repo's `env/Dockerfile` builds the same
sources but has not been rebuilt and compared). Mac, Docker under emulation, 8 CPUs. 03:13-03:51 UTC.

Same cycles as the original runs in every case:

| Run (driver) | Cycles / latency now | Original (folder) |
|---|---:|---:|
| Vortex NW 512 (`08-sweep`) | 3,956,348 | 3,956,348 (`../../08-sweep/sweep-20261126`) |
| GPGPU-Sim NW 512 | 1,355,580 | 1,355,580 |
| Vortex Hotspot 256 | 5,475,917 | 5,475,917 |
| GPGPU-Sim Hotspot 256 | 594,577 | 594,577 |
| Vortex triad 1 MiB, 1 / 2 launches | 1,416,328 / 2,026,939 | same |
| GPGPU-Sim triad 1 MiB, 1 / 2 launches | 302,717 / 488,418 | same |
| Vortex NW 512, VM off | 3,653,678 | 3,653,678 |
| Pointer chase, no L2 warm pass, Vortex / GPGPU-Sim (L1/L2/DRAM) | 32.5/191.4/291.3, 33.0/202.5/291.2 | same |
| Vortex NW 512, inlined barrier (`05-rodinia`, `VX_LIB`) | 2,665,739 | 2,665,739 (`../../05-rodinia/rodinia-baropt-20261125`) |
| Latency (`01-latency`), Vortex / GPGPU-Sim (L1/L2/DRAM) | 32.5/202.3/291.3, 33.0/208.0/291.2 | same (21 Nov calibration) |

`latency/table.md` also shows what `tools/calibrate` would suggest: l2_rop 160 and dram 42 (from 166 / 36)
would close the 6-cycle L2 gap. Not applied; the A100 results keep 166 / 36.
