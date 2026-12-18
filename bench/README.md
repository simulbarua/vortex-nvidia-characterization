# Benchmarks

The same OpenCL source runs on both simulators (`vx-run` / `gs-run` take an app folder: `kernel.cl` + host sources).

| Folder | What |
|---|---|
| `ubench/pchase` | pointer chase over device pointers (a setup pass turns indices into addresses): load-to-use latency |
| `ubench/chase` | first, index-based chase. Index arithmetic adds ALU latency, so it is not a memory-latency test (kept for the record) |
| `ubench/stream` | BabelStream kernels (copy, mul, add, triad; float), from a variant of the BabelStream code (licence file inside) |
| `ubench/stream-diag` | the same with N elements per work-item (`triad_n`), so Vortex's per-work-group cost does not dominate; runs an init kernel first |
| `ubench/rwarp` | resident-warp test: each warp chases its own chain (per-warp chain length must be odd) |
| `ubench/wgcost` | work-group start and barrier cost |
| `rodinia/bfs`, `nw`, `hotspot`, `gaussian` | Rodinia 3.1 OpenCL kernels with project host changes (work-group sizes as in Rodinia; NW uses static `__local`; Gaussian needs the `clCreateImage` stub on GPGPU-Sim) |
| `rodinia/bfs/graphgen.py`, `make-graphs` | BFS inputs: `graph65536.txt` = `graphgen.py 65536 214`; `graph2M.txt` (136 MB, not in git) is made by `make-graphs`; `graph4096.txt` comes from Vortex's BFS test |
| `gemm/sgemm`, `gemm/sgemm2` | SGEMM from Vortex's `tests/opencl` (kernels unchanged): naive (host option `-l` sets the work-group side; upstream 1) and tiled with static `__local`, `TILE_SIZE=4` |
| `parboil/stencil` | Parboil 2.5 7-point 3D stencil from Vortex's `tests/opencl` (kernel unchanged; host: Parboil's `{tx,1,1}` work-groups restored, CPU-reference check; see its README). `gen-input.py` makes larger inputs (into `data/`, not in git) |
| `libs/kernel-riscv64-barrier-opt2.bc` | POCL's Vortex kernel library with `barrier()` optimised and inlinable (`barrier-lib-recipe.txt`). Mount it over `/opt/vortex-tools/pocl/share/pocl/kernel-riscv64.bc` with `VX_LIB=` |
| `libs/vortex-kernel_main-setup-nostore.c` | POCL's Vortex `kernel_main.c` with `__vx_kernel_setup` storing the launch globals only when they differ (removes a chip-wide store hot spot; `results/a100/10-stencil/stencil-nostore`). Mount it over `/opt/vortex-tools/pocl/share/pocl/vortex/kernel_main.c` with `KMAIN=` (10-stencil `run-diag`) |
