# Repo check (18 Dec 2026): the multi-SM driver in this repo reproduces the recorded runs

`experiments/10-multi-sm/run` (parts `pilot` and `pilot-patched`, triad 1 MiB on 1 and 8 SMs, one and
two launches), image `vnc-env:profile-test-cta64` (the image of the recorded runs). Mac, Docker
under emulation, 4 jobs at a time.

```bash
FILTER='\|(vx|gs)-triad-1m-r[12]-c[18]\|' experiments/10-multi-sm/run pilot
FILTER='\|vx-triad-1m-r[12]-c[18]\|' experiments/10-multi-sm/run pilot-patched
```

All 12 runs passed, with the same cycle counts as the recorded runs:

| Run | Vortex software | Cycles now | Recorded |
|---|---|--:|--:|
| `gs-triad-1m-r1-c1` | - | 302,717 | 302,717 (`../../10-multi-sm/multicore-pilot-20261215`) |
| `gs-triad-1m-r1-c8` | - | 39,926 | 39,926 (`../../10-multi-sm/multicore-pilot-20261215`) |
| `gs-triad-1m-r2-c1` | - | 488,418 | 488,418 (`../../10-multi-sm/multicore-pilot-20261215`) |
| `gs-triad-1m-r2-c8` | - | 64,017 | 64,017 (`../../10-multi-sm/multicore-pilot-20261215`) |
| `vx-triad-1m-r1-c1` | as shipped | 1,416,328 | 1,416,328 (`../../10-multi-sm/multicore-pilot-20261215`) |
| `vx-triad-1m-r1-c8` | as shipped | 554,475 | 554,475 (`../../10-multi-sm/multicore-pilot-20261215`) |
| `vx-triad-1m-r2-c1` | as shipped | 2,026,939 | 2,026,939 (`../../10-multi-sm/multicore-pilot-20261215`) |
| `vx-triad-1m-r2-c8` | as shipped | 828,056 | 828,056 (`../../10-multi-sm/multicore-pilot-20261215`) |
| `vx-triad-1m-r1-c1` | patched set-up code | 1,096,572 | 1,096,572 (`../../10-multi-sm/multicore-pilot-20261215-kfix`) |
| `vx-triad-1m-r1-c8` | patched set-up code | 151,233 | 151,233 (`../../10-multi-sm/multicore-pilot-20261215-kfix`) |
| `vx-triad-1m-r2-c1` | patched set-up code | 1,564,574 | 1,564,574 (`../../10-multi-sm/multicore-pilot-20261215-kfix`) |
| `vx-triad-1m-r2-c8` | patched set-up code | 216,620 | 216,620 (`../../10-multi-sm/multicore-pilot-20261215-kfix`) |

Also checked without running: for each of the 19 parts, `DRY=1 experiments/10-multi-sm/run <part>`
gives the same job list and the same GPGPU-Sim configs as the recorded run (`env/jobs.txt`,
`configs/`, after mapping the old paths to the new ones).
