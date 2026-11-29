# Vortex barrier / fence cost check (22 Nov 2026)

Follow-up to `../rwarp-20261122/`. There, the Vortex runs with `barrier(CLK_GLOBAL_MEM_FENCE)` took
about 118k more cycles per launch than without (192 warps), the same for 64 and 128 chase steps.
These runs (Vortex only, resident-warp kernel, work-group 256, 64 steps, 131 elements per warp,
`VORTEX_PROFILING=5` and `=4`) check how that cost grows. Output: `summary.txt`, runs in `raw/`.

| Launch | Barrier | Total cycles | Without barrier (from `../rwarp-20261122/`) | Extra |
|---|---|---:|---:|---:|
| 1 work-group (8 warps) | none | 21,720 | | |
| 1 work-group (8 warps) | global fence | 23,393 | 21,720 | +1.7k |
| 8 work-groups (64 warps) | global fence | 71,566 | 32,993 | +38.6k |
| 24 work-groups (192 warps) | global fence | 202,121 | 82,552 | +119.6k |
| 24 work-groups (192 warps) | local fence, 1 KB `__local` | 95,294 | 82,552 | +12.7k |

GPGPU-Sim: the same barrier adds under 100 cycles (`../rwarp-20261122/results.csv`, B rows).

## Reading
- The cost grows with the number of warps (about 600 cycles per warp at 64 and 192 warps), not
  with the number of work-groups (192 one-warp work-groups cost the same as 6 of 1024 items).
- SimX source (`sim/simx/lsu_unit.cpp`, around line 510 and 618): a fence is sent to the L1 data cache
  as a flush token behind the block's earlier requests; the cache answers once it has drained,
  flushed and invalidated, and the load/store block (one of 4, shared by 16 warps) dispatches nothing
  until then. Fences of warps in the same block therefore run one after another. That every-warp
  serialisation is our reading of the code and the numbers; we did not trace it cycle by cycle.
- A local-memory fence (`CLK_LOCAL_MEM_FENCE`, what Hotspot, Pathfinder and NW use) costs about a tenth of that.

Relevance: kernels that call `barrier(CLK_GLOBAL_MEM_FENCE)` many times per work-group will pay this on
Vortex and not on GPGPU-Sim.
