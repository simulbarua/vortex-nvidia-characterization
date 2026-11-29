# What limits Vortex's bandwidth on the BabelStream kernels (22 Nov 2026)

Follow-up to `../../02-bandwidth/bandwidth-20261122/SUMMARY.md`. That sweep found that one Vortex core (profile
`a100_ocl`) moves 2-6x fewer bytes per cycle than GPGPU-Sim (`A100_VX1C`) at matched latencies, and
that Vortex barely slows down from L2 to DRAM. These runs locate where the limit is.
The kernels are based on a variant of the BabelStream benchmark code (`../../02-bandwidth/bandwidth-20261122/env/BABELSTREAM_LICENSE`).

## Short answer
The limit is in the Vortex core, not in the caches, DRAM or virtual memory. Two things combine:
1. **Instruction overhead of Vortex's OpenCL path.** Per warp, each work-group runs 55 instructions
   for triad (GPGPU-Sim: 18), and 19 of them are loads/stores (BabelStream needs 3). The extra ones
   copy the kernel arguments into memory and read them back, and save/restore the return address
   on the stack, once for every work-group.
2. **The 8-lane load/store unit** (A100 value: 8 LD/ST units per processing block). A 32-thread memory
   instruction takes 4 passes, so the 19 memory instructions per warp keep the LSU busy.

Both simulators issue about the same number of warp instructions per cycle (0.74 vs 0.79 for
triad), so Vortex's extra instructions alone explain most of the gap.

## Evidence 1: counters (`../vxperf-20261122/`)
Vortex SimX counters (`VORTEX_PROFILING` classes 1, 4, 5, 7), 1 MiB per array (L2), per launch =
(R=4 minus R=1) / 3. GPGPU-Sim: its per-kernel statistics from the bandwidth sweep.

| Per launch (262,144 work-items, 8,192 warps) | Vortex triad | GPGPU-Sim triad | Vortex copy | GPGPU-Sim copy |
|---|---:|---:|---:|---:|
| Cycles | 611,013 | 185,701 | 546,299 | 110,897 |
| Warp instructions | 450,496 | 147,456 | 401,344 | 114,688 |
| Warp instructions per warp | 55 | 18 | 49 | 14 |
| Warp instructions per cycle | 0.74 | 0.79 | 0.73 | 1.03 |
| Loads / stores per work-item | 13.1 / 6.1 | 2 / 1 | 10.1 / 6.1 | 1 / 1 |

Other Vortex counters (triad, per launch): all 64 warp slots stay occupied (occupancy 100%); the
scheduler has no ready warp in 46% of cycles, and scoreboard stalls (warps waiting for load results)
are counted in 82% of cycles; average load latency 52 cycles (L1 hit 33); L1 874k requests, L2 435k requests and
no L2 misses (1 MiB fits); TLB hit rate 99%, about 775 page walks of ~22 cycles.

Where the 55 instructions come from (disassembly of the compiled kernels, `vortex_stream_kernels.dis`):

| Code | Instructions per warp per work-group | Loads / stores |
|---|---:|---:|
| Per-work-group dispatch window in `__vx_cta_entry` (SimX rewinds the warp 5 instructions when it reuses a warp slot for the next work-group) | 5 | 0 / 0 |
| `__vx_tramp_triad` (saves and restores the return address on the stack) | 6 | 1 / 1 |
| `__vx_kernel_setup` (copies the 16-byte argument block to a global) | 13 | 4 / 4 |
| `triad` body (`get_global_id` from CSRs, 3 pointer loads from the argument block, `scalar`, 2 data loads, 1 store) | 30 | 8 / 1 |
| End of work-group (`vx_wsync`, `vx_tmc`) | ~1 | 0 / 0 |
| **Total** | **55** (measured 55.0) | **13 / 6** (measured 13.1 / 6.1) |

The full start-up (`_start`, `__init_tls`, `__libc_init_array`) runs only once per warp slot and is
negligible here.

## Evidence 2: one setting changed at a time (`raw/`)
Triad, 1 MiB per array, Vortex `a100_ocl`, per launch = (R=4 minus R=1) / 3.

| Change | Cycles per launch | Bytes per cycle | Speed-up | Warp instructions per cycle |
|---|---:|---:|---:|---:|
| none (baseline) | 611,013 | 5.15 | 1.00x | 0.74 |
| virtual memory off (`env/a100_ocl_novm.json`) | 608,240 | 5.17 | 1.00x | 0.74 |
| L1 banks 4 -> 16 (`-DVX_CFG_DCACHE_NUM_BANKS=16`) | 515,750 | 6.10 | 1.18x | 0.87 |
| LSU lanes 8 -> 32 (`-DVX_CFG_NUM_LSU_LANES=32`) | 285,334 | 11.02 | 2.14x | 1.58 |
| diagnostic `triad_n`, 4 elements per work-item | 235,376 | 13.36 | 2.60x | 0.83 |
| diagnostic `triad_n`, 16 elements per work-item | 128,756 | 24.43 | 4.75x | 0.85 |

GPGPU-Sim on the same diagnostic `triad_n` with 16 elements per work-item: 179,750 cycles,
17.50 B/cycle (its unchanged triad: 16.94). It gains almost nothing because its per-work-item cost is
already small.

`triad_n` is **not** a BabelStream kernel (`env/kernel.cl`, `env/main.cc`): the triad statement in a
grid-stride loop, ITEMS elements per work-item, each step still coalesced. It only serves to spread
the per-work-group cost over more data.

## What this means for the comparison
- Virtual memory costs nothing measurable here (0.5%); the L1 bank count matters a little (18%).
- Once the per-work-group cost is spread out, the same Vortex core and memory system reach
  24.4 B/cycle from L2, above GPGPU-Sim's 17.5. So the 1 MiB gap in the bandwidth sweep is
  mainly Vortex's software path (POCL kernel entry, argument handling) and the narrow LSU,
  not its cache or DRAM model.
- GPGPU-Sim runs a PTX kernel that reads its arguments from the parameter space, with no
  per-work-group entry code, and its A100 config has no per-block LD/ST lane count (its LD/ST unit
  works on the coalesced requests of a warp), so the two simulators differ in both points. Both are real design
  differences between the two stacks, worth stating as such in the report.
- For the Rodinia workloads, kernels with little work per work-item (BFS, parts of Gaussian) will
  see the same per-work-group overhead on Vortex.

## Not covered
- The per-work-group cost was not split further between CTA dispatch, the argument copy and the
  stack save; that would need a modified Vortex runtime or kernel entry.
- LSU 32 lanes and 16 elements per work-item were not combined, and not run at the 32 MiB (DRAM) size.
- Copy, mul and add were profiled (copy) or inferred from the bandwidth sweep, not run through the
  one-setting tests.

## Files
- `../vxperf-20261122/`: counter runs (copy, triad; R=1 and R=4; classes 1, 4, 5, 7), `RUNINFO`.
- `raw/`: limit-test runs; `RUNINFO`.
- `env/`: `limit-tests`, `vx-perf-sweep`, `vx-perf-table.py` (per-launch counter table),
  `a100_ocl_novm.json`, diagnostic `kernel.cl`/`main.cc`.
- `vortex_stream_kernels.dis`: disassembly of the Vortex kernel binary POCL built for `kernel.cl`.
- Image `vnc-env:profile-test` sha256:2a4f6781...; Vortex `ccf811e1`; GPGPU-Sim `91880c53`.
