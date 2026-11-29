# DRAM bandwidth of one core / one SM (25 Nov 2026)

Question: does GPGPU-Sim's DRAM model need calibrating to Vortex's (Ramulator2 HBM2) before running
inputs larger than the 40 MB L2?

## Setup
- Image `vnc-env:profile-test-cta64`, Vortex profile `a100_ocl`, GPGPU-Sim config `configs/A100_VX1C`
  (same as the Rodinia baseline). Script `env/dram-bw`, kernel and host in `env/kernel.cl`, `env/main.cc`.
- Kernel: the diagnostic `triad_n` from the limits study (`a[i] = b[i] + s * c[i]`, 16 elements per
  work-item, work-group 256, float), so that Vortex's per-work-group cost does not dominate. This is
  **not** a BabelStream kernel.
- 32 MiB per array (96 MiB in all, larger than the 40 MB L2): every launch streams from DRAM.
  Per launch = cycles(2 launches) - cycles(1 launch); bytes per launch = 3 x 8,388,608 x 4 B = 100.7 MB.
- Vortex counters: class 5 (L2) and each run's `ramulator.stats.log` (32 one-channel instances, summed).
  GPGPU-Sim: its own L2 and DRAM statistics.

## Result

| Run | Cycles per launch | B per cycle | L2 reference (1 MiB per array) | L2 to DRAM drop |
|---|---:|---:|---:|---:|
| GPGPU-Sim | 8,436,406 | 11.93 | 17.50 (limits study) | 1.47x |
| Vortex a100 profile | 23,294,284 | 4.32 | 24.43 (limits study) | 5.65x |
| Vortex, 32 LSU lanes | 37,473,700 | 2.69 | 17.66 (this run) | 6.57x |
| Vortex, virtual memory off (`a100_ocl_novm`) | 3,719,896 | **27.06** | | |

GPGPU-Sim moves the DRAM stream 2.76x faster per cycle than Vortex. For comparison, BabelStream triad
(1 element per work-item) at 32 MiB gave 10.95 and 4.96 (`results/bandwidth-20261122`): at DRAM size the
work-item granularity no longer changes Vortex's rate much, unlike from L2.

## The two DRAM models at this load

| Per launch | Vortex (Ramulator2 HBM2) | GPGPU-Sim |
|---|---|---|
| DRAM reads, 32 B | 2,076,514 (66.4 MB) | 2,097,152 (67.1 MB) |
| DRAM writes, 32 B | 1,037,792 (33.2 MB) | 1,048,576 (33.6 MB) |
| Peak bandwidth (config) | 1,555 GB/s (32 ch x 16 B x 3038 MT/s) | about 1,548 GB/s (32 ch, 1512 MHz) |
| Used | 0.39% of peak | 1.1% of peak (`bwutil` 0.012) |
| Row-buffer hits | 61.5% (this launch) | about 56% (whole run, `Row_Buffer_Locality`) |
| Queueing | read latency in the controller 59 DRAM cycles (about 55 core cycles) | DRAM request queue 6-7 cycles; whole memory fetch about 330 core cycles averaged over the run |
| Unloaded latency (pointer chase, 21 Nov) | 291.3 core cycles | 291.2 core cycles |

- Both move the same bytes: two arrays read, one written, no extra fill reads for the stores.
- Neither DRAM is loaded: one core uses about 1% of the A100's DRAM bandwidth on either simulator, so its
  queues stay short and the DRAM model's bandwidth is not what sets the rate.
- **Decision: no change to GPGPU-Sim's DRAM model.** Peak bandwidth and unloaded latency already match,
  row locality is close, and a one-core test cannot load DRAM enough to calibrate bandwidth further.
  That needs a multi-core slice (many cores sharing the 32 channels).
- The 2.76x gap is above DRAM, on the Vortex side: Vortex drops 5.65x from L2 to DRAM while its DRAM
  controller adds only about 55 cycles per read. With 32 LSU lanes Vortex is slower still (2.69 B/cycle).

## Where Vortex loses the time: address translation

Counter runs of the same kernel (class 4 L1, class 7 memory and TLB), per launch = 2 launches - 1 launch:

| Per launch | Vortex, VM on (profile default) | Vortex, VM off |
|---|---:|---:|
| Cycles | 23,294,284 | 3,719,896 |
| B per cycle | 4.32 | 27.06 |
| TLB lookups | 160.4M | (no TLB) |
| TLB hit rate | under 10% (was 99% with 1 MiB arrays) | |
| Page-table walks | 575,157, about 56 cycles each | |
| Memory requests (64 B) | 1,557,153 | 1,610,518 |
| Average memory latency (Vortex `memory: lat`) | about 82 cycles | about 73 cycles |

- **With virtual memory off, Vortex streams 27.06 B/cycle from DRAM: 6.3x its VM-on rate and 2.27x
  GPGPU-Sim's 11.93.** The DRAM requests and their latency barely change; the time goes to translation.
- The kernel's access pattern most likely causes it: each work-item steps through its 16 elements 2 MiB
  apart, so it touches 48 pages across the three arrays, and pages 2 MiB apart all map to the same set of
  the 512-entry, 4-way (128-set) second-level TLB (inferred from the configuration; set use not measured). The result is about 23 walks per page per launch, at most 4
  translation misses in flight (`L1_TLB_MSHR_SIZE` 4). With 1 MiB arrays the stride is 64 KB and the
  pages spread over more sets (hit rate 99%).
- BabelStream triad (contiguous, 1 element per work-item, VM on) at 32 MiB: 20,315,370 cycles per launch,
  4.95 B/cycle (the 22 Nov sweep: 4.96), TLB hit rate 97%, 24,583 walks per launch (one per 4 KB page,
  about 71 cycles each). It is limited by the core's per-work-group cost (limits study), not by the TLB.
- GPGPU-Sim does not model address translation, so Vortex with VM off is the like-for-like setting. The
  A100 itself does translate addresses; whether the comparison should keep Vortex's TLB on is a choice
  for the team. Both are reported.

## Files
Runs `raw/<sim>-<label>-r<launches>/` (`sim.log`, Vortex `ramulator.stats.log`). Counter runs:
`raw/vx-base-m16-n8M-c4-r*`, `-c7-r*`, `raw/vx-novm-m16-n8M-c7-r*`, `raw/vx-bs-triad-n8M-c7-r*`. The
VM-off 1-launch run and both BabelStream counter runs ran on a second host (Mac, Colima + Rosetta,
same image), which gives cycle-identical results to the build server (`results/mac-verify-20261125`).
Scripts `env/dram-bw`, `env/rodinia-dram`, `env/rodinia-dram2`, `env/rodinia-dram2-mac`.
