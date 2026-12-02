#!/usr/bin/env python3
# Table for an SGEMM run (experiments/09-gemm/run).
#   table.py <results/<gpu>/09-gemm/<name>>   -> writes results.csv and prints a markdown table
# Run folders: raw/<sim>-<app>-<label>/ (sim.log, time.log). Vortex "instrs" are warp instructions
# (RISC-V); GPGPU-Sim gpgpu_n_tot_w_icount (PTX). Ratio = Vortex cycles / GPGPU-Sim cycles of the base point
# (label without -inl/-alu32/... suffix).
import re, sys, os, glob, csv
root = sys.argv[1]

def wall(d):
    p = os.path.join(d, 'time.log')
    m = re.search(r'Elapsed \(wall clock\).*: ([\d:.]+)', open(p).read()) if os.path.exists(p) else None
    if not m: return None
    s = 0.0
    for x in m[1].split(':'): s = s * 60 + float(x)
    return round(s)

rows = []
for d in sorted(glob.glob(f'{root}/raw/*/')):
    rid = os.path.basename(d.rstrip('/'))
    sim, app, label = rid.split('-', 2)
    t = open(d + 'sim.log', errors='replace').read() if os.path.exists(d + 'sim.log') else ''
    r = {'app': app, 'label': label, 'sim': sim, 'n': int(re.match(r'n(\d+)', label)[1]),
         'status': 'PASSED' if re.search(r'(?im)^passed!?$|PASSED', t) else 'FAILED', 'wall_s': wall(d)}
    if sim == 'vortex':
        m = re.findall(r'instrs=(\d+), cycles=(\d+)', t)
        if m: r['warp_instrs'], r['cycles'] = int(m[-1][0]), int(m[-1][1])
        cf = d + 'configs.txt'
        r['config'] = open(cf).read().strip() if os.path.exists(cf) else ''
    else:
        c = re.findall(r'gpu_tot_sim_cycle = (\d+)', t); w = re.findall(r'gpgpu_n_tot_w_icount = (\d+)', t)
        if c: r['cycles'] = int(c[-1])
        if w: r['warp_instrs'] = int(w[-1])
        occ = re.findall(r'gpu_tot_occupancy = ([\d.]+)%', t)
        if occ: r['avg_warps'] = round(float(occ[-1]) * 64 / 100, 1)
    if r.get('cycles') and r.get('warp_instrs'): r['ipc_warp'] = round(r['warp_instrs'] / r['cycles'], 3)
    rows.append(r)
if not rows: sys.exit(f'table.py: no runs under {root}/raw/ (raw logs are not kept in git)')
gs = {(r['app'], r['label']): r.get('cycles') for r in rows if r['sim'] == 'gpgpusim'}
for r in rows:
    base = gs.get((r['app'], r['label'].split('-')[0]))
    if r['sim'] == 'vortex' and base and r.get('cycles'): r['vx_gs_cycles'] = round(r['cycles'] / base, 2)
rows.sort(key=lambda r: (r['app'], r['n'], r['sim'] != 'vortex', r['label']))
keys = []
for r in rows:
    for k in r:
        if k not in keys: keys.append(k)
with open(f'{root}/results.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, keys); w.writeheader(); w.writerows(rows)

def g(r, k, f='{:,}'):
    v = r.get(k); return '' if v is None else (f.format(v) if isinstance(v, int) else str(v))
print('| App | N | Simulator (variant) | Cycles | Warp instructions | IPC | VX/GS cycles | Wall (s) | Check |')
print('|---|---:|---|---:|---:|---:|---:|---:|---|')
for r in rows:
    var = r['label'].split('-', 1)[1] if '-' in r['label'] else ''
    sim = ('Vortex' if r['sim'] == 'vortex' else 'GPGPU-Sim') + (f' ({var})' if var else '')
    print(f"| {r['app']} | {r['n']} | {sim} | {g(r,'cycles')} | {g(r,'warp_instrs')} | {g(r,'ipc_warp')} | "
          f"{g(r,'vx_gs_cycles')} | {g(r,'wall_s')} | {r['status']} |")
