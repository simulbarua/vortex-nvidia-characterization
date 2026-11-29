// DIAGNOSTIC COPY of ubench/stream/main.cc: adds -k triad_n and -m <items per work-item>.
// Host for the BabelStream kernels in kernel.cl, written against the plain OpenCL C API
// so the same program runs on Vortex (POCL) and GPGPU-Sim. Results from it are "based
// on a variant of the BabelStream benchmark code" (see BABELSTREAM_LICENSE).
//
// What follows BabelStream: kernels, start values (a=0.1, b=0.2, c=0.0, scalar=0.4),
// device-side init kernel, array-size-sized 1-D NDRange, the gold-value check, and the
// bytes counted per kernel (copy/mul 2 arrays, add/triad 3, nstream 4).
// What differs: one kernel per process, run -r times in a row ("isolated" order); an
// explicit work-group size (BabelStream leaves it to the runtime, which would differ
// between the two simulators); no host timing (the simulators' cycle counts are used:
// cycles per launch = cycles(2R) - cycles(R), over R, from two processes).
//
//   stream -k <copy|mul|add|triad|nstream> -n <elements> [-r repeats] [-l local] [-d]
// Default type float (BabelStream --float); -d for double where the device supports it.
// mul/add are built as stream_mul/stream_add (see kernel.cl).
#include <CL/opencl.h>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <string>
#include <unistd.h>
#include <vector>

