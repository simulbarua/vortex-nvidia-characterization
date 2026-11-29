# A100 · 03 Vortex limits (22 Nov 2026)

What and how: `experiments/03-vortex-limits/README.md`. Why one Vortex core streams 2-13x below GPGPU-Sim in `02-bandwidth`.

**Setup.** Vortex only (plus a GPGPU-Sim reference), triad with 1 MiB arrays (L2-resident) and the core
counters on. One setting changed per run: virtual memory off, 16 L1 banks, 32 load/store lanes. A
diagnostic `triad_n` does 4 or 16 elements per work-item, so the per-work-group cost is spread out. Each
run does 1 and 4 launches; per launch = (R4 − R1) / 3.

**Expected.** If the memory system were the limit, memory settings would help and work per work-item
would not; if the core is the limit, core settings and spreading the per-work-group work would help.

**Result.** The OpenCL code path, not the memory system:

- Vortex runs 55 warp instructions per warp for triad (GPGPU-Sim 18), 19 of them loads/stores where 3
  are needed. The extra work (kernel set-up, stack traffic) is paid once per work-group, through an 8-lane LSU.
- Both issue about 0.75 warp instructions per cycle, so the instruction count sets the gap.
- One setting at a time, L2-sized triad: virtual memory off 1.00x, 16 L1 banks 1.18x, 32 LSU lanes 2.14x.
- With 16 elements per work-item (diagnostic `triad_n`), so the per-work-group cost is spread out,
  Vortex reaches 24.4 B/cycle, above GPGPU-Sim's 17.5.

**Runs.**

| Folder | What |
|---|---|
| `limits-20261122/` | one-setting tests and `triad_n`: `FINDINGS.md` (the analysis), the kernel disassembly |
| `vxperf-20261122/` | Vortex counter runs (copy, triad; R = 1 and 4; classes 1, 4, 5, 7): `per-launch.txt` |
