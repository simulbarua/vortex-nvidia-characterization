# Resident-warp test: Vortex a100_ocl vs GPGPU-Sim A100_VX1C (22 Nov 2026)

Run 2026-11-22 21:33 to 21:46 UTC on the build server (4 vCPU), image `vnc-env:profile-test`.
All 82 points (41 launch shapes x 2 simulators) passed the host's output check. Sources, scripts,
configs and versions: `env/`. Per-point table: `results.csv`. Raw runs: `raw/`.

**Update 23 Nov 2026:** GPGPU-Sim's 32-CTA limit was raised to 64 to match Vortex
(`../rwarp-20261123-cta64/SUMMARY.md`). With it, 32-item work-groups also run in 3 waves with 64
warps on GPGPU-Sim; all other points are unchanged to the cycle. The tables below are the 22 Nov run.

## Short answer
- **Both simulators keep 64 warps resident on one core/SM**: the time steps up exactly after 64 and
  128 launched warps, and each simulator's occupancy counter levels off at 64.
- **Limits from `__local` memory match exactly**: both fit floor(164 KB / bytes per work-group)
  work-groups (22 KB: 7, 24 KB: 6, 32 KB: 5, 40 KB: 4, 48 KB: 3).
- **One limit differs: work-groups of one warp.** GPGPU-Sim (like the A100) holds at most 32
  work-groups per SM, so with 32-item work-groups only 32 warps are resident and the run takes 6 waves.
  Vortex has no work-group count limit below its 64 warp slots: 64 warps, 3 waves.
- **Barriers do not limit residency** on either simulator (Vortex has 16 hardware barriers, but 96
  two-warp work-groups still ran in 3 waves), but **a barrier with a global-memory fence is expensive on
  Vortex** (about 120k extra cycles per launch with 192 warps; see `../rwarp-20261122-barrier/`).

## Method
- Kernel `env/kernel.cl` (our own): every warp follows its own chain of dependent global loads, and
  all 32 lanes load the same address. That keeps the run latency-bound (one request per warp per step), so
  resident warps overlap completely and warps beyond the limit wait for a free slot: the time is
  about (number of waves) x (one wave). Chain elements are 128 B apart (one cache line on both),
  131 elements per warp (odd, see below), each loaded once per run.
- Chase cycles = cycles(128 steps) - cycles(64 steps), two processes; launch, dispatch and the end
  code cancel. "Waves" = chase cycles / chase cycles of one full wave (8 work-groups of 256 = 64 warps).
- Occupancy counters: Vortex `VORTEX_PROFILING=1` scheduler "occupancy" (average active warps);
  GPGPU-Sim `gpu_occupancy` x 64. Both are averages over the run, so a partly filled last wave pulls
  them below the resident limit. GPGPU-Sim also prints its computed limit ("CTA/core = N, limited by").
- Limits in the code: Vortex SimX `cta_dispatcher.cpp` admits a work-group if a warp slot (64) and a
  local-memory slot (164 KB / bytes per work-group, 64 B aligned) are free; no register or
  work-group count limit. GPGPU-Sim `shader.cc max_cta()`: min of 2048 threads, 32 CTAs, 64K
  registers (kernel uses 18-20, not limiting here), 164 KB shared memory.

## A. Warp-count staircase (work-group 256 = 8 warps)

| Work-groups | Warps launched | GPGPU-Sim chase cycles | GPGPU-Sim waves | GPGPU-Sim avg warps | Vortex chase cycles | Vortex waves | Vortex avg warps |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 8 | 14,720 | 1.00 | 8.00 | 15,554 | 0.86 | 7.9 |
| 2 | 16 | 14,720 | 1.00 | 15.98 | 15,607 | 0.86 | 15.9 |
| 4 | 32 | 14,720 | 1.00 | 31.93 | 16,379 | 0.90 | 31.8 |
| 6 | 48 | 14,714 | 1.00 | 47.84 | 16,828 | 0.93 | 47.5 |
| 8 | 64 | 14,747 | 1.00 | 63.71 | 18,169 | 1.00 | 63.3 |
| 9 | 72 | 29,456 | 2.00 | 36.27 | 33,435 | 1.84 | 42.7 |
| 12 | 96 | 29,453 | 2.00 | 48.02 | 34,684 | 1.91 | 50.6 |
| 16 | 128 | 29,475 | 2.00 | 63.77 | 36,537 | 2.01 | 63.4 |
| 17 | 136 | 44,207 | 3.00 | 45.57 | 51,372 | 2.83 | 50.1 |
| 20 | 160 | 44,156 | 2.99 | 53.34 | 52,036 | 2.86 | 55.3 |
| 24 | 192 | 44,202 | 3.00 | 63.73 | 54,662 | 3.01 | 63.4 |

All 24 points are in `results.csv`. GPGPU-Sim's wave time does not depend on how many warps share it
(230 cycles per step). Vortex's grows from 243 to 284 cycles per step between 8 and 64 warps (+17%),
so a partly filled wave on Vortex costs less than a full one and its wave counts are not whole
numbers; the steps are still exactly at 64 and 128 warps.

## B. Work-group size (192 warps launched)

