#!/usr/bin/env python3
"""Latency table for an experiments/01-latency run, with the GPGPU-Sim knobs that would match Vortex.
  table.py <results/<gpu>/01-latency/latency-...>
Reads raw/<sim>/summary<level>.txt (chase-latency), env/gpu.env (current knobs) and env/<profile>.json
(the Vortex profile's "reference" latencies). A latency knob moves its own level and every level
behind it by the same amount (checked in the 26 Nov 2026 sweep), so the suggested knobs are
  l1   += vx_l1 - gs_l1
  l2   += (vx_l2 - gs_l2) - (l1 change)
  dram += (vx_dram - gs_dram) - (l1 change) - (l2 change)"""
import glob, json, os, re, sys

D = sys.argv[1]
lat = {}
for sim in ("vortex", "gpgpusim"):
    for f in glob.glob(os.path.join(D, "raw", sim, "summary*.txt")):
        for ln in open(f):
            p = ln.split()
            if len(p) == 4 and p[0] in ("l1", "l2", "dram"):
                try: lat[(sim, p[0])] = float(p[3])
                except ValueError: pass
env = dict(re.findall(r"^(\w+)=(\S+)", open(os.path.join(D, "env", "gpu.env")).read(), re.M))
ref = {}
for f in glob.glob(os.path.join(D, "env", "*.json")):
    j = json.load(open(f))
    if "reference" in j and "extends" not in j: ref = j["reference"]
refk = {"l1": "l1_hit_cycles", "l2": "l2_hit_cycles", "dram": "dram_cycles"}
L = ["| Level | Reference (profile) | Vortex | GPGPU-Sim | GPGPU-Sim - Vortex |", "|---|---:|---:|---:|---:|"]
for lv in ("l1", "l2", "dram"):
    v, g = lat.get(("vortex", lv)), lat.get(("gpgpusim", lv))
    L.append(f"| {lv} | {ref.get(refk[lv], '-')} | {v if v is not None else 'NA'} | {g if g is not None else 'NA'} | "
             + (f"{g - v:+.1f}" if v is not None and g is not None else "-") + " |")
if all(k in lat for k in [(s, l) for s in ("vortex", "gpgpusim") for l in ("l1", "l2", "dram")]):
    d1 = round(lat[("vortex", "l1")] - lat[("gpgpusim", "l1")])
    d2 = round(lat[("vortex", "l2")] - lat[("gpgpusim", "l2")]) - d1
    d3 = round(lat[("vortex", "dram")] - lat[("gpgpusim", "dram")]) - d1 - d2
    cur = [int(env.get(k, 0)) for k in ("GS_L1_LATENCY", "GS_L2_ROP_LATENCY", "GS_DRAM_LATENCY")]
    new = [cur[0] + d1, cur[1] + d2, cur[2] + d3]
    L += ["", f"GPGPU-Sim knobs now: l1 {cur[0]}, l2_rop {cur[1]}, dram {cur[2]}.",
          f"To match Vortex: GS_L1_LATENCY={new[0]} GS_L2_ROP_LATENCY={new[1]} GS_DRAM_LATENCY={new[2]}"
          + ("  (already matched)" if new == cur else "")]
else:
    L += ["", "Some levels failed; no suggestion."]
print("\n".join(L))
