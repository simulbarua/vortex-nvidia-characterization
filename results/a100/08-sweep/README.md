# A100 · 08 Sensitivity sweep (26 Nov 2026)

What and how: `experiments/08-sweep/README.md`. 20 settings on both simulators, 14 Vortex-only, 1
GPGPU-Sim-only; 421 runs, all passed. Base runs reproduce `05-rodinia` to the cycle. Numbers below are
cycles relative to the base run (below 1 = faster).

**Setup.** From the matched configuration, one setting changed at a time (`gpus/a100/sweep-knobs.txt`),
rerunning NW 512 and 1,024, Hotspot 256, BFS 65,536, Gaussian 64 and triad 1 MiB; memory-side settings
also run a 32 MiB stream (Vortex VM off); latency settings are checked with the pointer chase. Every
setting has its own base run on each simulator.

**Expected.** Where both machines are limited by the same thing, a shared setting (latency, cache size,
MSHRs, warps, DRAM channels) moves both the same way. Where they differ, the response shows what limits
each; Vortex-only settings (unit widths, banks, issue width, TLBs) show what would make Vortex faster.

**Result.**

- **Latency settings behave the same.** The pointer chase confirms each one moves the same level by the
  same amount on both (L2 ±100 cycles: ±93 on Vortex, ±97 on GPGPU-Sim). L2 latency is the shared knob with the biggest effect on NW (±100 cycles: about
  ±20% on both; about ±13% on Vortex with the inlined barrier). L2 4 MB slows NW 1,024 on both (1.11 / 1.16).
  L2 MSHRs, DRAM latency and DRAM channels do nothing at L2-sized points.
- **The machines are limited by different things.** GPGPU-Sim BFS and triad are latency- and MSHR-bound
  (16 L1 MSHRs 2.90x / 3.84x; 16 warps 2.44x / 2.17x; L2 +100 1.41x / 1.53x). Vortex barely moves on MSHRs
  and L2 latency there (at most 1.04x; 16 warps does slow its BFS 1.29x) and follows LSU width instead
  (32 lanes 0.64x / 0.47x), then issue width and L1 banks.
- **L1 MSHRs are not matched.** SimX's `DCACHE_MSHR_SIZE` is per bank, so Vortex has 256 outstanding L1
  misses against GPGPU-Sim's 64. With 64 entries on both, the DRAM point streams 9.08 B/cycle on Vortex and 11.93 on
  GPGPU-Sim. A future comparison should match the total (`results/a100/REPORT.md` section 8).
- **Vortex Hotspot oddities come from the shipped barrier.** With the shipped library, Hotspot got faster
  with fewer warps (0.75-0.78) and a larger L1 (0.76) and slower with a smaller L1 (1.22). With the inlined
  barrier these go away (32 warps 1.05, 384 KB L1 0.99, 96 KB L1 1.05), so barrier-spill stack traffic
  thrashing the L1 is the likely cause (inferred: stack traffic was not counted in these runs).
- With the inlined barrier: issue (and fetch) width 2 costs 18-32% (10-36% shipped), 4 SFU blocks help only 5-12%, 32 LSU lanes still
  give Hotspot 0.73.
- GPGPU-Sim NW and BFS slow 1.34-1.43x with a 96 KB L1; Vortex by 4% or less.

**What this means for Vortex.** The design changes these results support, with how to make them and
their measured effect, are in `results/a100/REPORT.md` section 7 (the full Vortex table is in section 6).

**Runs.**

| Folder | What |
|---|---|
| `sweep-20261126/` | the sweep, both simulators, library as shipped: `SUMMARY.md`, `tables.md`, `results.csv`, `configs/` |
| `sweep-20261126-baropt/` | its Vortex NW and Hotspot points with the inlined barrier (99 runs): `SUMMARY.md`, `compare.md` |
