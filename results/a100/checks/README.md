# A100 · Checks (reproducibility)

Not experiments: these runs check that results do not depend on where or how they are run.

| Folder | What | Result |
|---|---|---|
| `mac-verify-20261125/` | the same image on a second host (Apple Silicon Mac, Docker under Rosetta emulation): BFS 4,096, NW 512, Hotspot 256 on both simulators | all six runs cycle-identical to the x86_64 build server |
| `repo-verify-20261127/` | this repo's drivers rerun 11 sweep points, Rodinia NW 512 with the inlined barrier, and the latency test | all 13 checks give the same cycles as the original runs (`README.md`) |
| `multi-sm-verify-20261218/` | this repo's multi-SM driver (`experiments/10-multi-sm/run`) reruns triad 1 MiB on 1 and 8 SMs, both simulators, Vortex as shipped and with the patched set-up code | all 12 runs give the same cycles as the recorded runs (`README.md`) |
