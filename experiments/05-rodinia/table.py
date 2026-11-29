#!/usr/bin/env python3
# Per-point comparison table for a Rodinia run (experiments/05-rodinia/run or 07-dram/run-rodinia).
#   table.py <results/<gpu>/05-rodinia/rodinia-...>   -> writes results.csv and prints a summary
# Vortex: one run per counter class (raw/vortex-<app>-<label>-c<class>/sim.log); cycles and
# instructions must agree across classes (checked). GPGPU-Sim: raw/gpgpusim-<app>-<label>/sim.log,
# cumulative ("tot") stats at the end of the last launch.
# Instruction counts: Vortex "instrs" are warp instructions; GPGPU-Sim gpgpu_n_tot_w_icount.
import re, sys, os, glob, csv
root = sys.argv[1]

def num(t, pat, f=int, last=True):
    m = re.findall(pat, t)
    return f(m[-1] if last else m[0]) if m else None

def wall(d):
    p = os.path.join(d, 'time.log')
    if not os.path.exists(p): return None
    m = re.search(r'Elapsed \(wall clock\).*: ([\d:.]+)', open(p).read())
    if not m: return None
    s = 0.0
    for x in m[1].split(':'): s = s * 60 + float(x)
    return s

def passed(t): return bool(re.search(r'(?im)^passed!?$|PASSED', t))

def vortex(app, label):
    d = {'status': 'MISSING'}
    runs = sorted(glob.glob(f'{root}/raw/vortex-{app}-{label}-c*/'))
    if not runs: return d
    cyc, ins, ok, walls = set(), set(), True, []
    for r in runs:
        t = open(r + 'sim.log', errors='replace').read() if os.path.exists(r + 'sim.log') else ''
        ok &= passed(t)
        w = wall(r); walls.append(w or 0)
        m = re.search(r'instrs=(\d+), cycles=(\d+)', t)
        if not m: ok = False; continue
        ins.add(int(m[1])); cyc.add(int(m[2]))
        m = re.search(r'scheduler: idle=(\d+)%, occupancy=([\d.]+)', t)
        if m: d['idle_pct'], d['avg_warps'] = int(m[1]), float(m[2])
        m = re.search(r'simt_util=([\d.]+)', t)
        if m: d['active_threads_per_warp'] = float(m[1])
        m = re.search(r'stalls: (.*)', t)
        if m:
            for k, v in re.findall(r'(\w+)=(\d+)%', m[1]): d['stall_' + k + '_pct'] = int(v)
        m = re.search(r'inst_mix: (.*)', t)
        if m:
            for k, v in re.findall(r'(\w+)=(\d+)%', m[1]): d['mix_' + k + '_pct'] = int(v)
        m = re.search(r'branches: total=(\d+), divergent=(\d+)', t)
        if m: d['branches'], d['divergent'] = int(m[1]), int(m[2])
        m = re.search(r'load_lat=([\d.]+), loads=(\d+), stores=(\d+)', t)
        if m: d['load_lat'], d['thread_loads'], d['thread_stores'] = float(m[1]), int(m[2]), int(m[3])
        m = re.search(r'dcache: reqs=(\d+), miss_r=(\d+) \(hit=(\d+)%\), miss_w=(\d+) \(hit=(\d+)%\).*bank_st=(\d+)', t)
        if m: d['l1_reqs'], d['l1_miss_r'], d['l1_hit_r_pct'], d['l1_miss_w'], d['l1_hit_w_pct'], d['l1_bank_st'] = map(int, m.groups())
        m = re.search(r'l2cache: reqs=(\d+), miss_r=(\d+) \(hit=(\d+)%\), miss_w=(\d+) \(hit=(\d+)%\)', t)
        if m: d['l2_reqs'], d['l2_miss_r'], d['l2_hit_r_pct'], d['l2_miss_w'], d['l2_hit_w_pct'] = map(int, m.groups())
        m = re.search(r'lmem: reqs=(\d+), bank_stalls=(\d+)', t)
        if m: d['lmem_reqs'], d['lmem_bank_st'] = int(m[1]), int(m[2])
        m = re.search(r'coalescer: misses=(\d+)', t)
        if m: d['coalescer_misses'] = int(m[1])
        m = re.search(r'tlb_reads=(\d+), hit=(\d+)%.*ptw_walks=(\d+)', t)
        if m: d['tlb_reads'], d['tlb_hit_pct'], d['ptw_walks'] = map(int, m.groups())
        m = re.search(r'memory: reqs=(\d+) \(r=(\d+), w=(\d+)\), lat=([\d.]+)', t)
        if m: d['dram_reqs'], d['dram_r'], d['dram_w'], d['dram_lat'] = int(m[1]), int(m[2]), int(m[3]), float(m[4])
    d['classes'] = ' '.join(os.path.basename(r.rstrip('/')).rsplit('-', 1)[1] for r in runs)
    d['status'] = 'PASSED' if ok else 'FAILED'
    if len(cyc) > 1 or len(ins) > 1: d['status'] += '(classes disagree)'
    if cyc: d['cycles'] = max(cyc); d['warp_instrs'] = max(ins)
    if cyc: d['ipc_warp'] = round(d['warp_instrs'] / d['cycles'], 3)
    d['wall_s_max'] = max(walls) if walls else None
    return d

