// Resident-warp test (our own kernel, not from a benchmark suite).
//
// Every warp follows its own chain of dependent global loads, and all 32 lanes of a
// warp load the same address, so a warp issues one memory request per step and the
// load/store units stay far from busy: the run is bound by load latency, not by
// throughput. Warps that are resident at the same time overlap their chains
// completely; warps beyond the resident limit wait for a free slot. The time
// therefore grows in whole waves: about ceil(launched / resident) x steps x latency.
//
// Chain: element e (128 B apart, one cache line on both simulators) holds the index
// of the next element. Warp w owns elements [w*per_warp, (w+1)*per_warp) and starts at
// the first; each element is loaded once per run, so every load misses the L1.
// per_warp should be odd (the sweep uses 131): with a power of two (128 elements =
// 16 KB per warp) the warps hit the same L1 set at every step, which on GPGPU-Sim's
// linearly indexed 256-set L1 serialises them (LINE_ALLOC_FAIL), see results/rwarp-*-p128.
//
// Build options: LMEM_WORDS (uints of __local memory per work-group, 0 = none) and
// USE_BARRIER (1 = one work-group barrier at the end). Both act only after the chase.
#ifndef LMEM_WORDS
#define LMEM_WORDS 0
#endif
#ifndef USE_BARRIER
#define USE_BARRIER 0
#endif
#define ELEM_WORDS 32u   // 128 B per chain element

__kernel void rwarp(__global const uint* chain, __global uint* out, uint steps, uint per_warp) {
#if LMEM_WORDS > 0
  __local uint buf[LMEM_WORDS];
#endif
  const uint gid = get_global_id(0);
  const uint start = (gid / 32u) * per_warp;   // same for all lanes of a warp
  uint p = start;
  for (uint n = 0; n < steps; ++n)
    p = chain[p * ELEM_WORDS];
#if LMEM_WORDS > 0
  // Spread one store per work-item over the whole array, then read a neighbour's.
  // p - start is the same on every work-item, so the result stays checkable.
  const uint lid = get_local_id(0), lsz = get_local_size(0);
  const uint gap = LMEM_WORDS / lsz;
  buf[lid * gap] = p - start;
  barrier(CLK_LOCAL_MEM_FENCE);
  p = start + buf[((lid + 1) % lsz) * gap];
#elif USE_BARRIER
  barrier(CLK_GLOBAL_MEM_FENCE);
#endif
  out[gid] = p;
}
