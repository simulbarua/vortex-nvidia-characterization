/*
 * Link-only stubs for OpenCL entry points that GPGPU-Sim's libOpenCL does not implement.
 * Host helper libraries (e.g. Rodinia's clutils.cpp) reference them without calling them.
 * Built into libcl_gpgpusim_stubs.a and linked after -lOpenCL by gs-run, so a stub is used
 * only when GPGPU-Sim lacks the symbol. A call at run time is reported and fails.
 */
#define CL_TARGET_OPENCL_VERSION 120
#include <CL/cl.h>
#include <stdio.h>

#define STUB(name) \
  fprintf(stderr, "[vnc] unimplemented OpenCL call on GPGPU-Sim: %s\n", name); \
  return CL_INVALID_OPERATION

cl_int clEnqueueCopyBufferToImage(cl_command_queue q, cl_mem s, cl_mem d, size_t o,
                                  const size_t *a, const size_t *b, cl_uint n,
                                  const cl_event *w, cl_event *e) { STUB("clEnqueueCopyBufferToImage"); }
cl_int clEnqueueWriteImage(cl_command_queue q, cl_mem i, cl_bool b, const size_t *o,
                           const size_t *r, size_t rp, size_t sp, const void *p, cl_uint n,
                           const cl_event *w, cl_event *e) { STUB("clEnqueueWriteImage"); }
cl_int clEnqueueReadImage(cl_command_queue q, cl_mem i, cl_bool b, const size_t *o,
                          const size_t *r, size_t rp, size_t sp, void *p, cl_uint n,
                          const cl_event *w, cl_event *e) { STUB("clEnqueueReadImage"); }
cl_int clEnqueueUnmapMemObject(cl_command_queue q, cl_mem m, void *p, cl_uint n,
                               const cl_event *w, cl_event *e) { STUB("clEnqueueUnmapMemObject"); }
cl_mem clCreateImage2D(cl_context c, cl_mem_flags f, const cl_image_format *fmt, size_t w,
                       size_t h, size_t rp, void *p, cl_int *err) {
  fprintf(stderr, "[vnc] unimplemented OpenCL call on GPGPU-Sim: clCreateImage2D\n");
  if (err) *err = CL_INVALID_OPERATION;
  return NULL;
}
cl_mem clCreateImage(cl_context c, cl_mem_flags f, const cl_image_format *fmt,
                     const cl_image_desc *desc, void *p, cl_int *err) {
  fprintf(stderr, "[vnc] unimplemented OpenCL call on GPGPU-Sim: clCreateImage\n");
  if (err) *err = CL_INVALID_OPERATION;
  return NULL;
}
/* Referenced by Parboil's timer library (bench/parboil/<app>/parboil_opencl.c), whose timer code is compiled
 * out in Vortex's port; link-only, like the rest. */
cl_int clEnqueueMarkerWithWaitList(cl_command_queue q, cl_uint n, const cl_event *w, cl_event *e) {
  STUB("clEnqueueMarkerWithWaitList"); }
cl_int clGetEventInfo(cl_event e, cl_event_info p, size_t sz, void *v, size_t *ret) { STUB("clGetEventInfo"); }
cl_int clGetMemObjectInfo(cl_mem m, cl_mem_info p, size_t sz, void *v, size_t *ret) { STUB("clGetMemObjectInfo"); }
