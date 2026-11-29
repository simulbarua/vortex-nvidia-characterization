# Sourced by every experiment driver and tool (host side, bash).
#   GPU=<name> <driver> ...   or   <driver> --gpu <name> ...      (default a100; gpus/<name>/gpu.env)
#   IMAGE=<image>             (default vnc-env:latest, built by env/build.sh)
# Sets: REPO (cwd), GPU, GDIR, the gpu.env values, IMAGE, GS_CFG (matched GPGPU-Sim config, container
# path), RES (results/<gpu>/<experiment folder>), BARRIER_LIB/LIBMOUNT (inlined-barrier POCL library), and the function
#   drun <docker run args...>   = docker run --rm with the repo at /work, the GPU's Vortex profile
#                                 overlays mounted, and GS_CFG / PROFILE set for the container helpers.
# SELF / HERE: the calling driver and its folder (absolute). Source this file without arguments, so that
# "--gpu <name>" is taken off the driver's own arguments. The repo path must not contain spaces.
set -uo pipefail
SELF=$(cd "$(dirname "$0")" && pwd)/$(basename "$0"); HERE=$(dirname "$SELF")
REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd); cd "$REPO"
if [ "${1:-}" = --gpu ]; then GPU=$2; shift 2; fi
GPU=${GPU:-a100}; GDIR=gpus/$GPU
[ -f "$GDIR/gpu.env" ] || { echo "no $GDIR/gpu.env (tools/new-gpu creates one)" >&2; exit 2; }
# shellcheck source=/dev/null
source "$GDIR/gpu.env"
[ -f "$GDIR/gpgpusim/gpgpusim.config" ] || { echo "no $GDIR/gpgpusim/gpgpusim.config (tools/make-matched-config $GPU)" >&2; exit 2; }
IMAGE=${IMAGE:-vnc-env:latest}
GS_CFG=/work/$GDIR/gpgpusim
RES=results/$GPU/$(basename "$HERE")   # e.g. results/a100/05-rodinia
BARRIER_LIB=bench/libs/kernel-riscv64-barrier-opt2.bc
POCL_LIB=/opt/vortex-tools/pocl/share/pocl/kernel-riscv64.bc
LIBMOUNT="-v $REPO/$BARRIER_LIB:$POCL_LIB:ro"
VXMOUNTS=""; for p in "$GDIR"/vortex/*.json; do VXMOUNTS+=" -v $REPO/$p:/opt/vortex/profiles/$(basename "$p"):ro"; done
drun() {
  # shellcheck disable=SC2086
  docker run --rm --platform linux/amd64 -v "$REPO:/work" $VXMOUNTS \
    -e GPU="$GPU" -e GS_CFG="$GS_CFG" -e PROFILE="$VX_PROFILE" "$@"
}
# versions <outdir>: write <outdir>/env/VERSIONS and copy the GPU definition used
versions() {
  local o=$1; mkdir -p "$o/env"
  cp "$GDIR/gpu.env" "$GDIR"/vortex/*.json "$GDIR/gpgpusim/gpgpusim.config" "$o/env/"
  {
    echo "date_utc        $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "gpu             $GPU (vortex $VX_PROFILE, gpgpu-sim $GDIR/gpgpusim from $GS_BASE)"
    echo "image           $IMAGE $(docker image inspect "$IMAGE" --format '{{.Id}}' 2>/dev/null)"
    echo "repo            $(git rev-parse --short HEAD 2>/dev/null)$(git diff --quiet HEAD 2>/dev/null || echo -dirty)"
    echo "vortex          $(git ls-files -s simulators/vortex | awk '{print $2}')"
    echo "gpgpu-sim       $(git ls-files -s simulators/gpgpu-sim | awk '{print $2}') + env/patches/gpgpu-sim"
    echo "host            $(uname -sm), $(docker info --format '{{.NCPU}}' 2>/dev/null) CPUs for docker"
  } >> "$o/env/VERSIONS"
}
# libnote <library> <outdir>: record the POCL library a run used as a sha256 note, not a 3 MB copy
libnote() { echo "$(shasum -a 256 "$1" | cut -d' ' -f1)  $(basename "$1") (same file as $1; not stored twice)" > "$2/env/$(basename "$1").sha256"; }
# tar without the host user's name or id in the archive (GNU tar on Linux, bsdtar on macOS)
srctar() { if tar --version 2>/dev/null | grep -q GNU; then tar --owner=0 --group=0 --numeric-owner "$@"
           else tar --uid 0 --gid 0 --uname '' --gname '' "$@"; fi; }
export REPO GPU GDIR IMAGE GS_CFG RES VXMOUNTS VX_PROFILE VX_PROFILE_NOVM LIBMOUNT BARRIER_LIB POCL_LIB
export -f drun libnote srctar
