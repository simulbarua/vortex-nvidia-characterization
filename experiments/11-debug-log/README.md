# 11-debug-log: where a warp waits, from the SimX debug log

What it measures: SimX, built with its debug log on, prints every schedule, issue, commit and cache
request with its cycle. The scripts here turn that log into tables: which cache lines the L2 serves,
how long a warp stays away after each instruction, how a load or store spends its time, and how
many TLB misses reach the shared second-level TLB per cycle. These logs are how the multi-SM limits
of experiment 10 were traced to their causes. Vortex only.

```bash
experiments/11-debug-log/run triad       # small triad, set-up code as shipped, 1 and 8 SMs
experiments/11-debug-log/run bfs         # BFS 32,768 nodes, patched set-up code, 1 and 8 SMs
experiments/11-debug-log/run bfs-tlb     # the same with the TLB miss lines kept (debug level 4)
```

Results go to `results/a100/11-debug-log/<log>-<date>/`: one folder per run (`dbg-c1`, `dbg-c8`)
with the gzipped log, and one text file per script and run (`l2lines-c8.txt`, ...). `CORES="1 8"`
picks the core counts. The BFS logs need `bench/rodinia/bfs/make-graphs small` first.

| Log | Program | Vortex software | Log kept | Scripts run | Size, and time on an 8-CPU laptop |
|---|---|---|---|---|---|
| `triad` | triad, 32,768 elements, 2 launches | as shipped | everything, level 3 | `l2lines`, `gaps`, `commits`, `stages` | 6 M and 11 M lines; 125 MB and 265 MB gzipped; ~10 min |
| `bfs` | BFS, 32,768 nodes | patched set-up code | filtered, level 3 | `l2lines`, `gaps`, `mem` | 59 M and 87 M lines before filtering; 307 MB and 542 MB gzipped; ~1.5 h |
| `bfs-tlb` | BFS, 32,768 nodes | patched set-up code | filtered, level 4, with `tlb-miss` and `walk-req` lines | `tlb` | 312 MB and 547 MB gzipped; ~1.5 h |

A debug build gives the same cycle counts as a normal build, so a log describes the same run as
the rows of experiment 10 (triad 277,587 cycles on 1 SM and 125,122 on 8; BFS 1,755,967 and
470,256).

## Files

| File | Runs | What |
|---|---|---|
| `run` | host | starts the runs and the scripts |
| `vx-debuglog` | container | one run, whole log kept |
| `vx-debuglog-lite` | container | one run, log filtered while the simulator runs, so that a long run does not need tens of GB of disk. Keeps schedule, issue and commit lines, decoded instructions, L2 bank requests, L1 write-through requests and LSU requests. `KEEP_EXTRA` adds patterns |
| `dbglog-l2lines.py` | on a log | L2 requests per 128-byte line and per bank |
| `dbglog-gaps.py` | on a log | per instruction address: how long the warp stays away after fetching it, and its own schedule-to-issue and issue-to-commit times |
| `dbglog-commits.py` | on a log | warp time charged to each instruction, by unit |
| `dbglog-stages.py` | on a full log | time per pipeline stage, by unit (needs the lines the filtered log drops) |
| `dbglog-mem.py` | on a log | each load and store split into its steps (issue, LSU request, L2 request, commit) |
| `dbglog-tlb.py` | on a level-4 log | first-level TLB misses sent to the shared TLB, per window of 1,000 cycles |

Each script reads the gzipped log directly:

```bash
python3 experiments/11-debug-log/dbglog-l2lines.py results/a100/11-debug-log/<name>/dbg-c8/sim.log.gz
```

Things to know when reading a log:

- SimX reuses instruction ids (the `#number` at the end of a line), so a script must start a new
  record at each `schedule` line.
- A warp keeps several instructions in flight, so per-stage times overlap. The time from one fetch
  to the next (`dbglog-gaps.py`) shows where a warp waits.
- The logs themselves are not kept in git (`sim.log.gz`); the script outputs are.

Recorded outputs: [`results/a100/11-debug-log/README.md`](../../results/a100/11-debug-log/README.md).