| Work-group size | Work-groups | GPGPU-Sim limit (printed) | GPGPU-Sim waves | Vortex waves | With barrier: GPGPU-Sim / Vortex waves |
|---:|---:|---|---:|---:|---:|
| 32 | 192 | 32 CTAs (cta_limit) = 32 warps | **5.99** | **3.02** | 5.99 / 3.32 |
| 64 | 96 | 32 CTAs (threads, cta_limit) = 64 warps | 3.00 | 3.00 | 3.00 / 2.88 |
| 128 | 48 | 16 CTAs (threads) | 2.99 | 3.01 | 3.00 / 3.04 |
| 256 | 24 | 8 CTAs (threads) | 3.00 | 3.01 | 3.00 / 2.98 |
| 512 | 12 | 4 CTAs (threads) | 3.00 | 3.00 | 3.01 / 2.74 |
| 1024 | 6 | 2 CTAs (threads) | 3.00 | 3.00 | 3.00 / 2.82 |

The barrier variant ends with `barrier(CLK_GLOBAL_MEM_FENCE)`. On Vortex the fence adds a large
cost after the chase that is the same in both step counts, so it cancels here, but it shifts when
the next wave starts and makes those wave counts less exact (2.7-3.3).

## C. `__local` memory per work-group (work-group 256, 24 work-groups = 192 warps)

| `__local` per work-group | Expected work-groups resident (164 KB / size, max 8) | GPGPU-Sim limit (printed) | GPGPU-Sim avg warps | Vortex avg warps | Expected avg warps | GPGPU-Sim waves | Vortex waves |
|---:|---:|---|---:|---:|---:|---:|---:|
| 0 | 8 | 8 (threads) | 63.73 | 63.4 | 64 | 3.00 | 3.01 |
| 16 KB | 8 (10 by memory) | 8 (threads) | 63.44 | 63.7 | 64 | 2.92 | 3.01 |
| 22 KB | 7 | 7 (shmem) | 48.08 | 49.2 | 48 (3 waves of 56 + 1 of 24) | 4.01 | 3.78 |
| 24 KB | 6 | 6 (shmem) | 47.85 | 47.8 | 48 | 4.06 | 3.69 |
| 32 KB | 5 | 5 (shmem) | 38.27 | 38.3 | 38.4 (4 x 40 + 1 x 32) | 5.04 | 4.56 |
| 40 KB | 4 | 4 (shmem) | 31.93 | 31.9 | 32 | 6.02 | 5.46 |
| 48 KB | 3 | 3 (shmem) | 23.97 | 23.9 | 24 | 8.00 | 7.18 |

Both average-warp counts match the expected values from the 164 KB limit to within 1.2 warps.
Vortex's wave counts are lower than the number of waves because its waves of 24-56 warps are
cheaper than the 64-warp reference wave (section A); 48 KB is 8 waves of 24 warps on Vortex too
(8 x ~16.3k = 130k chase cycles, measured 130,501).

## Observations
1. Matched: 64 resident warps, the shared/local-memory limit, and the thread limit (2048 = 64 warps)
   for work-groups of 64 to 1024 items.
2. Not matched: GPGPU-Sim's 32-CTA-per-SM limit (an A100 limit) has no counterpart in the Vortex
   a100 profile. Kernels with work-groups of 32 items or fewer get twice the resident warps on
   Vortex. Rodinia kernels with small work-groups (NW uses 16) fall in this case. A smaller work-group
   than 32 items was not tested.
3. Not tested but visible in the code: GPGPU-Sim limits residency by registers per thread; Vortex
   has a full register file per warp slot, so register-heavy kernels would keep 64 warps on Vortex and
   fewer on GPGPU-Sim.
4. Per-step time (GPGPU-Sim 230, Vortex 243-284 cycles) is not compared: each step also runs the
   loop and index arithmetic, which differ between the two compilers, and where the chain sits after the
   host copy was not checked (Vortex's L2 counters show read misses for it). Only wave counts and
   occupancy are compared.
5. First attempt (`../rwarp-20261122-p128/`, 128 elements per warp = 16 KB apart): GPGPU-Sim's L1
   picks the set straight from the address bits (256 sets x 128 B), so half of the warps hit the same
   6-way set at each step and stalled (about 70,000 LINE_ALLOC_FAIL at 64 warps); its time then grew within
   a wave. Vortex was not affected. Odd spacing (131 elements) removed it; that run is kept only as
   a record of the effect.

## Not covered
- Work-groups smaller than 32 items, and register-heavy kernels (observation 3).
- More than one core, and ITEMS/2-D work-group shapes.
- Whether the 32-CTA limit should be added to the Vortex side or removed from GPGPU-Sim: the A100
  has it, the Vortex a100 profile does not.

## Files
- `results.csv`: one row per point (cycles for 64 and 128 steps, chase cycles, average warps, GPGPU-Sim limit).
- `env/`: `kernel.cl`, `main.cc`, `rwarp-one`, `rwarp-sweep`, `jobs.txt`, `a100_ocl.json`, `gpgpusim.config`, `VERSIONS`.
- `raw/`: every run (`sim.log`, `time.log`).
- `../rwarp-20261122-barrier/`: Vortex barrier/fence cost check. `../rwarp-20261122-p128/`: first attempt (L1 set conflict on GPGPU-Sim).
