// Host for the OpenCL pointer chase with device pointers (see kernel.cl). Runs unchanged on Vortex
// (POCL) and GPGPU-Sim. Options follow Vortex's tests/regression/chase:
//   -b <bytes>   footprint (elements are 128 B apart)
//   -i <iters>   timed dependent loads (multiple of 8)
//   -w <passes>  warm passes over the whole chain before the timed loads
//   -c           cold chain over a buffer the host never writes (DRAM latency)
#include <CL/opencl.h>
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <numeric>
#include <random>
#include <string>
#include <unistd.h>
#include <vector>

#define CL_CHECK(x) do { cl_int e_ = (x); if (e_ != CL_SUCCESS) { \
  std::fprintf(stderr, "OpenCL error %d at %s:%d: %s\n", e_, __FILE__, __LINE__, #x); std::exit(1); } } while (0)

static const unsigned STRIDE_WORDS = 16, STRIDE = 128;   // 16 x 8 B
static const unsigned LCG_A = 1664525u, LCG_C = 1013904223u;

int main(int argc, char** argv) {
  size_t bytes = 1 << 16;
  unsigned iters = 256, warm = 1, cold = 0;
  int c;
  while ((c = getopt(argc, argv, "b:i:w:ch")) != -1) {
    switch (c) {
      case 'b': bytes = std::strtoull(optarg, nullptr, 0); break;
      case 'i': iters = std::atoi(optarg); break;
      case 'w': warm = std::atoi(optarg); break;
      case 'c': cold = 1; break;
      default: std::printf("Usage: [-b bytes] [-i iters] [-w warm passes] [-c]\n"); return c == 'h' ? 0 : 1;
    }
  }
  unsigned m = bytes / STRIDE;
  if (m < 2 || iters % 8 != 0 || (cold && ((m & (m - 1)) != 0 || iters > m))) {
    std::fprintf(stderr, "need >= 2 elements, iters a multiple of 8; a cold chain needs a power-of-two element count >= iters\n");
    return 1;
  }

  // Same permutation as Vortex's chase: shuffle all but the first element.
  std::vector<unsigned> perm(m);
  std::iota(perm.begin(), perm.end(), 0);
  std::mt19937 rng(1);
  std::shuffle(perm.begin() + 1, perm.end(), rng);
  std::vector<cl_ulong> host(bytes / 8, 0);   // next element index; the kernel turns it into an address
  for (unsigned k = 0; k < m; ++k)
    host[perm[k] * STRIDE_WORDS] = perm[(k + 1) % m];
  unsigned warm_loads = cold ? 0 : warm * m;

  cl_platform_id platform; cl_device_id device; cl_int err;
  CL_CHECK(clGetPlatformIDs(1, &platform, nullptr));
  CL_CHECK(clGetDeviceIDs(platform, CL_DEVICE_TYPE_DEFAULT, 1, &device, nullptr));
  cl_context ctx = clCreateContext(nullptr, 1, &device, nullptr, nullptr, &err); CL_CHECK(err);
  cl_command_queue q = clCreateCommandQueue(ctx, device, 0, &err); CL_CHECK(err);

  FILE* fp = std::fopen("kernel.cl", "r");
  if (!fp) { std::fprintf(stderr, "cannot open kernel.cl\n"); return 1; }
  std::string src; char buf[4096]; size_t n;
  while ((n = std::fread(buf, 1, sizeof(buf), fp)) > 0) src.append(buf, n);
  std::fclose(fp);
  const char* s = src.c_str(); size_t len = src.size();
  cl_program prog = clCreateProgramWithSource(ctx, 1, &s, &len, &err); CL_CHECK(err);
  CL_CHECK(clBuildProgram(prog, 1, &device, nullptr, nullptr, nullptr));
  cl_kernel k = clCreateKernel(prog, "pchase", &err); CL_CHECK(err);

  // A is uploaded (warm chain); B is created but never written (cold chain).
  cl_mem a = clCreateBuffer(ctx, CL_MEM_READ_WRITE, cold ? STRIDE : bytes, nullptr, &err); CL_CHECK(err);
  cl_mem b = clCreateBuffer(ctx, CL_MEM_READ_ONLY, cold ? bytes : STRIDE, nullptr, &err); CL_CHECK(err);
  cl_mem o = clCreateBuffer(ctx, CL_MEM_WRITE_ONLY, 2 * sizeof(cl_ulong), nullptr, &err); CL_CHECK(err);
  if (!cold) CL_CHECK(clEnqueueWriteBuffer(q, a, CL_TRUE, 0, bytes, host.data(), 0, nullptr, nullptr));

  cl_uint last = m - 1, elements = cold ? 0 : m; cl_ulong mask = 0;
  CL_CHECK(clSetKernelArg(k, 0, sizeof(cl_mem), &a));
  CL_CHECK(clSetKernelArg(k, 1, sizeof(cl_mem), &b));
  CL_CHECK(clSetKernelArg(k, 2, sizeof(cl_mem), &o));
  CL_CHECK(clSetKernelArg(k, 3, sizeof(cl_uint), &elements));
  CL_CHECK(clSetKernelArg(k, 4, sizeof(cl_uint), &warm_loads));
  CL_CHECK(clSetKernelArg(k, 5, sizeof(cl_uint), &iters));
  CL_CHECK(clSetKernelArg(k, 6, sizeof(cl_uint), &cold));
  CL_CHECK(clSetKernelArg(k, 7, sizeof(cl_uint), &last));
  CL_CHECK(clSetKernelArg(k, 8, sizeof(cl_ulong), &mask));
  size_t global = 1, local = 1;
  CL_CHECK(clEnqueueNDRangeKernel(q, k, 1, nullptr, &global, &local, 0, nullptr, nullptr));
  cl_ulong out[2];
  CL_CHECK(clEnqueueReadBuffer(q, o, CL_TRUE, 0, sizeof(out), out, 0, nullptr, nullptr));

  // CPU reference
  cl_ulong expect = 0;
  if (cold) {
    for (unsigned t = 0; t < iters; ++t) expect = (expect * LCG_A + LCG_C) & last;
  } else {
    for (unsigned long t = 0; t < (unsigned long)warm_loads + iters; ++t) expect = host[expect * STRIDE_WORDS];
  }
  std::printf("chase bytes=%zu elements=%u warm=%u iters=%u cold=%u result=%llu expected=%llu\n",
              bytes, m, warm, iters, cold, (unsigned long long)out[0], (unsigned long long)expect);
  bool ok = out[0] == expect;
  std::printf(ok ? "PASSED!\n" : "FAILED!\n");

  clReleaseMemObject(a); clReleaseMemObject(b); clReleaseMemObject(o);
  clReleaseKernel(k); clReleaseProgram(prog); clReleaseCommandQueue(q); clReleaseContext(ctx);
  return ok ? 0 : 1;
}
