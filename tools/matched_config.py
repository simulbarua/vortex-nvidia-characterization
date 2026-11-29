#!/usr/bin/env python3
"""Edit a GPGPU-Sim config so it matches a resolved Vortex profile.
  matched_config.py <resolved.h> <base gpgpusim.config> <out gpgpusim.config> <l1_lat> <l2_rop_lat> <dram_lat> [label]
  matched_config.py --compare <a gpgpusim.config> <b gpgpusim.config>     (same options? exit 0/1)

<resolved.h> is Vortex's resolved config header (ci/gen_config.py --resolved; tools/make-matched-config
makes it). Generalises configs/make_a100_vx.sh (21-23 Nov 2026): for the a100 profile it gives the same
options as the A100_VX1C config every A100 result used (tools/make-matched-config checks this).

What is matched (Vortex value -> GPGPU-Sim option):
  cores                        NUM_CLUSTERS x NUM_CORES -> n_clusters (1 core per cluster)
  warps x threads, schedulers  NUM_WARPS*NUM_THREADS:32 -> shader_core_pipeline; ISSUE_WIDTH -> num_sched_per_core
  resident work-groups         NUM_WARPS -> shader_cta (Vortex admits one work-group per free warp slot;
                               needs GPGPU-Sim built with MAX_CTA_PER_SHADER >= it, env/patches/gpgpu-sim/0002)
  L1                           DCACHE_SIZE, DCACHE_NUM_WAYS, DCACHE_REPL_POLICY, DCACHE_MSHR_SIZE -> dl1 sets/ways/
                               policy/MSHRs (lines stay the base config's 128 B sectored lines: GPGPU-Sim's
                               Ampere path asserts with unsectored L1s); unified_l1d_size if the L1 size changes
  shared memory                LMEM_SIZE -> shmem_size, shmem_sizeDefault
  L2                           PLATFORM_MEMORY_NUM_BANKS -> n_mem; L2_NUM_BANKS / n_mem -> sub-partitions;
                               L2_SIZE, L2_NUM_WAYS, L2_REPL_POLICY, L2_MSHR_SIZE -> dl2
  clock                        PLATFORM_CLOCK_RATE -> core, interconnect and L2 clock domains
  launch latency               0 (Vortex models none)
  latencies                    the calibrated l1 / l2_rop / dram knobs passed in (tools/calibrate)
Not matched (known): L1 line size (Vortex 64 B), DCACHE_MSHR_SIZE is per L1 bank on Vortex (here used as
the total, as for A100_VX1C), DRAM model, register-file limit, ISA."""
import re, sys

REPL = {1: "F", 2: "L"}   # Vortex *_REPL_POLICY -> GPGPU-Sim replacement letter (1 = FIFO, 2 = LRU)

def options(path):
    d = {}
    for ln in open(path):
        m = re.match(r"^-(\S+)\s*(.*?)\s*$", ln)
        if m: d[m.group(1)] = m.group(2)
    return d

if sys.argv[1] == "--compare":
    a, b = options(sys.argv[2]), options(sys.argv[3])
    diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    for k in diff: print(f"-{k}: {a.get(k)!r} vs {b.get(k)!r}")
    print("same options" if not diff else f"{len(diff)} options differ")
    sys.exit(1 if diff else 0)

hdr, base, out, l1lat, l2lat, dramlat = sys.argv[1:7]
label = sys.argv[7] if len(sys.argv) > 7 else "vortex profile"
v = {m.group(1): m.group(2) for m in re.finditer(r"#define VX_CFG_(\w+) (\S+)", open(hdr).read())}
vi = lambda k: int(v[k])
lines = open(base).read().splitlines()
bopt = options(base)

def set_opt(name, value):
    value = str(value)
    for i, ln in enumerate(lines):
        if re.match(rf"^-{re.escape(name)}(\s|$)", ln):
            lines[i] = f"-{name} {value}"; return
    lines.append(f"-{name} {value}")

