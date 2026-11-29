// Pointer-chase load-to-use latency, one work-item. Same method as Vortex's
// tests/regression/chase (used by ci/profile_check.py), written in OpenCL so the
// identical kernel runs on Vortex SimX and GPGPU-Sim.
//
// Warm chain: A holds a random cyclic permutation of elements 128 B apart; each
// element stores the word offset of the next one, so each step is one dependent
// load (plus the address arithmetic, the same on both simulators).
// Cold chain: B is never written by the host. The next element comes from an LCG
// that runs independently of the loads; only the loaded value masked to zero at
// run time joins the address, keeping each load dependent on the previous one.
//
// Per-load latency = (cycles(2N) - cycles(N)) / N; everything else cancels.

#define STRIDE_WORDS 32u          /* 128 B */
#define LCG_A 1664525u
#define LCG_C 1013904223u

#define HOT_STEP   p = A[p]
#define HOT_STEP8  HOT_STEP; HOT_STEP; HOT_STEP; HOT_STEP; \
                   HOT_STEP; HOT_STEP; HOT_STEP; HOT_STEP
#define COLD_STEP  i = (i * LCG_A + LCG_C) & last; \
                   p = B[i * STRIDE_WORDS + (p & mask)]
#define COLD_STEP8 COLD_STEP; COLD_STEP; COLD_STEP; COLD_STEP; \
                   COLD_STEP; COLD_STEP; COLD_STEP; COLD_STEP

__kernel void chase(__global const uint* A, __global const uint* B, __global uint* out,
                    uint warm_loads, uint iters, uint cold, uint last, uint mask) {
  uint p = 0;
  if (cold) {
    uint i = 0;
    for (uint n = 0; n < iters; n += 8) {
      COLD_STEP8;
    }
    out[0] = i;
    out[1] = p;
  } else {
    for (uint n = 0; n < warm_loads; ++n) {
      HOT_STEP;
    }
    for (uint n = 0; n < iters; n += 8) {
      HOT_STEP8;
    }
    out[0] = p;
    out[1] = 0;
  }
}
