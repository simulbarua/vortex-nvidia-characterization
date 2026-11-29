#!/usr/bin/env python3
# Per-launch Vortex counters from a run-perf run: (value at R=hi - value at R=1) / (hi-1).
# Percent figures are turned back into counts with the run's cycles (rounding: +-0.5% of cycles).
#   perf-table.py <results/<gpu>/03-vortex-limits/vxperf-...> [hi=4]
import re, sys, os, glob
root = sys.argv[1]; hi = int(sys.argv[2]) if len(sys.argv) > 2 else 4
def parse(path):
    d = {}
    if not os.path.exists(path): return None
    t = open(path).read()
    if 'PASSED' not in t: return None
    m = re.search(r'instrs=(\d+), cycles=(\d+)', t); d['instrs'], d['cycles'] = int(m[1]), int(m[2])
    cyc = d['cycles']
    m = re.search(r'scheduler: idle=(\d+)%, occupancy=([\d.]+)', t)
    if m: d['sched_idle'] = int(m[1]) * cyc / 100
    m = re.search(r'stalls: (.*)', t)
    if m:
        for k, v in re.findall(r'(\w+)=(\d+)%', m[1]): d['stall_' + k] = int(v) * cyc / 100
    m = re.search(r'inst_mix: (.*)', t)
    if m:
        for k, v in re.findall(r'(\w+)=(\d+)%', m[1]): d['instr_' + k] = int(v) * d['instrs'] / 100
    m = re.search(r'loads=(\d+), stores=(\d+)', t)
    if m: d['thread_loads'], d['thread_stores'] = int(m[1]), int(m[2])
    m = re.search(r'load_lat=([\d.]+)', t)
    if m: d['load_lat'] = float(m[1])
    m = re.search(r'dcache: reqs=(\d+), miss_r=(\d+).*miss_w=(\d+).*bank_st=(\d+)', t)
    if m: d['l1_reqs'], d['l1_miss_r'], d['l1_miss_w'], d['l1_bank_st'] = map(int, m.groups())
    m = re.search(r'l2cache: reqs=(\d+), miss_r=(\d+).*miss_w=(\d+)', t)
    if m: d['l2_reqs'], d['l2_miss_r'], d['l2_miss_w'] = map(int, m.groups())
    m = re.search(r'tlb_reads=(\d+).*ptw_walks=(\d+)', t)
    if m: d['tlb_reads'], d['ptw_walks'] = map(int, m.groups())
    m = re.search(r'memory: reqs=(\d+) \(r=(\d+), w=(\d+)\), lat=([\d.]+)', t)
    if m: d['dram_reqs'], d['dram_lat'] = int(m[1]), float(m[4])
    return d
runs = {}
for p in glob.glob(f'{root}/raw/*/sim.log'):
    n = os.path.basename(os.path.dirname(p)); k, s, r, c = n.split('-')
    runs[(k, s, int(r[1:]), c)] = parse(p)
keys = ['cycles','instrs','instr_alu','instr_lsu','instr_sfu','instr_fpu','thread_loads','thread_stores',
        'sched_idle','stall_scrb','stall_fetch','stall_lsu','load_lat','l1_reqs','l1_miss_r','l1_miss_w','l1_bank_st',
        'l2_reqs','l2_miss_r','l2_miss_w','tlb_reads','ptw_walks','dram_reqs','dram_lat']
for (k, s) in sorted({(a, b) for a, b, _, _ in runs}):
    print(f'== {k} {s} B/array: per launch (R={hi} minus R=1)/{hi-1}; "R1" = whole R=1 process')
    for key in keys:
        vals = []
        for c in ['c1','c4','c5','c7']:
            a, b = runs.get((k, s, 1, c)), runs.get((k, s, hi, c))
            if a and b and key in a and key in b:
                if key.endswith('_lat'): vals.append(f'{a[key]:.1f}->{b[key]:.1f}')
                else: vals.append(f'{(b[key]-a[key])/(hi-1):,.0f} (R1 {a[key]:,.0f})')
                break
        if vals: print(f'  {key:14s} {vals[0]}')
