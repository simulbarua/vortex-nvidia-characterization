// Host for the work-group / barrier cost test (kernel.cl), plain OpenCL C API, runs on Vortex
// (POCL) and GPGPU-Sim.
//   wgcost -g <work-groups> [-l local] [-n rounds]     (rounds = NBAR, two barriers each)
#include <CL/opencl.h>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <unistd.h>
#include <vector>

#define CL_CHECK(x) do { cl_int e_ = (x); if (e_ != CL_SUCCESS) { \
  std::fprintf(stderr, "OpenCL error %d at %s:%d: %s\n", e_, __FILE__, __LINE__, #x); std::exit(1); } } while (0)

int main(int argc, char** argv) {
  size_t groups = 1, local = 256; int nbar = 0, ch;
  while ((ch = getopt(argc, argv, "g:l:n:h")) != -1) {
    switch (ch) {
      case 'g': groups = std::strtoull(optarg, nullptr, 0); break;
      case 'l': local = std::strtoull(optarg, nullptr, 0); break;
      case 'n': nbar = std::atoi(optarg); break;
      default: std::printf("Usage: -g groups [-l local] [-n rounds]\n"); return ch == 'h' ? 0 : 1;
    }
  }
  if (local > 1024 || (local & (local - 1))) { std::fprintf(stderr, "local must be a power of two <= 1024\n"); return 1; }
  const size_t global = groups * local;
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
  std::string opts = "-DNBAR=" + std::to_string(nbar);
  err = clBuildProgram(prog, 1, &device, opts.c_str(), nullptr, nullptr);
  if (err != CL_SUCCESS) {
    size_t lsz = 0; clGetProgramBuildInfo(prog, device, CL_PROGRAM_BUILD_LOG, 0, nullptr, &lsz);
    std::string log(lsz, '\0'); clGetProgramBuildInfo(prog, device, CL_PROGRAM_BUILD_LOG, lsz, &log[0], nullptr);
    std::fprintf(stderr, "build failed (%d):\n%s\n", err, log.c_str()); return 1;
  }
  cl_mem dout = clCreateBuffer(ctx, CL_MEM_WRITE_ONLY, global * 4, nullptr, &err); CL_CHECK(err);
  cl_kernel k = clCreateKernel(prog, "wgcost", &err); CL_CHECK(err);
  CL_CHECK(clSetKernelArg(k, 0, sizeof(cl_mem), &dout));
  CL_CHECK(clEnqueueNDRangeKernel(q, k, 1, nullptr, &global, &local, 0, nullptr, nullptr));
  CL_CHECK(clFinish(q));
  std::vector<cl_uint> hout(global);
  CL_CHECK(clEnqueueReadBuffer(q, dout, CL_TRUE, 0, global * 4, hout.data(), 0, nullptr, nullptr));
  size_t bad = 0;
  for (size_t i = 0; i < global; ++i) {
    const size_t base = i - i % local;   // after nbar rounds: value of item (lid + nbar) % local, + nbar
    const cl_uint want = nbar ? (cl_uint)(base + (i % local + nbar) % local + nbar) : (cl_uint)i;
    if (hout[i] != want) ++bad;
  }
  std::printf("wgcost groups=%zu local=%zu rounds=%d bad=%zu\n", groups, local, nbar, bad);
  std::printf(bad ? "FAILED!\n" : "PASSED!\n");
  clReleaseMemObject(dout); clReleaseKernel(k); clReleaseProgram(prog);
  clReleaseCommandQueue(q); clReleaseContext(ctx);
  return bad ? 1 : 0;
}