#define CL_CHECK(x) do { cl_int e_ = (x); if (e_ != CL_SUCCESS) { \
  std::fprintf(stderr, "OpenCL error %d at %s:%d: %s\n", e_, __FILE__, __LINE__, #x); std::exit(1); } } while (0)

static const double startA = 0.1, startB = 0.2, startC = 0.0, startScalar = 0.4;

template <typename T>
static int run(const std::string& kname, size_t n, unsigned repeats, size_t local, unsigned items) {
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
  std::string opts = std::string("-DstartScalar=0.4 -DTYPE=") + (sizeof(T) == 8 ? "double" : "float") + " -DITEMS=" + std::to_string(items);
  err = clBuildProgram(prog, 1, &device, opts.c_str(), nullptr, nullptr);
  if (err != CL_SUCCESS) {
    size_t lsz = 0; clGetProgramBuildInfo(prog, device, CL_PROGRAM_BUILD_LOG, 0, nullptr, &lsz);
    std::string log(lsz, '\0'); clGetProgramBuildInfo(prog, device, CL_PROGRAM_BUILD_LOG, lsz, &log[0], nullptr);
    std::fprintf(stderr, "build failed (%d):\n%s\n", err, log.c_str()); return 1;
  }

  size_t bytes = n * sizeof(T);
  cl_mem a = clCreateBuffer(ctx, CL_MEM_READ_WRITE, bytes, nullptr, &err); CL_CHECK(err);
  cl_mem b = clCreateBuffer(ctx, CL_MEM_READ_WRITE, bytes, nullptr, &err); CL_CHECK(err);
  cl_mem c = clCreateBuffer(ctx, CL_MEM_READ_WRITE, bytes, nullptr, &err); CL_CHECK(err);
  size_t global = n;

  // init on the device, as BabelStream does
  cl_kernel ki = clCreateKernel(prog, "init", &err); CL_CHECK(err);
  T ia = startA, ib = startB, ic = startC;
  CL_CHECK(clSetKernelArg(ki, 0, sizeof(cl_mem), &a));
  CL_CHECK(clSetKernelArg(ki, 1, sizeof(cl_mem), &b));
  CL_CHECK(clSetKernelArg(ki, 2, sizeof(cl_mem), &c));
  CL_CHECK(clSetKernelArg(ki, 3, sizeof(T), &ia));
  CL_CHECK(clSetKernelArg(ki, 4, sizeof(T), &ib));
  CL_CHECK(clSetKernelArg(ki, 5, sizeof(T), &ic));
  CL_CHECK(clEnqueueNDRangeKernel(q, ki, 1, nullptr, &global, &local, 0, nullptr, nullptr));

  // kernel under test; argument lists as in BabelStream
  std::string entry = (kname == "mul" || kname == "add") ? "stream_" + kname : kname;
  cl_kernel k = clCreateKernel(prog, entry.c_str(), &err); CL_CHECK(err);
  std::vector<cl_mem> args;
  unsigned arrays;
  if (kname == "copy")         { args = {a, c};    arrays = 2; }
  else if (kname == "mul")     { args = {b, c};    arrays = 2; }
  else if (kname == "add")     { args = {a, b, c}; arrays = 3; }
  else if (kname == "triad")   { args = {a, b, c}; arrays = 3; }
  else if (kname == "triad_n") { args = {a, b, c}; arrays = 3; }
  else if (kname == "nstream") { args = {a, b, c}; arrays = 4; }
  else { std::fprintf(stderr, "unknown kernel %s\n", kname.c_str()); return 1; }
  for (cl_uint i = 0; i < args.size(); ++i) CL_CHECK(clSetKernelArg(k, i, sizeof(cl_mem), &args[i]));
  size_t kglobal = (kname == "triad_n") ? n / items : global;
  for (unsigned r = 0; r < repeats; ++r)
    CL_CHECK(clEnqueueNDRangeKernel(q, k, 1, nullptr, &kglobal, &local, 0, nullptr, nullptr));
  CL_CHECK(clFinish(q));

  std::vector<T> ha(n), hb(n), hc(n);
  CL_CHECK(clEnqueueReadBuffer(q, a, CL_TRUE, 0, bytes, ha.data(), 0, nullptr, nullptr));
  CL_CHECK(clEnqueueReadBuffer(q, b, CL_TRUE, 0, bytes, hb.data(), 0, nullptr, nullptr));
  CL_CHECK(clEnqueueReadBuffer(q, c, CL_TRUE, 0, bytes, hc.data(), 0, nullptr, nullptr));

  // gold values, BabelStream's check_solution in isolated order
  T ga = startA, gb = startB, gc = startC; const T scalar = startScalar;
  for (unsigned r = 0; r < repeats; ++r) {
    if (kname == "copy") gc = ga;
    else if (kname == "mul") gb = scalar * gc;
    else if (kname == "add") gc = ga + gb;
    else if (kname == "triad" || kname == "triad_n") ga = gb + scalar * gc;
    else ga += gb + scalar * gc;
  }
  double ea = 0, eb = 0, ec = 0;
  for (size_t i = 0; i < n; ++i) {
    ea += std::fabs(ha[i] - ga); eb += std::fabs(hb[i] - gb); ec += std::fabs(hc[i] - gc);
  }
  ea /= n; eb /= n; ec /= n;
  const double eps = std::numeric_limits<T>::epsilon() * 100.0;
  bool ok = (ga == 0 ? ea : ea / std::fabs(ga)) <= eps && (gb == 0 ? eb : eb / std::fabs(gb)) <= eps
         && (gc == 0 ? ec : ec / std::fabs(gc)) <= eps;
  std::printf("stream kernel=%s type=%s elements=%zu array_bytes=%zu local=%zu repeats=%u bytes_per_launch=%zu\n",
              kname.c_str(), sizeof(T) == 8 ? "double" : "float", n, bytes, local, repeats,
              (size_t)arrays * bytes);
  std::printf("avg abs error a=%g b=%g c=%g\n", ea, eb, ec);
  std::printf(ok ? "PASSED!\n" : "FAILED!\n");

  clReleaseMemObject(a); clReleaseMemObject(b); clReleaseMemObject(c);
  clReleaseKernel(k); clReleaseKernel(ki); clReleaseProgram(prog);
  clReleaseCommandQueue(q); clReleaseContext(ctx);
  return ok ? 0 : 1;
}

int main(int argc, char** argv) {
  std::string kname = "triad";
  size_t n = 1 << 16, local = 256;
  unsigned repeats = 1, items = 1; bool use_float = true;
  int ch;
  while ((ch = getopt(argc, argv, "k:n:r:l:m:dh")) != -1) {
    switch (ch) {
      case 'k': kname = optarg; break;
      case 'n': n = std::strtoull(optarg, nullptr, 0); break;
      case 'r': repeats = std::atoi(optarg); break;
      case 'l': local = std::strtoull(optarg, nullptr, 0); break;
      case 'm': items = std::atoi(optarg); break;
      case 'd': use_float = false; break;
      default:
        std::printf("Usage: -k <copy|mul|add|triad|nstream> -n elements [-r repeats] [-l local] [-d]\n");
        return ch == 'h' ? 0 : 1;
    }
  }
  if (n % ((size_t)local * items) != 0) { std::fprintf(stderr, "elements must be a multiple of local*items\n"); return 1; }
  if (n % local != 0) { std::fprintf(stderr, "elements must be a multiple of the work-group size\n"); return 1; }
  return use_float ? run<float>(kname, n, repeats, local, items) : run<double>(kname, n, repeats, local, items);
}
