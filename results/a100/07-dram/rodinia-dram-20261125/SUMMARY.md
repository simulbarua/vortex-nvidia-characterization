# Rodinia inputs larger than the 40 MB L2 (25-26 Nov 2026)

The Rodinia baseline (`results/rodinia-baseline-20261123`) fits in the 40 MB L2. These runs use one
input per app that does not, so the DRAM models take part. Gaussian is left out (its O(n^3) run time).

## Setup
- Same image, profile, GPGPU-Sim config and Rodinia sources as the baseline (`env/`). Host programs
  unchanged. BFS graph `graph2M.txt`: 2,097,152 nodes, `graphgen.py 2097152 214`, sha256 in `env/graphs.sha256`.
- Vortex runs: class 1 counters only (cycles, warp instructions); DRAM traffic from each run's
  `ramulator.stats.log`. Library: `-shp` as shipped in the image, `-inl` with the inlined `barrier()`
  (`env/kernel-riscv64-barrier-opt2.bc`, recipe `env/barrier-lib-recipe.txt`), `-novm` profile
  `a100_ocl_novm` (virtual memory off; GPGPU-Sim models no address translation). BFS has no barriers, so
  it ran with the shipped library only.
- Three queues: `env/rodinia-dram` (first, 6 h limit), `env/rodinia-dram2` (the two runs that hit the
  limit, plus VM off, 30 h limit) and `env/rodinia-dram2-mac` (two jobs moved to a second host when the
  build server was CPU-throttled: Mac, Colima + Rosetta, same image, cycle-identical to the server on six
  check runs, `results/mac-verify-20261125`).

| Point | Footprint | Options |
|---|---:|---|
| NW 3072 | 75.5 MB | `-n 3072 -p 10` |
| Hotspot 2048, 4 iterations | 50 MB | `-r 2048 -c 2048 -y 2 -i 4 -b 16` |
| BFS 2M nodes | about 81 MB | `/work/rodinia/bfs/graph2M.txt` |

## Cycles (all runs passed)

| Point | GPGPU-Sim | Vortex shipped | Vortex inlined barrier | Vortex inlined, VM off | VX/GS shipped / inlined / inlined VM off | Largest L2-sized point, VX/GS shipped / inlined |
|---|---:|---:|---:|---:|---|---|
| NW 3072 | 38,124,021 | 161,619,337 | 122,224,846 | 100,646,734 | 4.24 / 3.21 / 2.64 | n2048: 3.58 / 2.62 |
| Hotspot 2048 | 38,828,103 | 356,309,982 | 188,345,058 | | 9.18 / 4.85 / | r512: 9.80 / 5.00 |
| BFS 2M | 83,841,784 | 250,418,275 | (no barrier) | 148,241,072 (shipped, VM off) | 2.99 / - / 1.77 (shipped, VM off) | g65536: 2.60 |

- **NW:** the gap grows from the L2-sized 2,048 input (2.62 with the inlined barrier) to 3.21 at 3,072.
  With VM off it is 2.64 again: the extra cost at DRAM size is address translation on Vortex
  (VM costs NW 1.21x).
- **BFS:** 2.99 at 2M nodes vs 2.60 at 65,536. VM costs Vortex 1.69x here (random accesses over 81 MB);
  with VM off Vortex is 1.77x GPGPU-Sim (the L2-sized BFS points ran with VM on; VM off was not
  measured there).
- **Hotspot 2048 does not exercise DRAM.** Each launch reads one temperature array and the power array
  (33.5 MB) and writes the other temperature array; neither simulator reads from DRAM (GPGPU-Sim 0 reads,
  Vortex 1,794 and 1,834), so its ratios (9.18 shipped, 4.85 inlined) match the L2-sized ones (9.80, 5.00);
  the inlined barrier gives the same 1.89x as at L2 sizes (1.90-1.96). A DRAM test of Hotspot needs a
  larger grid (3,072 x 3,072 is 113 MB, about 7 h per run).

## DRAM traffic, whole run (32 B requests)

| Point | Vortex reads / writes | GPGPU-Sim reads / writes | Row-buffer hits Vortex / GPGPU-Sim |
|---|---|---|---|
| NW 3072 (inlined) | 3.06M (97.9 MB) / 3.28M (105 MB) | 1.35M (43.4 MB) / 0.59M (18.8 MB) | 76% / 46% |
| BFS 2M (shipped) | 6.12M (196 MB) / 5.45M (174 MB) | 4.98M (159 MB) / 1.72M (55.0 MB) | 74% / 76% |
| Hotspot 2048 (inlined) | 1,794 / 0.79M (25.4 MB) | 0 / 0 | |

Vortex moves more data to and from DRAM, mostly writes. These counts cover the whole program. On Vortex
the host-to-device copies go through the L2 (`CP_LLC_CLIENT`), so copying more than 40 MB most likely
evicts dirty lines to DRAM, and device-to-host reads come back through it too. Not separated from kernel traffic
here (Ramulator has no per-launch statistics), so the totals are not a like-for-like comparison of the
kernels' DRAM traffic.

## Run times (wall clock)
GPGPU-Sim BFS 2M 9 h 20 min, NW 3072 2 h 46 min, Hotspot 2048 3 h 18 min; Vortex BFS 2M 4 h 00 min (VM on)
and 8 h 30 min (VM off, during the throttling), NW 3072 4 h 10 min shipped, 1 h 33 min inlined,
2 h 54 min inlined VM off, Hotspot 2048 inlined 2 h 50 min, shipped 1 h 21 min on the Mac (it had not
finished in 6 h on the server). Four jobs at a time on a 4 vCPU host; the host
was CPU-throttled for part of the second queue.

## Files
`raw/` and `rows/` here (first queue), in `results/rodinia-dram2-20261125/` (second queue) and in
`results/rodinia-dram2-20261125-mac/` (Mac job: Hotspot 2048 shipped). The two runs that hit the 6 h limit are kept in this
folder's `raw/` (`gpgpusim-bfs-g2M`, `vortex-hotspot-r2048-i4-shp-c1`, status FAILED rc=124).
