#!/bin/bash
# Build a GPGPU-Sim config matched to Vortex's a100 profile (resolved at upstream
# ccf811e1 with NUM_CORES overridden), starting from GPGPU-Sim's SM80_A100.
#
#   make_a100_vx.sh <out-dir> [cores] [l1_latency] [l2_rop_latency] [dram_latency]
#
# Latency arguments are the calibration knobs (defaults: SM80_A100's own values).
set -euo pipefail
OUT=$1; CORES=${2:-1}; L1LAT=${3:-34}; L2LAT=${4:-200}; DRAMLAT=${5:-190}
SRC=${GPGPUSIM_ROOT:-/opt/gpgpu-sim}/configs/tested-cfgs/SM80_A100/gpgpusim.config
mkdir -p "$OUT"

set_opt() {   # replace "-name value" (whole line) or append it
  local name=$1 value=$2 f=$OUT/gpgpusim.config
  if grep -q -E "^-${name}( |$)" "$f"; then
    sed -i -E "s#^-${name}( .*)?\$#-${name} ${value}#" "$f"
  else
    echo "-${name} ${value}" >> "$f"
  fi
}

cp "$SRC" "$OUT/gpgpusim.config"
{ echo; echo "# ---- matched to Vortex a100 profile (vortex ccf811e1), see make_a100_vx.sh ----"; } >> "$OUT/gpgpusim.config"

# Cores: one Vortex core per SM (NUM_CORES)
set_opt gpgpu_n_clusters "$CORES"
set_opt gpgpu_n_cores_per_cluster 1
# Warps/threads/schedulers already match: 2048:32 (64 x 32), 4 schedulers, sub-core model
# Launch overhead: not modelled the same way on Vortex; remove it
set_opt gpgpu_kernel_launch_latency 0
# L1: DCACHE_SIZE 192 KB, 6 ways, FIFO, 64 MSHRs; fixed size.
#   Line size cannot match: Vortex uses 64 B unsectored lines, but GPGPU-Sim's Ampere
#   memory path asserts (gpu-cache.cc:1267, baseline_cache::fill) with any unsectored
#   L1, so it keeps 128 B lines of 32 B sectors: 256 sets x 128 B x 6 ways = 192 KB.
set_opt gpgpu_adaptive_cache_config 0
set_opt gpgpu_cache:dl1 "S:256:128:6,F:T:m:L:L,A:64:64,16:0,32"
set_opt gpgpu_l1_latency "$L1LAT"
# Shared memory: LMEM_SIZE 164 KB (already SM80_A100's value)
set_opt gpgpu_shmem_size 167936
set_opt gpgpu_shmem_sizeDefault 167936
# Resident work-groups: Vortex admits one work-group per free warp slot (64) as long as its
#   local memory fits (cta_dispatcher.cpp), with no separate work-group count limit; the A100
#   (and SM80_A100) allow 32 CTAs per SM. Matched to Vortex: 64. Needs GPGPU-Sim built with
#   MAX_CTA_PER_SHADER >= 64 (env/patches/gpgpu-sim/0002, image vnc-env:profile-test-cta64).
set_opt gpgpu_shader_cta 64
# L2: 40 MB, 20 ways, 128 B lines, FIFO, 32 MSHRs per bank, 64 banks
#   64 slices = 32 memory channels x 2 sub-partitions; 40 MB / 64 = 640 KB = 256 sets x 128 B x 20
set_opt gpgpu_n_mem 32
set_opt gpgpu_n_sub_partition_per_mchannel 2
set_opt gpgpu_cache:dl2 "S:256:128:20,F:B:m:L:X,A:32:4,32:0,32"
set_opt gpgpu_l2_rop_latency "$L2LAT"
# DRAM: PLATFORM_MEMORY_NUM_BANKS 32 channels (bandwidth not calibrated yet)
set_opt dram_latency "$DRAMLAT"
# Clock: PLATFORM_CLOCK_RATE 1410 (core/icnt/L2 already 1410)
echo "wrote $OUT/gpgpusim.config (cores=$CORES l1=$L1LAT l2_rop=$L2LAT dram=$DRAMLAT)"
