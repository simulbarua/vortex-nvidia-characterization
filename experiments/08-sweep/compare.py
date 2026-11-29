#!/usr/bin/env python3
"""Compare two sweeps' Vortex results (e.g. shipped vs inlined barrier library).
   compare.py <results/<gpu>/08-sweep/sweep-A> <results/<gpu>/08-sweep/sweep-B> [out.md]
Cells: A / B, each Vortex cycles relative to that sweep's own Vortex base run. Only points run in B."""
import os, re, sys

def load(d):
    r = {}
    for f in os.listdir(os.path.join(d, "rows")):
        kv = dict(re.findall(r"(\w+)=(\S+)", open(os.path.join(d, "rows", f)).read()))
        if kv.get("status") == "PASSED" and "cycles" in kv: r[f[:-4]] = int(kv["cycles"])
    return r

A, B = sys.argv[1], sys.argv[2]
ra, rb = load(A), load(B)
kf = os.path.join(B, "env", "sweep-knobs.txt")
if not os.path.exists(kf): kf = os.path.join(B, "env", "sensitivity-sweep")   # 26 Nov 2026 runs
knobs = [m.group(1) for ln in open(kf)
         if (m := re.match(r"^([a-z0-9-]+)\|(both|vx)\|", ln))]
pts = []
for i in rb:
    m = re.match(r"vx-(.+)-base$", i)
    if m: pts.append(m.group(1))
pts.sort()
L = [f"A = `{A}`, B = `{B}`. Cells: A / B, Vortex cycles relative to that sweep's base.", "",
     "| Setting | " + " | ".join(pts) + " |", "|---|" + "---|" * len(pts)]
for k in knobs:
    cs = []
    for p in pts:
        s = []
        for r in (ra, rb):
            c, b = r.get(f"vx-{p}-{k}"), r.get(f"vx-{p}-base")
            s.append(f"{c/b:.2f}" if c and b else "-")
        cs.append(" / ".join(s))
    L.append(f"| {k} | " + " | ".join(cs) + " |")
L += ["", "Base cycles:", "", "| Point | A | B | A / B |", "|---|---:|---:|---:|"]
for p in pts:
    a, b = ra.get(f"vx-{p}-base"), rb.get(f"vx-{p}-base")
    L.append(f"| {p} | {a} | {b} | {a/b:.2f} |" if a and b else f"| {p} | {a} | {b} | - |")
txt = "\n".join(L) + "\n"
if len(sys.argv) > 3: open(sys.argv[3], "w").write(txt)
print(txt)
