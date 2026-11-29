#!/usr/bin/env python3
# Three-way table: Vortex with the shipped POCL library, Vortex with another library, GPGPU-Sim.
#   rodinia-compare.py <baseline results.csv> <variant results.csv> [variant name]
# Both CSVs come from rodinia-table.py. GPGPU-Sim rows are taken from the baseline CSV.
import csv, sys
base, var = sys.argv[1], sys.argv[2]; name = sys.argv[3] if len(sys.argv) > 3 else 'variant'
def load(p): return {(r['app'], r['label'], r['sim']): r for r in csv.DictReader(open(p))}
B, V = load(base), load(var)
def f(r, k):
    try: return float(r[k])
    except (KeyError, TypeError, ValueError): return None
def mem(r):
    if r['sim'] == 'vortex':
        a, b = f(r, 'thread_loads'), f(r, 'thread_stores'); return a + b if a is not None and b is not None else None
    v = [f(r, k) for k in ('load_insn', 'store_insn', 'shmem_insn', 'param_mem_insn')]
    return sum(v) if None not in v else None
order = ['bfs g4096', 'bfs g65536', 'nw n512', 'nw n1024', 'nw n2048', 'hotspot r256-i4', 'hotspot r512-i4', 'gaussian s64', 'gaussian s128']
print(f"| App, input | Vortex shipped cycles | Vortex {name} cycles | Speed-up | GPGPU-Sim cycles | VX/GS shipped | VX/GS {name} "
      f"| Warp instr. VX/GS shipped / {name} | IPC VX {name} / GS | Thread ld+st VX/GS shipped / {name} | {name} status |")
print('|' + '---|' * 11)
for pt in order:
    app, label = pt.split()
    vs, vv, gs = B.get((app, label, 'vortex')), V.get((app, label, 'vortex')), B.get((app, label, 'gpgpusim'))
    if not (vs and vv and gs): print(f'| {pt} | missing |'); continue
    cs, cv, cg = f(vs, 'cycles'), f(vv, 'cycles'), f(gs, 'cycles')
    if not (cs and cv and cg): print(f"| {pt} | {vs.get('status')} / {vv.get('status')} / {gs.get('status')} |"); continue
    ws, wv, wg = f(vs, 'warp_instrs'), f(vv, 'warp_instrs'), f(gs, 'warp_instrs')
    ms, mv, mg = mem(vs), mem(vv), mem(gs)
    mr = f'{ms / mg:.2f} / {mv / mg:.2f}' if ms and mv and mg else ''
    print(f"| {pt} | {cs:,.0f} | {cv:,.0f} | {cs / cv:.2f} | {cg:,.0f} | {cs / cg:.2f} | {cv / cg:.2f} | {ws / wg:.2f} / {wv / wg:.2f} "
          f"| {wv / cv:.2f} / {wg / cg:.2f} | {mr} | {vv['status']} |")
