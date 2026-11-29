# A100 · 04 Resident warps (22-23 Nov 2026)

What and how: `experiments/04-resident-warps/README.md`. Latency-bound chase, 8 to 192 warps on one core/SM.

**Setup.** A latency-bound kernel: each warp chases its own chain, run with 64 and with 128 steps, so
the time grows by one "wave" whenever the launched warps no longer fit at once. Series A: 1 to 24
work-groups of 256 items (8-192 warps). Series B: work-groups of 32-1,024 items, 192 warps, with and
without a barrier. Series C: 16-48 KB of `__local` memory per work-group.

**Expected.** Both should hold 64 warps (2,048 threads / 32), so time steps up after 64 and 128 warps, and
both should admit floor(164 KB / `__local` bytes per work-group) work-groups.

**Result.** Occupancy matches after one config change:

- Both keep 64 warps resident: time steps exactly after 64 and 128 warps (1, 2, 3 waves on both).
- `__local` limit matches: floor(164 KB / bytes per work-group) on both (22 KB: 7, 32 KB: 5, 48 KB: 3 work-groups).
- GPGPU-Sim (like the A100) first held at most 32 work-groups per SM, Vortex has no such limit, so with
  32-item work-groups GPGPU-Sim kept 32 warps (6 waves) and Vortex 64 (3 waves). Raising GPGPU-Sim to 64
  (patch 0002, `-gpgpu_shader_cta 64`) made them equal; no other point changed. This is the current config.
- Still different: GPGPU-Sim also limits by registers, Vortex does not (not hit by this kernel, 18-20
  registers; it is hit by NW in `05-rodinia`).
- Vortex `barrier(CLK_GLOBAL_MEM_FENCE)` drains, flushes and invalidates the L1: about 620 extra cycles
  per warp at 192 warps (120k in all), about 210 at 8 warps. GPGPU-Sim: under 100. A local-memory fence
  costs Vortex about a tenth (that variant also changes local-memory use).

**Runs.**

| Folder | What |
|---|---|
| `rwarp-20261122/` | the sweep (series A, B, C), GPGPU-Sim at 32 work-groups per SM: `SUMMARY.md`, `results.csv` |
| `rwarp-20261123-cta64/` | GPGPU-Sim rerun at 64 work-groups per SM (current config): `SUMMARY.md` |
| `rwarp-20261122-barrier/` | what the global-fence barrier costs on Vortex: `README.md` |
| `rwarp-20261122-p128/` | superseded first attempt (128 elements per warp put every warp in the same GPGPU-Sim L1 set); kept as a record |

The work-group start and barrier cost test (`run-wgcost`) ran as part of the Rodinia follow-up:
`../06-vortex-knobs/README.md`.
