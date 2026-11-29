# Resident-warp test, GPGPU-Sim with 64 CTAs per SM (23 Nov 2026)

GPGPU-Sim side of `../rwarp-20261122/` rerun after matching its work-group limit to Vortex.
Run 2026-11-23 19:03 to 19:08 UTC, 41 points, all passed. Vortex was not rerun (nothing changed on its side).

## What changed
- `configs/make_a100_vx.sh` now sets `-gpgpu_shader_cta 64` (was SM80_A100's 32). Vortex admits one
  work-group per free warp slot (64) as long as its local memory fits, with no separate work-group
  count limit; the A100 itself allows 32. The regenerated `configs/A100_VX1C/gpgpusim.config` differs
  from the old one (kept as `configs/A100_VX1C-cta32`) in that line only.
- GPGPU-Sim also caps this at compile time (`MAX_CTA_PER_SHADER 32` in `src/abstract_hardware_model.h`;
  it sizes two per-CTA arrays and an assert). Patch `env/0002-max-cta-per-shader-64.patch` raises it
  to 64; image `vnc-env:profile-test-cta64` (sha256:bc6b6d4c...) is `vnc-env:profile-test` with that
  patch and GPGPU-Sim rebuilt (`env/Dockerfile.cta64`, `env/build-cta64.sh`). The old image is unchanged.

## Result

| Point | 32 CTAs (22 Nov) | 64 CTAs (23 Nov) | Vortex |
|---|---|---|---|
| Work-group 32, 192 work-groups: GPGPU-Sim limit | 32 (cta_limit) | 64 (threads, cta_limit) | 64 warp slots |
| chase cycles / waves | 88,286 / 5.99 | 44,219 / 3.00 | 54,781 / 3.02 |
| average resident warps | 31.97 | 63.79 | 63.5 |
| same with barrier: chase cycles / waves | 88,320 / 5.99 | 44,240 / 3.00 | 60,303 / 3.32 |

The other 39 points are identical to the cycle (both step counts) to the 22 Nov run: the limit only
binds for work-groups of one warp. Waves = chase cycles / 14,747 (one full 64-warp wave, 22 Nov).

Earlier results are not affected: the bandwidth runs used work-groups of 256 (8 CTAs) and the
latency runs one work-group, below both limits.

## Still different
GPGPU-Sim limits resident CTAs by registers per thread (64K per SM); Vortex has a full register file per
warp slot and no such limit. Not tested (this kernel uses 18-20 registers, not limiting).

## Files
`results.csv`, `raw/`, `env/` (scripts, kernel, config, generator, patch, Dockerfile, `VERSIONS`).
