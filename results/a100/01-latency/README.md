# A100 · 01 Latency (calibration, 21 Nov 2026)

What and how: `experiments/01-latency/README.md`. One work-item pointer chase, (cycles(512) − cycles(256)) / 256.

**Setup.** Both simulators with the matched configuration (`gpus/a100`). One work-item follows a chain of
device pointers: 64 KB (fits the L1, one warm pass), 4 MB (fits the L2, one warm pass) and 128 KB never
written by the host (cold, from DRAM). Each chain runs 256 and 512 loads; the difference divided by 256
is the load-to-use latency, with launch and set-up costs cancelled.

**Expected.** GPGPU-Sim's shipped A100 latencies and Vortex's profile come from different sources, so they
should differ at first. After setting GPGPU-Sim's three latency knobs both should match the A100's
published values (33 / 200 / 290 cycles), which Vortex's profile already uses.

| Level | A100 reference (Vortex profile) | Vortex | GPGPU-Sim, SM80_A100 latencies | GPGPU-Sim, calibrated |
|---|---:|---:|---:|---:|
| L1 hit (64 KB chain, 1 warm pass) | 33 | 32.5 | 38.0 | 33.0 |
| L2 hit (4 MB chain, 1 warm pass) | 200 | 202.3 | 247.0 | 208.0 |
| DRAM (128 KB cold chain) | 290 | 291.3 | 484.1 | 291.2 |

**Result.** GPGPU-Sim with `l1_latency` 29, `l2_rop_latency` 166, `dram_latency` 36 (`gpus/a100/gpu.env`)
matches Vortex within 3% at every level; these are the values in `gpus/a100/gpgpusim/`. Vortex's
OpenCL chase matches its native (non-OpenCL) chase (32.5 / 202.2 / 292.5), so the same OpenCL kernel can calibrate
both simulators. An earlier index-based chase (`bench/ubench/chase`) measured 61 / 231 / 330 on Vortex:
the index arithmetic adds ALU latency, so it is not a memory test.

**Not applied.** `tools/calibrate` would now suggest `l2_rop_latency` 160 and `dram_latency` 42 to
close the 6-cycle L2 gap. The A100 results keep 166 / 36.

**Runs.** The 21 Nov calibration was made before the repo existed and is recorded in `results/a100/RESULTS.md`
(Latency). The same measurement with this repo's driver, same numbers:
`../checks/repo-verify-20261127/latency/`.
