#!/bin/bash
# Build the environment image.
#
#   env/build.sh                 # tag vnc-env:latest
#   IMAGE=vnc-env:test env/build.sh
#   APT_MIRROR=http://mirror.math.princeton.edu/pub/ubuntu env/build.sh
#   VX_PROFILE=h100_ocl env/build.sh   # SimX prebuilt for another GPU's profile (runs then skip the rebuild)
#
# The image is built for the calling user's UID/GID so files written under /work
# (the repo, mounted by env/shell.sh) stay owned by you.
set -euo pipefail
cd "$(dirname "$0")/.."
IMAGE=${IMAGE:-vnc-env:latest}

git submodule status | grep -q '^[-+U]' && { echo "build.sh: submodules missing or not at the pinned commit:"; git submodule status; exit 1; }
env/fetch_toolchain.sh

# The image is x86_64 only (CUDA ptxas and the Vortex toolchain are x86_64); on Apple Silicon it runs under emulation.
DOCKER_BUILDKIT=1 docker build --platform linux/amd64 -f env/Dockerfile -t "$IMAGE" \
  --build-arg UID="$(id -u)" --build-arg GID="$(id -g)" \
  --build-arg APT_MIRROR="${APT_MIRROR:-}" \
  --build-arg VX_PROFILE="${VX_PROFILE:-a100_ocl}" \
  --build-arg VORTEX_COMMIT="$(git -C simulators/vortex rev-parse HEAD)" \
  --build-arg GPGPUSIM_COMMIT="$(git -C simulators/gpgpu-sim rev-parse HEAD)" \
  --build-arg REPO_COMMIT="$(git rev-parse --verify -q HEAD || echo uncommitted)$(git diff --quiet HEAD 2>/dev/null || echo -dirty)" \
  .
echo "built $IMAGE"
