// Work-group and barrier cost test (our own kernel, not from a benchmark suite).
// Each work-item does almost nothing: NBAR rounds of "write my value to __local, barrier, read
// my right neighbour's value + 1, barrier", then one store (local size a power of two). With NBAR = 0 a run measures the cost
// of starting and ending work-groups; the slope over the number of work-groups is the cost of one
// more work-group. The difference between NBAR = 8 and 0 is the cost of 16 barrier calls.
// Build option: NBAR (rounds, two barriers each; default 0).
#ifndef NBAR
#define NBAR 0
#endif
__kernel void wgcost(__global uint* out) {
  const uint gid = get_global_id(0);
  uint v = gid;
#if NBAR > 0
  __local uint buf[1024];
  const uint lid = get_local_id(0), lsz = get_local_size(0);
  for (int b = 0; b < NBAR; ++b) {
    buf[lid] = v;
    barrier(CLK_LOCAL_MEM_FENCE);
    v = buf[(lid + 1) & (lsz - 1)] + 1;   // local size must be a power of two
    barrier(CLK_LOCAL_MEM_FENCE);
  }
#endif
  out[gid] = v;
}
