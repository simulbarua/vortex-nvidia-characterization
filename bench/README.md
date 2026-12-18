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
| `rodinia/bfs/graphgen.py`, `make-graphs` | BFS inputs: `graph65536.txt` = `graphgen.py 65536 214`; `make-graphs` makes the ones not in git, each checked against its sha256: `graph16384.txt`, `graph32768.txt`, `graph262144.txt` (`graphgen.py <nodes> 1`, for the multi-SM runs; `make-graphs small` makes only these) and `graph2M.txt` (136 MB); `graph4096.txt` comes from Vortex's BFS test |
| `gemm/sgemm`, `gemm/sgemm2` | SGEMM from Vortex's `tests/opencl` (kernels unchanged): naive (host option `-l` sets the work-group side; upstream 1) and tiled with static `__local`, `TILE_SIZE=4` |
| `libs/kernel-riscv64-barrier-opt2.bc` | POCL's Vortex kernel library with `barrier()` optimised and inlinable (`barrier-lib-recipe.txt`). Mount it over `/opt/vortex-tools/pocl/share/pocl/kernel-riscv64.bc` with `VX_LIB=` |
| `libs/kernel_main.nostore.c`, `kernel_main.orig.c` | kernel set-up code of POCL's Vortex device (`pocl/share/pocl/vortex/kernel_main.c`, compiled into every kernel): patched and as shipped (`kernel_main.orig.c` is the file the Vortex toolchain v3.0.2 installs, sha256 `38a5c19f…`, from the Vortex fork of POCL). The patch makes the four stores of `__vx_kernel_setup` conditional, so that every work-item no longer writes the same global cache line. Used by the "patched" parts of `experiments/10-multi-sm` |
