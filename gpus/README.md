# GPU definitions

One folder per NVIDIA GPU modelled on both simulators. Every experiment takes `--gpu <name>`
(default `a100`) and reads everything GPU-specific from here.

| File | What |
|---|---|
| `gpu.env` | Vortex profile names, GPGPU-Sim base config and calibrated latency knobs, footprints (chase and stream sizes) |
| `vortex/<name>_ocl.json` | Overlay on the upstream Vortex profile: one core, tensor cores off. Mounted into `/opt/vortex/profiles/` for every run |
| `vortex/<name>_ocl_novm.json` | The same with virtual memory off (GPGPU-Sim has no address translation) |
| `gpgpusim/gpgpusim.config` | GPGPU-Sim's tested config edited to the resolved Vortex values (generated, do not edit by hand) |
| `vortex-resolved.h` | Every resolved Vortex setting of `<name>_ocl` (generated, for reference) |
| `sweep-knobs.txt` | Settings for the sensitivity sweep (values depend on the GPU's sizes) |
| `CALIBRATION.md` | How the latency knobs were found and what they give |

## Add a GPU

`pairs.txt` lists every NVIDIA GPU Vortex has a hardware profile for (at the pinned Vortex commit) and the
GPGPU-Sim tested config it is matched from; `tools/new-gpu --list` prints it with which ones are defined
here. The full procedure is in the top-level README ("Compare another NVIDIA GPU"). In short:

```bash
tools/new-gpu h100                       # a name from pairs.txt (or: <name> <Vortex profile> <GPGPU-Sim config>)
tools/calibrate h100 --apply             # pointer chase on both, sets the three latency knobs
tools/calibrate h100                     # check (one pass is usually enough)
experiments/05-rodinia/run --gpu h100    # any experiment
```

When Vortex adds a profile (after a pin update), add a line to `pairs.txt`: the GPGPU-Sim config of the
same GPU if there is one, else of the same or nearest architecture the image's compilers can target.

Notes:
- Only `a100` has been run. `tools/new-gpu` is untested on other GPUs. Volta and newer use the same
  GPGPU-Sim cache options as the A100. Read the generated config for Kepler and Pascal GPUs before trusting it.
- Write `sweep-knobs.txt` by hand for a new GPU (start from `a100/sweep-knobs.txt`, scale the sizes).
  The sweep's pointer-chase list uses the A100 setting names (`l1lat-m5` ...); rename them in
  `experiments/08-sweep/run` (CHASE) if yours differ.
- Assumptions still taken from the A100 (check them for another GPU): a 32-thread GPGPU-Sim warp; the
  base config's cache line formats and L1 banking; cache sizes that divide evenly into sets and banks;
  the PTX target (CUDA 11.8 `ptxas` starts at `sm_35`, so `gtx480` cannot run; clang 14 stops at
  `sm_86`, so `sm_90` GPUs get `sm_86` PTX, not yet run); and 64 warps per SM in the occupancy columns of `experiments/05-rodinia/table.py` and
  `experiments/common/rwarp-one`.
- If `tools/new-gpu` fails part-way it removes the half-made `gpus/<name>/`.
- Runs with a profile other than the image's default rebuild SimX first (a few minutes). After
  `tools/new-gpu`, build the image for that profile to avoid it: `VX_PROFILE=h100_ocl env/build.sh`.
- What `tools/make-matched-config` matches, and what it cannot, is listed at the top of
  `tools/matched_config.py`. The main known gap is that Vortex's L1 MSHR setting is per bank
  (4 banks on the a100 profile), while the generator uses it as GPGPU-Sim's total, as the A100 results did.
