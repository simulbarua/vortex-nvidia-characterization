#!/usr/bin/env python3
"""Summarise a SimX commit trace (simx-commit-trace.patch): where one core's warps spend time.
   analyse.py <label.trace.gz> [core]   (default core 0)
Line: commit_cycle core warp PC fu ibuf_cycle issue_cycle disasm"""
import gzip, sys, collections
path = sys.argv[1]; core = int(sys.argv[2]) if len(sys.argv) > 2 else 0
FU = {0: 'ALU', 1: 'LSU', 2: 'FPU', 3: 'SFU', 4: 'TCU'}
rows = []
first = {}; last = {}
with gzip.open(path, 'rt') as f:
    for ln in f:
        p = ln.split(None, 7)
        c = int(p[1])
        cyc = int(p[0])
        first.setdefault(c, cyc); last[c] = cyc
        if c == core:
            rows.append((cyc, int(p[2]), int(p[3], 16), int(p[4]), int(p[5]), int(p[6]), p[7].strip()))
t0 = min(first.values()); t1 = max(last.values())
starts = sorted(first.values()); ends = sorted(last.values())
print(f'chip: first commit {t0}, last {t1}; core start {starts[0]}-{starts[-1]}, core end {ends[0]}-{ends[-1]}')
s, e = rows[0][0], rows[-1][0]
print(f'core {core}: {len(rows)} instrs, first commit {s}, last {e}, span {e - s}')
# warps: spans
wspan = collections.defaultdict(lambda: [None, None, 0])
for r in rows:
    w = wspan[r[1]]; w[0] = r[0] if w[0] is None else w[0]; w[1] = r[0]; w[2] += 1
print(f'warps used: {len(wspan)}; instrs/warp min {min(v[2] for v in wspan.values())} max {max(v[2] for v in wspan.values())}')
# timeline: commits per 10 buckets
nb = 20; bw = max(1, (e - s + 1) // nb); hist = [0] * (nb + 1); act = [set() for _ in range(nb + 1)]
for r in rows:
    b = min(nb, (r[0] - s) // bw); hist[b] += 1; act[b].add(r[1])
print('timeline (bucket start: commits, warps committing):')
for i in range(nb + 1):
    if hist[i]: print(f'  {s + i * bw:>8}: {hist[i]:>6} {len(act[i]):>3}')
# per-PC: issue wait (issue - ibuf) and execution (commit - issue); warp-time attribution:
# each warp's time between consecutive commits is charged to the instruction that ended the gap.
pc = collections.defaultdict(lambda: [0, 0, 0, 0, ''])
prev = {}
for r in rows:
    cyc, w, a, fu, ib, iss, dis = r
    q = pc[a]; q[0] += 1; q[1] += iss - ib; q[2] += cyc - iss
    q[3] += cyc - prev.get(w, cyc); prev[w] = cyc; q[4] = f'{FU.get(fu, fu)} {dis}'
tot = sum(q[3] for q in pc.values())
print(f'warp-cycles between commits on core {core}: {tot}')
print(' share  count  avg_wait  avg_exec  PC        instr')
for a, q in sorted(pc.items(), key=lambda kv: -kv[1][3])[:25]:
    print(f'{100 * q[3] / tot:5.1f}% {q[0]:6d} {q[1] / q[0]:9.1f} {q[2] / q[0]:9.1f}  {a:x}  {q[4][:70]}')
# by unit
fu = collections.defaultdict(lambda: [0, 0, 0])
for a, q in pc.items():
    k = q[4].split()[0]; fu[k][0] += q[0]; fu[k][1] += q[2]; fu[k][2] += q[3]
print('by unit: count, avg exec, share of warp time')
for k, v in fu.items(): print(f'  {k}: {v[0]} {v[1] / v[0]:.1f} {100 * v[2] / tot:.1f}%')

# Chip-wide: the runtime's per-warp copy of the launch arguments into a global (4 stores to one address).
if len(sys.argv) > 3:
    pcs = {int(x, 16) for x in sys.argv[3].split(',')}
    n = 0; ts = []; ex = []
    with gzip.open(path, 'rt') as f:
        for ln in f:
            p = ln.split(None, 7)
            if int(p[3], 16) in pcs:
                n += 1; ts.append(int(p[0])); ex.append(int(p[0]) - int(p[6]))
    ts.sort(); ex.sort()
    print(f'chip-wide commits of {sys.argv[3]}: {n}, from {ts[0]} to {ts[-1]} '
          f'({(ts[-1] - ts[0]) / n:.1f} cycles apart on average); exec median {ex[len(ex) // 2]}, p90 {ex[len(ex) * 9 // 10]}, max {ex[-1]}')
