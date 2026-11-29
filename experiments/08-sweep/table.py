#!/usr/bin/env python3
"""Tables for the sensitivity sweep.
   table.py <results/<gpu>/08-sweep/sweep-...>   writes results.csv and tables.md there, prints tables.md
Cycles of each setting relative to the same simulator's base run (1.10 = 10% slower).
The streaming points are per launch: cycles(2 launches) - cycles(1 launch). Point names: triad-l2 and
triadn-dram (experiments/08-sweep/run); the 26 Nov 2026 A100 sweeps called them triad-1m and triadn-32m."""
import os, re, sys, csv

D = sys.argv[1]
rows = {}
for f in sorted(os.listdir(os.path.join(D, "rows"))):
    t = open(os.path.join(D, "rows", f)).read().strip()
    kv = dict(re.findall(r"(\w+)=(\S+)", t))
    rows[f[:-4]] = kv

knobs, scope = [], {}
kf = os.path.join(D, "env", "sweep-knobs.txt")
if not os.path.exists(kf): kf = os.path.join(D, "env", "sensitivity-sweep")   # 26 Nov 2026 runs
for ln in open(kf):
    m = re.match(r"^([a-z0-9-]+)\|(both|vx|gs)\|", ln)
    if m:
        knobs.append(m.group(1)); scope[m.group(1)] = m.group(2)
PAIRS = {"triad-1m": ("triad-1m-r1", "triad-1m-r2"), "triadn-32m": ("triadn-32m", "triadn-32m-r2"),
         "triad-l2": ("triad-l2-r1", "triad-l2-r2"), "triadn-dram": ("triadn-dram", "triadn-dram-r2")}
POINTS = ["nw-n512", "nw-n1024", "hotspot-r256", "bfs-g65536", "gaussian-s64"]
POINTS += [p for p in PAIRS if any(i.split("-", 1)[1].startswith(PAIRS[p][0] + "-") for i in rows)]

def cyc(sim, p, k):
    def one(pp):
        r = rows.get(f"{sim}-{pp}-{k}")
        if not r or r.get("status") != "PASSED" or "cycles" not in r: return None
        return int(r["cycles"])
    if p in PAIRS:
        a, b = one(PAIRS[p][0]), one(PAIRS[p][1])
        return None if a is None or b is None else b - a
    return one(p)

out = []
with open(os.path.join(D, "results.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["knob", "sim", "point", "cycles", "rel_to_base", "status"])
    for k in knobs:
        for sim in ("vx", "gs"):
            for p in POINTS:
                ids = [f"{sim}-{x}-{k}" for x in PAIRS[p]] if p in PAIRS else [f"{sim}-{p}-{k}"]
                if not any(i in rows for i in ids): continue
                st = ",".join(rows[i].get("status", "?") for i in ids if i in rows)
                c, b = cyc(sim, p, k), cyc(sim, p, "base")
                w.writerow([k, sim, p, c if c is not None else "", f"{c/b:.4f}" if c and b else "", st])

def cell(k, p):
    s = []
    for sim in ("vx", "gs"):
        c, b = cyc(sim, p, k), cyc(sim, p, "base")
        if c and b: s.append(f"{c/b:.2f}")
        elif any(x.startswith(f"{sim}-{p}") and x.endswith(f"-{k}") for x in rows): s.append("fail")
        else: s.append("-")
    return " / ".join(s)

L = ["| Setting | " + " | ".join(POINTS) + " |", "|---|" + "---|" * len(POINTS)]
for k in knobs:
    L.append(f"| {k} ({scope[k]}) | " + " | ".join(cell(k, p) for p in POINTS) + " |")
L += ["", "Cells: Vortex / GPGPU-Sim cycles relative to that simulator's base run.", "",
      "Base cycles and VX/GS ratio:", "", "| Point | Vortex | GPGPU-Sim | VX/GS |", "|---|---:|---:|---:|"]
for p in POINTS:
    v, g = cyc("vx", p, "base"), cyc("gs", p, "base")
    L.append(f"| {p} | {v or '-'} | {g or '-'} | {v/g:.2f} |" if v and g else f"| {p} | {v or '-'} | {g or '-'} | - |")
ch = sorted(i for i in rows if "-chase-" in i)
if ch:
    L += ["", "Pointer-chase latency (cycles):", "", "| Run | L1 | L2 | DRAM |", "|---|---:|---:|---:|"]
    for i in ch:
        r = rows[i]; L.append(f"| {i} | {r.get('l1','-')} | {r.get('l2','-')} | {r.get('dram','-')} |")
bad = sorted(i for i, r in rows.items() if r.get("status") != "PASSED")
L += ["", f"Rows: {len(rows)}, not passed: {len(bad)}" + (" (" + ", ".join(bad) + ")" if bad else "")]
open(os.path.join(D, "tables.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
