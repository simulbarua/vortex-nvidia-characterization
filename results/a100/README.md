# A100 results (one SM, matched configuration `gpus/a100`, 21-27 Nov 2026)

One folder per experiment (same names as `experiments/`). Each has a README.md with what was found and
a table of its run folders. Report: [REPORT.md](REPORT.md) (setup, matched configuration, results, what would improve Vortex); all steps
in one file: [RESULTS.md](RESULTS.md).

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
| `09-gemm/` | SGEMM: naive 1.48-1.65x, tiled (4x4 tiles) 4.4-5.3x Vortex/GPGPU-Sim; full chip (108 SMs) tiled N=512 10.4x; ALU/FPU lanes 32 no effect, LSU lanes 32 0.90x |
| `10-conv/` | 3×3 convolution: Vortex 4.2-4.9x slower, LSU-bound (32 LSU lanes 0.46x, gap → 1.94x); ALU/FPU lanes no effect |
| `checks/` | same cycles on a second host and with this repo's drivers |
