// Kernels taken unchanged from BabelStream (UoB-HPC/BabelStream, src/ocl/OCLStream.cpp,
// commit a992a272c31505a3f5c190bc96a668afa54102b7), Copyright 2015-16 Tom Deakin,
// Simon McIntosh-Smith, University of Bristol HPC; see BABELSTREAM_LICENSE.
// Left out: stream_dot (it takes a __local buffer as a kernel argument, which
// GPGPU-Sim's OpenCL runtime does not support). TYPE and startScalar come from the
// build options, as in BabelStream ("-DstartScalar=0.4 -DTYPE=float", its --float mode:
// the Vortex OpenCL device does not offer cl_khr_fp64).
// Kernel names: GPGPU-Sim's PTX parser reads an entry named "mul" or "add" as the PTX
// instruction and stops, so those two are renamed here; the kernel text is unchanged.
// DIAGNOSTIC COPY (bandwidth-limit study): adds triad_n below, which is NOT a BabelStream
// kernel. Results from the unchanged kernels are "based on a variant of the BabelStream benchmark code".
#define mul stream_mul
#define add stream_add


  constant TYPE scalar = startScalar;

  kernel void init(
    global TYPE * restrict a,
    global TYPE * restrict b,
    global TYPE * restrict c,
    TYPE initA, TYPE initB, TYPE initC)
  {
    const size_t i = get_global_id(0);
    a[i] = initA;
    b[i] = initB;
    c[i] = initC;
  }

  kernel void copy(
    global const TYPE * restrict a,
    global TYPE * restrict c)
  {
    const size_t i = get_global_id(0);
    c[i] = a[i];
  }

  kernel void mul(
    global TYPE * restrict b,
    global const TYPE * restrict c)
  {
    const size_t i = get_global_id(0);
    b[i] = scalar * c[i];
  }

  kernel void add(
    global const TYPE * restrict a,
    global const TYPE * restrict b,
    global TYPE * restrict c)
  {
    const size_t i = get_global_id(0);
    c[i] = a[i] + b[i];
  }

  kernel void triad(
    global TYPE * restrict a,
    global const TYPE * restrict b,
    global const TYPE * restrict c)
  {
    const size_t i = get_global_id(0);
    a[i] = b[i] + scalar * c[i];
  }
  kernel void nstream(
    global TYPE * restrict a,
    global const TYPE * restrict b,
    global const TYPE * restrict c)
  {
    const size_t i = get_global_id(0);
    a[i] += b[i] + scalar * c[i];
  }

  // Diagnostic, not BabelStream: the triad statement for ITEMS elements per work-item,
  // grid-stride so each step stays coalesced. Spreads the per-work-group start-up over
  // ITEMS times more data.
  kernel void triad_n(
    global TYPE * restrict a,
    global const TYPE * restrict b,
    global const TYPE * restrict c)
  {
    const size_t g = get_global_size(0);
    size_t i = get_global_id(0);
    for (int j = 0; j < ITEMS; ++j, i += g)
      a[i] = b[i] + scalar * c[i];
  }
