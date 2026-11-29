#!/bin/bash
# Full BabelStream-kernel bandwidth sweep on both simulators, run on the host (not in a
# container). Results, raw logs and an environment snapshot go to results/<name>/.
#
#   ubench/run-bandwidth-sweep.sh [name]     (default bandwidth-<UTC date>)
set -uo pipefail
cd ~/projects/vnc-profile-test
I=vnc-env:profile-test
NAME=${1:-bandwidth-$(date -u +%Y%m%d)}
OUT=results/$NAME; W=/work/$OUT
CFG=/work/configs/A100_VX1C
mkdir -p "$OUT/env" "$OUT/raw" logs
[ -f "$OUT/results.csv" ] || echo "sim,config,kernel,type,array_bytes,elements,local,bytes_per_launch,cycles_r1,cycles_r2,cycles_per_launch,bytes_per_cycle,wall_r1,wall_r2,status" > "$OUT/results.csv"

# ---- environment snapshot ----
cp ubench/stream/kernel.cl ubench/stream/main.cc ubench/stream/BABELSTREAM_LICENSE ubench/stream-bandwidth "$0" "$OUT/env/"
cp vortex/profiles/a100_ocl.json configs/A100_VX1C/gpgpusim.config configs/make_a100_vx.sh "$OUT/env/"
docker run --rm -v $PWD:/work $I bash -c "cd /opt/vortex && python3 ci/gen_config.py --config=VX_config.toml --format=cpp --resolved --xlen=64 \
  --cflags=\"\$(python3 ci/gen_config.py --config=VX_config.toml --profile=a100_ocl --xlen=64 --merge-configs --cflags=) -DVX_CFG_XLEN=64\" -o $W/env/vortex_a100_ocl_resolved.h"
{
  echo "date_utc        $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "image           $I $(docker image inspect $I --format '{{.Id}}')"
  echo "vortex          $(git -C vortex rev-parse HEAD) (upstream master) + profiles/a100_ocl.json"
  echo "gpgpu-sim       $(git -C gpgpu-sim rev-parse HEAD) + env/patches/gpgpu-sim + clCreateImage stub"
  echo "babelstream     a992a272c31505a3f5c190bc96a668afa54102b7 (kernels only; float; stream_dot left out)"
  echo "gpgpusim config $CFG (make_a100_vx.sh 1 29 166 36)"
  echo "host            $(hostname) $(nproc) vCPU"
} > "$OUT/env/VERSIONS"

# ---- runs: 4 containers on 4 vCPUs ----
run() {  # <label> <env...> -- <args...>
  local label=$1; shift
  docker run --rm --name bw-$label "$@" > logs/$NAME-$label.log 2>&1
}
SMALL="1024 32768 1048576"; BIG=33554432
( run vx-a -e SIZES="$SMALL" -v $PWD:/work $I /work/ubench/stream-bandwidth $W vortex
  run vx-a2 -e SIZES=$BIG -e KERNELS="copy mul" -v $PWD:/work $I /work/ubench/stream-bandwidth $W vortex ) &
( run vx-b -e SIZES=$BIG -e KERNELS="add triad" -v $PWD:/work $I /work/ubench/stream-bandwidth $W vortex ) &
( run gs-a -e SIZES="$SMALL" -v $PWD:/work $I /work/ubench/stream-bandwidth $W gpgpusim $CFG
  run gs-a2 -e SIZES=$BIG -e KERNELS="copy mul" -v $PWD:/work $I /work/ubench/stream-bandwidth $W gpgpusim $CFG ) &
( run gs-b -e SIZES=$BIG -e KERNELS="add triad" -v $PWD:/work $I /work/ubench/stream-bandwidth $W gpgpusim $CFG ) &
wait
echo "SWEEP-DONE $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "$OUT/env/VERSIONS"
