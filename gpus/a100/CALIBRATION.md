# A100 calibration (21 Nov 2026)

Matched configuration: Vortex profile `a100_ocl` (upstream `a100`, one core, tensor cores off) and
GPGPU-Sim `SM80_A100` edited to the resolved Vortex values (`gpgpusim/gpgpusim.config`).

Pointer chase, one work-item, latency = (cycles(512 loads) - cycles(256 loads)) / 256, cycles:

| Level | A100 reference (profile) | Vortex native chase | Vortex OpenCL `pchase` | GPGPU-Sim SM80_A100 latencies | GPGPU-Sim calibrated |
|---|---:|---:|---:|---:|---:|
| L1 hit (64 KB, 1 warm pass) | 33 | 32.5 | 32.5 | 38.0 | 33.0 |
| L2 hit (4 MB, 1 warm pass) | 200 | 202.2 | 202.3 | 247.0 | 208.0 |
| DRAM (128 KB cold chain) | 290 | 292.5 | 291.3 | 484.1 | 291.2 |

Knobs: `-gpgpu_l1_latency 29`, `-gpgpu_l2_rop_latency 166`, `-dram_latency 36` (SM80_A100: 34 / 200 / 190).
The reference latencies are the profile's (Abdelkhalik et al., HPEC 2022), and Vortex's profile is
calibrated to them upstream. GPGPU-Sim's L2 stays 6 cycles (3%) high; this was left as is.

The 26 Nov sweep showed that each knob shifts its own level, and every level behind it, by exactly its
change on both simulators, which `tools/calibrate` relies on. That check skipped the L2 warm pass, so its
base L2 reads 191.4 / 202.5.

`gpgpusim-A100_VX1C.ref` is the config every A100 result used (made by the old `make_a100_vx.sh`).
`tools/make-matched-config a100` checks that it gives the same options.
Full write-up: `results/a100/RESULTS.md` (Latency, Matched exactly, Not matched).
