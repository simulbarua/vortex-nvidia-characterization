// Pointer-chase load-to-use latency, one work-item, written to match Vortex's
// tests/regression/chase (the test ci/profile_check.py calibrates profiles with):
// each timed step is a bare dependent load of a 64-bit device pointer.
//
// Warm chain: the host stores, in the first 8 bytes of each 128 B element, the
// index of the next element. A setup pass in the kernel rewrites each one into
// the element's absolute device address (OpenCL hosts cannot know device
// addresses), so the timed loop is p = *p with no address arithmetic.
// Cold chain: same code shape as Vortex's: an LCG picks the next element of a
// buffer the host never writes; only the loaded value masked to zero at run time
// joins the byte address, keeping each load dependent on the previous one.
//
// Per-load latency = (cycles(2N) - cycles(N)) / N; setup and warm-up cancel.

#define STRIDE 128ul
#define LCG_A  1664525u
#define LCG_C  1013904223u

#define HOT_STEP   p = *(__global const ulong*)p
#define HOT_STEP8  HOT_STEP; HOT_STEP; HOT_STEP; HOT_STEP; \
                   HOT_STEP; HOT_STEP; HOT_STEP; HOT_STEP
#define COLD_STEP  i = (i * LCG_A + LCG_C) & last; \
                   p = *(__global const ulong*)(base + (ulong)i * STRIDE + (p & mask))
#define COLD_STEP8 COLD_STEP; COLD_STEP; COLD_STEP; COLD_STEP; \
                   COLD_STEP; COLD_STEP; COLD_STEP; COLD_STEP

__kernel void pchase(__global ulong* A, __global const uchar* B, __global ulong* out,
                     uint elements, uint warm_loads, uint iters, uint cold, uint last, ulong mask) {
  if (cold) {
    ulong base = (ulong)B;
    ulong p = 0;
    uint i = 0;
    for (uint n = 0; n < iters; n += 8) {
      COLD_STEP8;
    }
    out[0] = i;
    out[1] = p;
  } else {
    const uint W = STRIDE / sizeof(ulong);
    for (uint e = 0; e < elements; ++e) {
      ulong next = A[e * W];
      A[e * W] = (ulong)(A + next * W);
    }
    ulong p = (ulong)A;
    for (uint n = 0; n < warm_loads; ++n) {
      HOT_STEP;
    }
    for (uint n = 0; n < iters; n += 8) {
      HOT_STEP8;
    }
    out[0] = (p - (ulong)A) / STRIDE;
    out[1] = 0;
  }
}
