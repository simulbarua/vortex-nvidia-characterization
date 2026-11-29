# One-off diagnostics of the Rodinia follow-up (24-25 Nov 2026), kept as run

These scripts produced parts of `results/a100/06-vortex-knobs/rodinia-followup-20261124/FINDINGS.md`:
- `diag-baropt*`: Vortex with the barrier library v1 (hung Hotspot) and v2 (inlined, the one in `bench/libs/`)
- `diag-baropt2-wide`: v2 plus the wide core (32 LSU lanes, 4 SFU blocks, 32 ALU/FPU lanes)
- `vx-knobs-combo`: LSU + SFU, and the full wide core

They use the old test-folder layout (`cd ~/projects/vnc-profile-test`, `ubench/`, `diag/`, `results/<name>`) and
are not maintained. To repeat them in this repo:
- inlined barrier: `VX_LIB=bench/libs/kernel-riscv64-barrier-opt2.bc` with `experiments/05-rodinia/run` or `06-vortex-knobs/run`
- wide core: `CONFIGS="-DVX_CFG_NUM_LSU_LANES=32 -DVX_CFG_NUM_SFU_BLOCKS=4 -DVX_CFG_NUM_ALU_LANES=32 -DVX_CFG_NUM_FPU_LANES=32"`
  passed to the container (the `-e CONFIGS=...` pattern in `06-vortex-knobs/run`)

v1 is not kept; `bench/libs/barrier-lib-recipe.txt` describes how both were made.
