# A100 · 07 DRAM (25-26 Nov 2026)

What and how: `experiments/07-dram/README.md`.

**Setup.** (1) A streaming kernel (`triad_n`, 16 elements per work-item) on 32 MiB arrays, 96 MiB in
all, larger than the 40 MB L2, with Vortex counters; Vortex also with virtual memory off and with 32
load/store lanes. (2) One Rodinia input per app larger than the L2: NW 3,072 (75.5 MB), BFS 2M nodes
(about 81 MB), Hotspot 2,048 (50 MB); Vortex with the shipped library, the inlined barrier, and VM off.

**Expected.** If the DRAM models agree, both move the same DRAM bytes at a similar rate, and the
Rodinia gaps stay close to their L2-sized values; a larger gap points at DRAM or address translation.

**Bandwidth** (diagnostic `triad_n`, 32 MiB arrays, one core): GPGPU-Sim 11.93 B/cycle, Vortex 4.32,
Vortex with VM off 27.06 (2.27x GPGPU-Sim). BabelStream triad (contiguous) stays at 4.95 on Vortex,
held by the core.

**Rodinia above the 40 MB L2, cycles Vortex / GPGPU-Sim:**

| Point | Shipped library | Inlined barrier | Inlined, VM off | Largest L2-sized point (shipped / inlined) |
|---|---:|---:|---:|---|
| NW 3,072 (75.5 MB) | 4.24 | 3.21 | 2.64 | n2048: 3.58 / 2.62 |
| BFS 2M nodes (~81 MB) | 2.99 | (no barrier) | 1.77 (shipped, VM off) | g65536: 2.60 |
| Hotspot 2,048 (50 MB) | 9.18 | 4.85 | | r512: 9.80 / 5.00 |

**Result.**

- **GPGPU-Sim's DRAM model is left unchanged.** Both move the same DRAM bytes, use 0.4-1.1% of DRAM
  bandwidth and see short queues; peak bandwidth (1,555 / 1,548 GB/s) and unloaded latency (291 / 291)
  already match (effective rates; the two count DRAM traffic at different scopes). One core cannot load
  DRAM enough to calibrate it further.
- **Vortex's loss at DRAM size is address translation, not DRAM.** TLB hit rate under 10% and 575k page
  walks per launch for `triad_n` (its 2 MiB stride most likely maps pages into the same TLB sets). VM costs
  Vortex 1.21x on NW 3,072 and 1.69x on BFS 2M. GPGPU-Sim models no translation, so VM off is the
  like-for-like setting; both are reported.
- **Hotspot 2,048 is not a DRAM test**: it barely reads DRAM (GPGPU-Sim no reads, Vortex about 1,800 requests
  in the whole run; each launch rewrites one array).

**Runs.**

| Folder | What |
|---|---|
| `dram-bw-20261125/` | bandwidth and counters: `SUMMARY.md` |
| `rodinia-dram-20261125/` | Rodinia above the L2: `SUMMARY.md` (covers all three queues), rows of the first queue |
| `rodinia-dram2-20261125/` | second queue: the two runs that hit the 6 h limit, and the VM-off runs (rows) |
| `rodinia-dram2-20261125-mac/` | one job of the second queue moved to the Mac (rows) |
