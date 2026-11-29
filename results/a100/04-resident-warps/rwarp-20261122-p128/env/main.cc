// Host for the resident-warp test (kernel.cl), plain OpenCL C API, runs on Vortex
// (POCL) and GPGPU-Sim.
//
//   rwarp -g <work-groups> [-l local] [-s steps] [-p per_warp] [-m lmem_bytes] [-b]
//
// Launches g work-groups of `local` work-items once. Cycles for `steps` chase steps =
// cycles(2S) - cycles(S) from two processes (launch, dispatch and the end code cancel).
#include <CL/opencl.h>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <unistd.h>
#include <vector>

#define CL_CHECK(x) do { cl_int e_ = (x); if (e_ != CL_SUCCESS) { \
  std::fprintf(stderr, "OpenCL error %d at %s:%d: %s\n", e_, __FILE__, __LINE__, #x); std::exit(1); } } while (0)

int main(int argc, char** argv) {
  size_t groups = 1, local = 256;
  unsigned steps = 64, per_warp = 128, lmem_bytes = 0; bool barrier = false;
  int ch;
  while ((ch = getopt(argc, argv, "g:l:s:p:m:bh")) != -1) {
    switch (ch) {
      case 'g': groups = std::strtoull(optarg, nullptr, 0); break;
      case 'l': local = std::strtoull(optarg, nullptr, 0); break;
      case 's': steps = std::atoi(optarg); break;
      case 'p': per_warp = std::atoi(optarg); break;
      case 'm': lmem_bytes = std::atoi(optarg); break;
      case 'b': barrier = true; break;
      default:
        std::printf("Usage: -g groups [-l local] [-s steps] [-p per_warp] [-m lmem_bytes] [-b]\n");
        return ch == 'h' ? 0 : 1;
    }
  }
  if (local % 32 != 0) { std::fprintf(stderr, "local must be a multiple of 32\n"); return 1; }
  const size_t global = groups * local, warps = global / 32;
  const unsigned lmem_words = lmem_bytes / 4;
  if (lmem_words && lmem_words < local) { std::fprintf(stderr, "lmem too small for local\n"); return 1; }

  cl_platform_id platform; cl_device_id device; cl_int err;
  CL_CHECK(clGetPlatformIDs(1, &platform, nullptr));
  CL_CHECK(clGetDeviceIDs(platform, CL_DEVICE_TYPE_DEFAULT, 1, &device, nullptr));
  cl_context ctx = clCreateContext(nullptr, 1, &device, nullptr, nullptr, &err); CL_CHECK(err);
  cl_command_queue q = clCreateCommandQueue(ctx, device, 0, &err); CL_CHECK(err);

  FILE* fp = std::fopen("kernel.cl", "r");
  if (!fp) { std::fprintf(stderr, "cannot open kernel.cl\n"); return 1; }
  std::string src; char buf[4096]; size_t got;
  while ((got = std::fread(buf, 1, sizeof(buf), fp)) > 0) src.append(buf, got);
  std::fclose(fp);
  const char* s = src.c_str(); size_t len = src.size();
  cl_program prog = clCreateProgramWithSource(ctx, 1, &s, &len, &err); CL_CHECK(err);
  std::string opts = "-DLMEM_WORDS=" + std::to_string(lmem_words) + " -DUSE_BARRIER=" + (barrier ? "1" : "0");
  err = clBuildProgram(prog, 1, &device, opts.c_str(), nullptr, nullptr);
  if (err != CL_SUCCESS) {
    size_t lsz = 0; clGetProgramBuildInfo(prog, device, CL_PROGRAM_BUILD_LOG, 0, nullptr, &lsz);
    std::string log(lsz, '\0'); clGetProgramBuildInfo(prog, device, CL_PROGRAM_BUILD_LOG, lsz, &log[0], nullptr);
    std::fprintf(stderr, "build failed (%d):\n%s\n", err, log.c_str()); return 1;
  }

  const size_t elems = warps * per_warp, words = elems * 32;
  std::vector<cl_uint> hchain(words, 0);
  for (size_t w = 0; w < warps; ++w)
    for (unsigned i = 0; i < per_warp; ++i)
      hchain[(w * per_warp + i) * 32] = (cl_uint)(w * per_warp + (i + 1) % per_warp);
  cl_mem dchain = clCreateBuffer(ctx, CL_MEM_READ_ONLY, words * 4, nullptr, &err); CL_CHECK(err);
  cl_mem dout = clCreateBuffer(ctx, CL_MEM_WRITE_ONLY, global * 4, nullptr, &err); CL_CHECK(err);
  CL_CHECK(clEnqueueWriteBuffer(q, dchain, CL_TRUE, 0, words * 4, hchain.data(), 0, nullptr, nullptr));

  cl_kernel k = clCreateKernel(prog, "rwarp", &err); CL_CHECK(err);
  cl_uint csteps = steps, cper = per_warp;
  CL_CHECK(clSetKernelArg(k, 0, sizeof(cl_mem), &dchain));
  CL_CHECK(clSetKernelArg(k, 1, sizeof(cl_mem), &dout));
  CL_CHECK(clSetKernelArg(k, 2, sizeof(cl_uint), &csteps));
  CL_CHECK(clSetKernelArg(k, 3, sizeof(cl_uint), &cper));
  CL_CHECK(clEnqueueNDRangeKernel(q, k, 1, nullptr, &global, &local, 0, nullptr, nullptr));
  CL_CHECK(clFinish(q));

  std::vector<cl_uint> hout(global);
  CL_CHECK(clEnqueueReadBuffer(q, dout, CL_TRUE, 0, global * 4, hout.data(), 0, nullptr, nullptr));
  size_t bad = 0;
  for (size_t i = 0; i < global; ++i)
    if (hout[i] != (cl_uint)((i / 32) * per_warp + steps % per_warp)) ++bad;
  std::printf("rwarp groups=%zu local=%zu warps=%zu steps=%u per_warp=%u lmem_bytes=%u barrier=%d bad=%zu\n",
              groups, local, warps, steps, per_warp, lmem_bytes, barrier ? 1 : 0, bad);
  std::printf(bad ? "FAILED!\n" : "PASSED!\n");

  clReleaseMemObject(dchain); clReleaseMemObject(dout); clReleaseKernel(k);
  clReleaseProgram(prog); clReleaseCommandQueue(q); clReleaseContext(ctx);
  return bad ? 1 : 0;
}
