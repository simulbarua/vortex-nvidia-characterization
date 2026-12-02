# syntax=docker/dockerfile:1
#
# One image with both simulators, set up to run the same OpenCL program on each:
#   - Vortex SimX (RISC-V GPU, 64-bit, hardware profiles) with the Vortex POCL OpenCL runtime
#   - GPGPU-Sim (Accel-Sim dev branch) in execution-driven mode, with its OpenCL
#     runtime repaired and OpenCL C compiled to PTX by clang + libclc
# No NVIDIA GPU, driver or traces are needed.
#
# Build with env/build.sh (it passes the build args and checks the toolchain download).

ARG CUDA_IMAGE=nvidia/cuda:11.8.0-devel-ubuntu22.04

# CUDA is used only for ptxas (register counts for occupancy) and for the headers
# and nvcc version check that the GPGPU-Sim build needs. Only those pieces are copied.
FROM ${CUDA_IMAGE} AS cuda

FROM ubuntu:22.04

ARG APT_MIRROR=
ARG UID=1000
ARG GID=1000
ENV DEBIAN_FRONTEND=noninteractive

RUN if [ -n "$APT_MIRROR" ]; then \
      sed -i "s#http://archive.ubuntu.com/ubuntu#${APT_MIRROR}#g; s#http://security.ubuntu.com/ubuntu#${APT_MIRROR}#g" /etc/apt/sources.list; \
    fi \
 && apt-get update && apt-get install -y --no-install-recommends \
      build-essential cmake python3 git ca-certificates bzip2 file time less ccache \
      bison flex zlib1g-dev xutils-dev libgl-dev \
      ocl-icd-opencl-dev opencl-headers \
      clang-14 llvm-14 libclc-14 libclc-14-dev \
      libxml2 libedit2 uuid-dev libboost-serialization-dev libpng-dev \
 && rm -rf /var/lib/apt/lists/*

# Reuse the group if the GID already exists in Ubuntu (e.g. GID 20 on macOS is "dialout" there).
RUN (getent group ${GID} >/dev/null || groupadd -g ${GID} dev) \
 && useradd -m -o -u ${UID} -g ${GID} -s /bin/bash dev \
 && mkdir -p /work && chown ${UID}:${GID} /work

# ---- CUDA 11.8 subset -------------------------------------------------------
COPY --from=cuda /usr/local/cuda-11.8/bin/nvcc /usr/local/cuda-11.8/bin/nvcc.profile \
                 /usr/local/cuda-11.8/bin/ptxas /usr/local/cuda-11.8/bin/cuobjdump /opt/cuda/bin/
COPY --from=cuda /usr/local/cuda-11.8/targets/x86_64-linux/include /opt/cuda/include
ENV CUDA_INSTALL_PATH=/opt/cuda PTXAS_CUDA_INSTALL_PATH=/opt/cuda

# ---- Vortex prebuilt toolchain v3.0.2, 64-bit parts (llvm-vortex, riscv64 gcc, libc, POCL) --
# Parts come from env/downloads (env/fetch_toolchain.sh) and are checked against
# the committed checksum list before extraction.
COPY env/vortex-toolchain-v3.0.2.sha256 /tmp/vortex-toolchain.sha256
RUN --mount=type=bind,source=env/downloads/vortex-toolchain-v3.0.2,target=/tmp/tc \
    set -eux; cd /tmp/tc; sha256sum -c /tmp/vortex-toolchain.sha256; \
    T=/opt/vortex-tools; mkdir -p $T; \
    cat llvm-vortex/ubuntu/focal/llvm-vortex.tar.bz2.parta* | tar xj -C $T; \
    cat riscv64-gnu-toolchain/ubuntu/focal/riscv64-gnu-toolchain.tar.bz2.parta* | tar xj -C $T; \
    tar xjf pocl/ubuntu/focal/pocl.tar.bz2 -C $T; \
    tar xjf libc64/libc64.tar.bz2 -C $T; \
    tar xjf libcrt64/libcrt64.tar.bz2 -C $T; \
    mkdir -p $T/pocl/etc/OpenCL/vendors; \
    ls $T/pocl/lib/libpocl.so.*.* | head -1 > $T/pocl/etc/OpenCL/vendors/pocl.icd; \
    cat $T/pocl/etc/OpenCL/vendors/pocl.icd; ls $T
ENV TOOLDIR=/opt/vortex-tools

RUN mkdir -p /opt/vortex /opt/gpgpu-sim /opt/vnc/bin && chown ${UID}:${GID} /opt/vortex /opt/gpgpu-sim
USER dev

# ---- Vortex SimX, 64-bit, built for one GPU profile ---------------------------------
# The project's profile overlays (gpus/<gpu>/vortex/*.json, e.g. a100_ocl = upstream a100 with one
# core and no tensor cores) are added to Vortex's profiles/. VX_PROFILE is the build's default
# profile; runs pick another with PROFILE=<name> (vx-run rebuilds SimX for it).
ARG VX_PROFILE=a100_ocl
COPY --chown=${UID}:${GID} simulators/vortex /opt/vortex
COPY --chown=${UID}:${GID} gpus/ /tmp/gpus/
RUN set -eux; cp /tmp/gpus/*/vortex/*.json /opt/vortex/profiles/; ls /opt/vortex/profiles; \
    mkdir /opt/vortex/build; cd /opt/vortex/build; \
    ../configure --xlen=64 --tooldir=/opt/vortex-tools --profile=$VX_PROFILE; \
    grep -E "^(XLEN|PROFILE|TOOLDIR)" config.mk; \
    make -s third_party -j"$(nproc)"; \
    make -s -C sim/simx -j"$(nproc)"; \
    make -s -C sw/kernel; \
    make -s -C sw/runtime/stub; \
    make -s -C sw/runtime/simx; \
    ls -l sw/runtime/
ENV VORTEX_HOME=/opt/vortex VORTEX_BUILD=/opt/vortex/build

# ---- GPGPU-Sim with the OpenCL fixes and 64 CTAs per SM (env/patches/gpgpu-sim) ----
COPY --chown=${UID}:${GID} simulators/gpgpu-sim /opt/gpgpu-sim
COPY --chown=${UID}:${GID} env/patches/gpgpu-sim /tmp/gpgpu-sim-patches
ENV GPGPUSIM_ROOT=/opt/gpgpu-sim GPGPUSIM_CONFIG=gcc-11.4.0/cuda-11080/release \
    NVOPENCL_LIBDIR=/usr/lib/x86_64-linux-gnu NVOPENCL_INCDIR=/usr/include
RUN set -eux; cd /opt/gpgpu-sim; \
    for p in /tmp/gpgpu-sim-patches/*.patch; do patch -p1 < "$p"; done; \
    bash -c 'source setup_environment release >/dev/null && test "$GPGPUSIM_CONFIG" = gcc-11.4.0/cuda-11080/release && make -j"$(nproc)" >/tmp/gpgpusim-build.log 2>&1 || { tail -40 /tmp/gpgpusim-build.log; exit 1; }'; \
    L=lib/$GPGPUSIM_CONFIG; test -f $L/libOpenCL.so; \
    SON=$(objdump -p $L/libOpenCL.so | awk '/SONAME/{print $2}'); ln -sf libOpenCL.so $L/$SON; \
    W=build/$GPGPUSIM_CONFIG/libopencl/bin/nvopencl_wrapper; mv $W $W.nvidia; ln -s /opt/vnc/bin/ocl2ptx $W; \
    ls -l $L build/$GPGPUSIM_CONFIG/libopencl/bin

USER root
# ---- Project helpers (last, so editing a script does not rebuild the simulators) --
COPY env/scripts/ /opt/vnc/bin/
COPY env/stubs/ /opt/vnc/src/stubs/
RUN set -eux; chmod +x /opt/vnc/bin/*; mkdir -p /opt/vnc/lib; \
    gcc -O2 -c /opt/vnc/src/stubs/cl_unimplemented.c -o /tmp/cl_unimplemented.o; \
    ar rcs /opt/vnc/lib/libcl_gpgpusim_stubs.a /tmp/cl_unimplemented.o; rm /tmp/cl_unimplemented.o
ENV PATH=/opt/vnc/bin:${PATH}

# ---- Version record ---------------------------------------------------------------
ARG VORTEX_COMMIT=unknown
ARG GPGPUSIM_COMMIT=unknown
ARG REPO_COMMIT=unknown
RUN { echo "repo            $REPO_COMMIT"; \
      echo "vortex          $VORTEX_COMMIT"; \
      echo "gpgpu-sim       $GPGPUSIM_COMMIT (+ env/patches/gpgpu-sim)"; \
      echo "vortex-toolchain v3.0.2 (vortex-toolchain-prebuilt 6cff3efd, ubuntu/focal, 64-bit)"; \
      echo "vortex profile  $VX_PROFILE (default)"; \
      echo "cuda subset     $(/opt/cuda/bin/ptxas --version | tail -1)"; \
      echo "clang/libclc    $(clang-14 --version | head -1)"; \
      echo "host gcc        $(gcc --version | head -1)"; } > /opt/vnc/VERSIONS
LABEL org.opencontainers.image.title="vortex-nvidia-characterization environment" \
      vnc.vortex.commit=$VORTEX_COMMIT vnc.gpgpusim.commit=$GPGPUSIM_COMMIT vnc.repo.commit=$REPO_COMMIT

USER dev
ENV RUNS=/work/runs
WORKDIR /work
CMD ["bash"]
