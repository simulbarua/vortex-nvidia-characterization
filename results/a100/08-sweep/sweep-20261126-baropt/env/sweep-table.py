#!/usr/bin/env python3
"""Tables for the sensitivity sweep.
   sweep-table.py <results/sweep-...>   writes results.csv and tables.md there, prints tables.md
Cycles of each setting relative to the same simulator's base run (1.10 = 10% slower).
triad-1m and triadn-32m are per launch: cycles(2 launches) - cycles(1 launch)."""
import os, re, sys, csv

D = sys.argv[1]
rows = {}
for f in sorted(os.listdir(os.path.join(D, "rows"))):
    t = open(os.path.join(D, "rows", f)).read().strip()
    kv = dict(re.findall(r"(\w+)=(\S+)", t))
    rows[f[:-4]] = kv

knobs, scope = [], {}
for ln in open(os.path.join(D, "env", "sensitivity-sweep")):
    m = re.match(r"^([a-z0-9-]+)\|(both|vx|gs)\|", ln)
    if m:
        knobs.append(m.group(1)); scope[m.group(1)] = m.group(2)
POINTS = ["nw-n512", "nw-n1024", "hotspot-r256", "bfs-g65536", "gaussian-s64", "triad-1m", "triadn-32m"]

def cyc(sim, p, k):
    def one(pp):
        r = rows.get(f"{sim}-{pp}-{k}")
        if not r or r.get("status") != "PASSED" or "cycles" not in r: return None
        return int(r["cycles"])
    if p in ("triad-1m", "triadn-32m"):
        a, b = (one("triad-1m-r1"), one("triad-1m-r2")) if p == "triad-1m" else (one("triadn-32m"), one("triadn-32m-r2"))
        return None if a is None or b is None else b - a
    return one(p)

out = []
with open(os.path.join(D, "results.csv"), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["knob", "sim", "point", "cycles", "rel_to_base", "status"])
    for k in knobs:
        for sim in ("vx", "gs"):
            for p in POINTS:
                ids = {"triad-1m": [f"{sim}-triad-1m-r1-{k}", f"{sim}-triad-1m-r2-{k}"],
                       "triadn-32m": [f"{sim}-triadn-32m-{k}", f"{sim}-triadn-32m-r2-{k}"]}.get(p, [f"{sim}-{p}-{k}"])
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
