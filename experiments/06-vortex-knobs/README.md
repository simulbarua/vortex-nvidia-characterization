# 06 Vortex knobs

**What it measures.** Where Vortex loses cycles on the Rodinia points with the biggest gap (Hotspot,
NW). Each job changes one setting of the GPU's Vortex profile and runs one point. Settings: 32 LSU lanes,
16 L1 banks, 32 local-memory banks, 4 SFU blocks, 32 ALU/FPU lanes, virtual memory off, and `nostkil`
(per-thread stacks not interleaved, to see what stack traffic costs). `VX_LIB` swaps the POCL
kernel library (for the inlined `barrier()`).

**Why.** To separate software causes (compiler, runtime library) from hardware ones (unit widths,
memory) before suggesting hardware changes.

**Run.**

```bash
experiments/06-vortex-knobs/run [--gpu a100] [name] [classes]     # ~30 min. Env: POINTS, PAR, VX_LIB
```

The `nostkil` setting needs the overlay `<profile>_nostkil.json` (only `gpus/a100` has it). `diag/`
keeps the one-off diagnostic scripts of the A100 follow-up as they were run (old layout, see its README).
Related tools: `../03-vortex-limits/trace-profile.py` (SimX trace summary), `../04-resident-warps/run-wgcost`.

**Output.** `results/<gpu>/06-vortex-knobs/<name>/`: rows per setting.

**Results.** `results/a100/06-vortex-knobs/README.md`.
