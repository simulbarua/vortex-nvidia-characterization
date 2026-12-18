# A100 results (matched configuration `gpus/a100`; one SM 21-27 Nov 2026, one to eight SMs 15-16 Dec 2026)

One folder per experiment (same names as `experiments/`). Each has a README.md with what was found and
a table of its run folders. One-SM write-up: [REPORT.md](REPORT.md) (setup, matched configuration, results, what would improve Vortex); all one-SM steps
in one file: [RESULTS.md](RESULTS.md). Multi-SM write-up: [10-multi-sm/README.md](10-multi-sm/README.md).
How to rerun any of it: [REPRODUCE.md](../../REPRODUCE.md).

| Experiment | Main result |
|---|---|
| `01-latency/` | GPGPU-Sim calibrated to Vortex's L1/L2/DRAM latencies (33 / 208 / 291 vs 32.5 / 202 / 291) |
| `02-bandwidth/` | one Vortex core streams 2-13x below GPGPU-Sim at every size; it is limited before its memory system |
| `03-vortex-limits/` | the cause: 3x the instructions per work-group (kernel set-up, stack) through an 8-lane LSU |
| `04-resident-warps/` | 64 resident warps and the `__local` limit match; GPGPU-Sim's work-group cap raised to 64 to match |
| `05-rodinia/` | Vortex 2.6-9.8x slower on BFS/NW/Hotspot/Gaussian; NW and Hotspot 2.0-5.0x with `barrier()` inlined |
| `06-vortex-knobs/` | the shipped `barrier()` is the biggest single cause; then LSU/SFU width and work-group start cost |
| `07-dram/` | unloaded DRAM latency and peak bandwidth already agree; Vortex's DRAM-size loss is its TLB (virtual memory) |
| `08-sweep/` | latency knobs act alike; GPGPU-Sim is latency/MSHR-bound, Vortex LSU/issue-bound; L1 MSHRs not matched |
| `09-gemm/` | SGEMM (exploratory, not used in the report): naive 1.48-1.65x, tiled (4x4 tiles) 4.4-5.3x Vortex/GPGPU-Sim; ALU/FPU lanes 32 no effect, LSU lanes 32 0.90x |
| `10-multi-sm/` | on 8 SMs GPGPU-Sim scales 6.8-7.6x; Vortex as shipped stops near 2.5x because the kernel set-up code stores to one cache line per work-item (patched: triad 7.25x); BFS is then limited by the 16-entry data TLB (256 entries: 7.06x), Gaussian by a fixed cost per launch; with DRAM loaded the two agree within 0.80-1.07x |
| `11-debug-log/` | SimX debug logs behind those causes: the hot L2 line, where BFS's loads wait, TLB misses per cycle at the shared TLB |
| `checks/` | same cycles on a second host and with this repo's drivers |