def cache(name, size, banks, ways, policy, mshr):
    """Edit -gpgpu_cache:<name> 'S:sets:line:ways,R:...,A:mshr:merge,...' keeping the other fields."""
    f = bopt[f"gpgpu_cache:{name}"].split(",")
    kind, _, line, _ = f[0].split(":")
    sets = size // (banks * int(line) * ways)
    if sets * banks * int(line) * ways != size: sys.exit(f"{name}: {size} B is not banks x sets x {line} B x {ways} ways")
    f[0] = f"{kind}:{sets}:{line}:{ways}"
    if policy in REPL: f[1] = REPL[policy] + f[1][1:]
    else: print(f"warning: {name} replacement policy {policy} has no GPGPU-Sim letter; kept {f[1][0]}", file=sys.stderr)
    a = f[2].split(":"); a[1] = str(mshr); f[2] = ":".join(a)
    set_opt(f"gpgpu_cache:{name}", ",".join(f))

lines += ["", f"# ---- matched to Vortex {label} by tools/make-matched-config ----"]
cores = vi("NUM_CLUSTERS") * vi("NUM_CORES")
set_opt("gpgpu_n_clusters", cores)
set_opt("gpgpu_n_cores_per_cluster", 1)
pipe = f"{vi('NUM_WARPS') * vi('NUM_THREADS')}:32"
if bopt.get("gpgpu_shader_core_pipeline") != pipe: set_opt("gpgpu_shader_core_pipeline", pipe)
if bopt.get("gpgpu_num_sched_per_core") != v["ISSUE_WIDTH"]: set_opt("gpgpu_num_sched_per_core", v["ISSUE_WIDTH"])
set_opt("gpgpu_kernel_launch_latency", 0)
# L1
set_opt("gpgpu_adaptive_cache_config", 0)
cache("dl1", vi("DCACHE_SIZE"), 1, vi("DCACHE_NUM_WAYS"), vi("DCACHE_REPL_POLICY"), vi("DCACHE_MSHR_SIZE"))
l1kb = vi("DCACHE_SIZE") // 1024
if "gpgpu_unified_l1d_size" in bopt and bopt["gpgpu_unified_l1d_size"] != str(l1kb): set_opt("gpgpu_unified_l1d_size", l1kb)
set_opt("gpgpu_l1_latency", l1lat)
# shared memory and resident work-groups
set_opt("gpgpu_shmem_size", vi("LMEM_SIZE"))
set_opt("gpgpu_shmem_sizeDefault", vi("LMEM_SIZE"))
if vi("NUM_WARPS") > 64: sys.exit("NUM_WARPS > 64: GPGPU-Sim needs MAX_CTA_PER_SHADER raised further (patch 0002)")
set_opt("gpgpu_shader_cta", vi("NUM_WARPS"))
# L2 and memory channels
nmem = vi("PLATFORM_MEMORY_NUM_BANKS")
if vi("L2_NUM_BANKS") % nmem: sys.exit("L2_NUM_BANKS is not a multiple of PLATFORM_MEMORY_NUM_BANKS")
set_opt("gpgpu_n_mem", nmem)
set_opt("gpgpu_n_sub_partition_per_mchannel", vi("L2_NUM_BANKS") // nmem)
cache("dl2", vi("L2_SIZE"), vi("L2_NUM_BANKS"), vi("L2_NUM_WAYS"), vi("L2_REPL_POLICY"), vi("L2_MSHR_SIZE"))
set_opt("gpgpu_l2_rop_latency", l2lat)
set_opt("dram_latency", dramlat)
# clock: core, interconnect and L2 domains at the Vortex clock (DRAM domain kept)
clk = bopt["gpgpu_clock_domains"].split(":")
if any(float(c) != float(v["PLATFORM_CLOCK_RATE"]) for c in clk[:3]):
    set_opt("gpgpu_clock_domains", ":".join([v["PLATFORM_CLOCK_RATE"]] * 3 + clk[3:]))
open(out, "w").write("\n".join(lines) + "\n")
print(f"wrote {out} (cores={cores} l1={l1lat} l2_rop={l2lat} dram={dramlat})")