def gpgpusim(app, label):
    p = f'{root}/raw/gpgpusim-{app}-{label}/'
    d = {'status': 'MISSING'}
    if not os.path.exists(p + 'sim.log'): return d
    t = open(p + 'sim.log', errors='replace').read()
    d['status'] = 'PASSED' if passed(t) else 'FAILED'
    d['launches'] = len(re.findall(r'(?m)^kernel_name', t))
    d['cycles'] = num(t, r'gpu_tot_sim_cycle = (\d+)')
    d['thread_instrs'] = num(t, r'gpgpu_n_tot_thrd_icount = (\d+)')
    d['warp_instrs'] = num(t, r'gpgpu_n_tot_w_icount = (\d+)')
    if d['cycles'] and d['warp_instrs']: d['ipc_warp'] = round(d['warp_instrs'] / d['cycles'], 3)
    occ = num(t, r'gpu_tot_occupancy = ([\d.]+)%', float)
    if occ is not None: d['avg_warps'] = round(occ * 64 / 100, 1)
    lim = re.findall(r'CTA/core = (\d+), limited by: ([^\n]*)', t)
    if lim: d['cta_per_core'] = ';'.join(sorted({f'{a} ({b.strip()})' for a, b in lim}))
    for k in ['accesses', 'misses', 'pending_hits', 'reservation_fails']:
        d['l1_' + k] = num(t, rf'L1D_total_cache_{k} = (\d+)')
        d['l2_' + k] = num(t, rf'L2_total_cache_{k} = (\d+)')
    for k in ['load_insn', 'store_insn', 'shmem_insn', 'shmem_bkconflict', 'param_mem_insn']:
        d[k] = num(t, rf'gpgpu_n_{k}\s*= (\d+)')
    d['stall_shd_mem'] = num(t, r'gpgpu_n_stall_shd_mem = (\d+)')
    m = re.findall(r'Stall:(\d+)\tW0_Idle:(\d+)\tW0_Scoreboard:(\d+)', t)
    if m: d['ws_stall'], d['ws_idle'], d['ws_scoreboard'] = map(int, m[-1])
    d['avg_mem_lat'] = num(t, r'averagemflatency = (\d+)')
    d['wall_s'] = wall(p)
    return d

# Rodinia run folders only (07-dram/run-rodinia also puts streaming runs, vx-*, under raw/).
# Needs the raw simulator logs, which are not in git (rows/ keeps a per-run summary only).
APPS = ('bfs', 'nw', 'hotspot', 'gaussian')
points = sorted({re.sub(r'^(vortex|gpgpusim)-', '', re.sub(r'-c\d+$', '', os.path.basename(x)))
                 for x in glob.glob(f'{root}/raw/*')
                 if re.match(r'(vortex|gpgpusim)-(' + '|'.join(APPS) + r')-', os.path.basename(x))})
if not points:
    sys.exit(f'table.py: no Rodinia runs under {root}/raw/ (raw logs are not kept in git)')
rows = []
for pt in points:
    app, label = pt.split('-', 1)
    for sim, f in (('vortex', vortex), ('gpgpusim', gpgpusim)):
        r = {'app': app, 'label': label, 'sim': sim}; r.update(f(app, label)); rows.append(r)
keys = []
for r in rows:
    for k in r:
        if k not in keys: keys.append(k)
with open(f'{root}/results.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, keys); w.writeheader(); w.writerows(rows)

def g(r, k):
    v = r.get(k); return '' if v is None else (f'{v:,}' if isinstance(v, int) else str(v))
print('app label | VX status cycles winstr IPC warps | GS status cycles winstr IPC warps launches | cyc VX/GS winstr VX/GS')
for i in range(0, len(rows), 2):
    v, s = rows[i], rows[i + 1]
    rc = f"{v['cycles'] / s['cycles']:.2f}" if v.get('cycles') and s.get('cycles') else ''
    ri = f"{v['warp_instrs'] / s['warp_instrs']:.2f}" if v.get('warp_instrs') and s.get('warp_instrs') else ''
    print(f"{v['app']} {v['label']} | {v['status']} {g(v,'cycles')} {g(v,'warp_instrs')} {g(v,'ipc_warp')} {g(v,'avg_warps')} | "
          f"{s['status']} {g(s,'cycles')} {g(s,'warp_instrs')} {g(s,'ipc_warp')} {g(s,'avg_warps')} {g(s,'launches')} | {rc} {ri}")
