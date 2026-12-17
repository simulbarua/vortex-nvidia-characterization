# A100 · 10 Parboil stencil, full chip

How to run: `experiments/10-stencil/README.md`.

| Run | What |
|---|---|
| `stencil-probe/` | 128x128x32 only, both simulators, 10 runs PASSED: Vortex 50.4x GPGPU-Sim's cycles per launch (`SUMMARY.md`) |

Each run folder: `SUMMARY.md` (write-up), `results.csv` (per-launch metrics, one row per simulator and point),
`checks.txt` (consistency checks), `metrics/<run>.json` (every counter the simulator printed, per run),
`rows/<run>.txt` (status, wall time), `raw/<run>/` (gzipped simulator log and build log; GPGPU-Sim's PTX,
config and counter CSV), `env/` (scripts, profile, config, sources, input checksums and versions as run).
