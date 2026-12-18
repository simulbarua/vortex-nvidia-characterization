# 11-debug-log: results (A100, 15-16 Dec 2026)

Driver: `experiments/11-debug-log/run <log>`. New runs are written to this folder. The recorded
outputs were made together with the multi-SM runs and are kept in their folders under
`../10-multi-sm/`. The logs themselves (125 to 547 MB each, gzipped) are not in git; the script
outputs are.

| Log | Recorded outputs | What they show |
|---|---|---|
| `triad` (as shipped) | `../10-multi-sm/multicore-pilot-20261215-dbg/`: `l2lines-c{1,8}.txt`, `gaps-*.txt`, `commits-*.txt`, `stages-*.txt` | one cache line (`0x80001000`) receives about one store request per thread launched; on 8 SMs the L2 bank that holds it is the limit |
| `bfs` (patched) | `../10-multi-sm/multicore-bfsdbg-20261216/`: `l2lines-c{1,8}.txt`, `gaps-*.txt`, `mem-c{1,8}.txt` | no hot line any more; loads and stores of the edge loop wait before their LSU request, which points to address translation |
| `bfs-tlb` (patched) | `../10-multi-sm/multicore-bfsdbg-20261216/`: `tlb-c{1,8}.txt`, `tlb-windows-c{1,8}.txt` | on 8 SMs, 176,207 first-level TLB misses; 85.6% of them fall in 1,000-cycle windows where the shared TLB is at its limit of one lookup per cycle |

Each run folder there (`triad32k-r2-c8`, `dbg-bfs32k-c8`, `dbg4-bfs32k-c8`, ...) keeps
`configs.txt` (profile, settings, program options), `perf.txt` (SimX's counters), `lines.txt` (log
lines) and `rc`. The debug builds gave the same cycle counts as the normal builds.

The findings are written up in
[`../10-multi-sm/multicore-pilot-20261215/SUMMARY.md`](../10-multi-sm/multicore-pilot-20261215/SUMMARY.md),
sections "Cause of the ceiling (SimX debug log)", "Debug log on 1 and 8 cores" and "Checks before
the RTL work".
