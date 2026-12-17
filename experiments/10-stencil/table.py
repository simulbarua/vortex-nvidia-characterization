#!/usr/bin/env python3
"""Metrics for a 10-stencil run (experiments/10-stencil/run).

    table.py <results/<gpu>/10-stencil/<name>> [--md]

Reads raw/<run>/sim.log.gz and rows/<run>.txt, and writes
  metrics/<run>.json   every counter parsed from that run's log (Vortex PERF lines, GPGPU-Sim stats),
                       so nothing the simulator printed is lost even if it is not in the table;
  results.csv          one row per point and simulator: per-launch metrics (below);
  checks.txt           consistency checks (must all say OK before the numbers are used).
and prints the comparison table (markdown with --md).

Per launch = the second kernel launch alone (points run with ITERS="1 2"):
  Vortex     run with 2 launches minus run with 1 launch (counters are cumulative over the run);
             one run per counter class (1 core, 4 L1, 5 L2, 7 DRAM), cycles must agree.
  GPGPU-Sim  in the 2-launch run, stats after launch 2 minus stats after launch 1 (cumulative counters);
             the 1-launch run must equal launch 1 of the 2-launch run (checked).
Points run with ITERS=1 only report the one launch, set-up included (column per_launch says which);
at 128x128x32 that launch was 2.6% (Vortex) and 1.9% (GPGPU-Sim) above the 2-1 difference.
Ratios that Vortex prints only as whole-run percentages (stall breakdown, occupancy, SIMT use) are taken
from the 2-launch run and marked "_run".
"""
import csv, glob, gzip, json, os, re, sys

CLOCK_MHZ = 1410            # core clock, both simulators (gpus/a100)
DRAM_PEAK_GBS = 1555.0      # Vortex profile 1,555 GB/s; GPGPU-Sim config about 1,548 GB/s
NUM_SM = 108
WARPS_PER_SM = 64
GS_DRAM_BYTES = 32          # GPGPU-Sim "total dram reads/writes" count 32 B accesses (07-dram SUMMARY)
VX_MEM_BYTES = int(os.environ.get('VX_MEM_BYTES', 64))   # Vortex memory request = 64 B line (MEM_BLOCK_SIZE)
FLOPS_PER_POINT = 8         # 6 adds + 2 multiplies (kernel.cl)

root = sys.argv[1].rstrip('/')
MD = '--md' in sys.argv
os.makedirs(f'{root}/metrics', exist_ok=True)
checks = []


def read(path):
    if os.path.exists(path + '.gz'):
        return gzip.open(path + '.gz', 'rt', errors='replace').read()
    return open(path, errors='replace').read() if os.path.exists(path) else None


def row(run):
    p = f'{root}/rows/{run}.txt'
    if not os.path.exists(p):
        return {}
    return dict(kv.split('=', 1) for kv in open(p).read().split() if '=' in kv)


NUM = r'(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)'

# ---------------------------------------------------------------- Vortex
def vortex_counters(t):
    """All PERF counters. Global lines ('PERF: x: ...') keep their names; per-core lines
    ('PERF: coreN: x: ...') are summed over cores (counts) under core_sum.*"""
    d = {}
    for line in t.splitlines():
        m = re.match(r'PERF: (?:core(\d+): )?(?:(\w+): )?(.*)$', line)
        if not m:
            continue
        core, cat, body = m.groups()
        cat = cat or 'total'
        pairs = re.findall(r'(\w+)=' + NUM + r'(%?)', body)
        for k, v, pct in pairs:
            key = f'{cat}.{k}' + ('_pct' if pct else '')
            v = float(v)
            if core is None:
                d[key] = v
            elif not pct:
                d['core_sum.' + key] = d.get('core_sum.' + key, 0.0) + v
            if core is not None:
                d['core_max.' + key] = max(d.get('core_max.' + key, v), v)
        m2 = re.search(r'\(r=(\d+), w=(\d+)\), lat=' + NUM, body)       # memory: reqs=N (r=, w=), lat=X cyc
        if m2 and core is None:
            d['memory.r'], d['memory.w'], d['memory.lat'] = float(m2[1]), float(m2[2]), float(m2[3])
    return d


def vortex_point(label):
    """Per-launch metrics for one point from runs vortex-<label>-i{1,2}-c<class>."""
    out, runs = {}, {}
    for it in (1, 2):
        for p in sorted(glob.glob(f'{root}/raw/vortex-{label}-i{it}-c*')):
            run = os.path.basename(p)
            c = int(run.rsplit('-c', 1)[1])
            t = read(p + '/sim.log') or ''
            d = vortex_counters(t)
            json.dump({'run': run, 'row': row(run), 'counters': d}, open(f'{root}/metrics/{run}.json', 'w'), indent=1, sort_keys=True)
            runs[(it, c)] = (d, row(run))
    if not runs:
        return None
    st = [r.get('status', 'MISSING') for _, r in runs.values()]
    two = any(i == 2 for i, _ in runs)
    out['per_launch'] = '2-1 launches' if two else '1 launch (includes set-up)'
    out['status'] = 'PASSED' if all(s == 'PASSED' for s in st) and (len(runs) % 2 == 0 or not two) else 'INCOMPLETE/FAILED'
    out['runs'] = len(runs)
    out['wall_s_max'] = max(int(r.get('wall_s', 0)) for _, r in runs.values())
    for it in ((1, 2) if any(i == 2 for i, _ in runs) else (1,)):
        cyc = {c: d.get('total.cycles') for (i, c), (d, _) in runs.items() if i == it}
        vals = set(v for v in cyc.values() if v is not None)
        checks.append((f'vortex {label} i{it}: cycles equal across classes {sorted(cyc)}',
                       len(vals) == 1, ', '.join(f'c{c}={v:.0f}' for c, v in sorted(cyc.items()) if v is not None)))

    def get(it, c, k):
        if it == 2 and not two:
            it = 1                      # whole-run values: the only run there is
        r = runs.get((it, c))
        return r[0].get(k) if r else None

    def delta(c, k):
        if not two:
            return get(1, c, k)
        a, b = get(1, c, k), get(2, c, k)
        return None if a is None or b is None else b - a

    out['cycles'] = delta(1, 'total.cycles')
    out['warp_instrs'] = delta(1, 'total.instrs')
    # L1 (class 4, per core, summed); reqs = reads + writes
    l1r, l1mr, l1mw = delta(4, 'core_sum.dcache.reqs'), delta(4, 'core_sum.dcache.miss_r'), delta(4, 'core_sum.dcache.miss_w')
    out['l1_accesses'] = l1r
    out['l1_misses'] = None if None in (l1mr, l1mw) else l1mr + l1mw
    # bank_st is not monotonic in SimX (the 2-launch run can report fewer than the 1-launch run), so it is
    # reported for the 2-launch run only, not as a per-launch difference
    out['l1_bank_stalls_run'] = get(2, 4, 'core_sum.dcache.bank_st')
    # L2 (class 5, one line per cluster)
    out['l2_accesses'] = delta(5, 'core_sum.l2cache.reqs')
    m_r, m_w = delta(5, 'core_sum.l2cache.miss_r'), delta(5, 'core_sum.l2cache.miss_w')
    out['l2_misses'] = None if None in (m_r, m_w) else m_r + m_w
    # DRAM (class 7, global)
    r, w = delta(7, 'memory.r'), delta(7, 'memory.w')
    out['dram_rd_bytes'] = None if r is None else r * VX_MEM_BYTES
    out['dram_wr_bytes'] = None if w is None else w * VX_MEM_BYTES
    out['dram_lat_run'] = get(2, 7, 'memory.lat')
    out['dram_bank_stalls'] = delta(7, 'memory.bank_st')
    out['coalescer_misses'] = delta(7, 'core_sum.coalescer.misses')
    # Core (class 1): thread loads/stores are counts; the rest are whole-run averages of the 2-launch run
    out['thread_loads'] = delta(1, 'memory.loads')
    out['thread_stores'] = delta(1, 'memory.stores')
    out['branches'] = delta(1, 'branches.total')
    out['divergent'] = delta(1, 'branches.divergent')
    out['load_lat_run'] = get(2, 1, 'memory.load_lat')
    out['occupancy_warps_run'] = get(2, 1, 'scheduler.occupancy')
    out['simt_threads_per_warp_run'] = get(2, 1, 'scheduler.simt_util')
    out['sched_idle_pct_run'] = get(2, 1, 'scheduler.idle_pct')
    for k in ('fetch', 'ibuf', 'scrb', 'opds', 'alu', 'lsu', 'sfu', 'fpu'):
        out[f'stall_{k}_pct_run'] = get(2, 1, f'stalls.{k}_pct')
    for k in ('alu', 'lsu', 'sfu', 'fpu'):
        out[f'mix_{k}_pct_run'] = get(2, 1, f'inst_mix.{k}_pct')
    return out


# ---------------------------------------------------------------- GPGPU-Sim
def gs_blocks(t):
    """Stats block printed after each kernel launch: split on 'kernel_name = '."""
    parts = re.split(r'(?m)^kernel_name\s*=', t)
    return parts[1:]


def gs_counters(b):
    d = {}
    for k, v in re.findall(r'(?m)^\s*([A-Za-z_][\w\[\]]*)\s*=\s*' + NUM + r'\s*(?:%|GB/Sec|\(inst/sec\)|$)', b):
        d[k] = float(v)
    for k, v in re.findall(r'(?m)^\s*([A-Za-z_]\w*)\s*:\s*' + NUM + r'\s*$', b):
        d.setdefault(k, float(v))
    m = re.findall(r'Stall:(\d+)\s+W0_Idle:(\d+)\s+W0_Scoreboard:(\d+)', b)
    if m:
        d['ws_stall'], d['ws_idle'], d['ws_scoreboard'] = map(float, m[-1])
    bw = [float(x) for x in re.findall(r'bwutil=' + NUM, b)]
    if bw:
        d['dram_bwutil_mean'] = sum(bw) / len(bw)
        d['dram_channels_reported'] = len(bw)
    for k in ('total dram reads', 'total dram writes'):
        m = re.findall(k + r'\s*=\s*(\d+)', b)
        if m:
            d[k.replace(' ', '_')] = float(m[-1])
    lim = re.findall(r'CTA/core = (\d+), limited by: ([^\n]*)', b)
    if lim:
        d['cta_per_core'] = float(lim[-1][0])
    return d


PER_KERNEL = re.compile(r'^(gpu_sim_|gpu_ipc|gpu_occupancy|L2_BW$|gpu_total_sim_rate|cta_per_core|dram_bwutil_mean|dram_channels)')


def gpgpusim_point(label):
    out = {}
    blocks = {}
    for it in (1, 2):
        run = f'gpgpusim-{label}-i{it}'
        t = read(f'{root}/raw/{run}/sim.log')
        if t is None:
            continue
        bl = [gs_counters(b) for b in gs_blocks(t)]
        json.dump({'run': run, 'row': row(run), 'per_launch_block': bl}, open(f'{root}/metrics/{run}.json', 'w'), indent=1, sort_keys=True)
        blocks[it] = (bl, row(run))
    if not blocks:
        return None
    two = 2 in blocks
    b2, r2 = blocks[2 if two else 1]
    st = [r.get('status', 'MISSING') for _, r in blocks.values()]
    out['per_launch'] = '2-1 launches' if two else '1 launch (includes set-up)'
    out['status'] = 'PASSED' if all(s == 'PASSED' for s in st) and len(b2) == (2 if two else 1) else 'INCOMPLETE/FAILED'
    out['runs'] = len(blocks)
    out['wall_s_max'] = max(int(r.get('wall_s', 0)) for _, r in blocks.values())
    if len(b2) < (2 if two else 1):
        return out
    k1, k2 = (b2[0], b2[1]) if two else ({}, b2[0])
    if two and 1 in blocks and blocks[1][0]:
        a = blocks[1][0][-1].get('gpu_tot_sim_cycle')
        checks.append((f'gpgpusim {label}: 1-launch run equals launch 1 of the 2-launch run (cycles)',
                       a == k1.get('gpu_tot_sim_cycle'), f'{a} vs {k1.get("gpu_tot_sim_cycle")}'))
    used = ('gpu_tot_sim_cycle', 'gpgpu_n_tot_w_icount', 'gpu_tot_sim_insn', 'L1D_total_cache_accesses',
            'L1D_total_cache_misses', 'L2_total_cache_accesses', 'L2_total_cache_misses', 'total_dram_reads',
            'total_dram_writes', 'gpgpu_n_load_insn', 'gpgpu_n_store_insn', 'gpgpu_n_stall_shd_mem',
            'gpu_stall_dramfull', 'gpu_stall_icnt2sh', 'ws_stall', 'ws_idle', 'ws_scoreboard')
    neg = [k for k in used if k in k1 and k in k2 and k2[k] < k1[k]]
    checks.append((f'gpgpusim {label}: counters used per launch do not decrease', not neg, ', '.join(neg[:8])))

    def delta(k):
        if PER_KERNEL.match(k):
            return k2.get(k)
        if not two:
            return k2.get(k)
        return None if k not in k1 or k not in k2 else k2[k] - k1[k]

    out['cycles'] = delta('gpu_tot_sim_cycle')
    checks.append((f'gpgpusim {label}: per-launch cycles = gpu_sim_cycle of the last launch',
                   out['cycles'] == k2.get('gpu_sim_cycle'), f'{out["cycles"]} vs {k2.get("gpu_sim_cycle")}'))
    out['warp_instrs'] = delta('gpgpu_n_tot_w_icount')
    out['thread_instrs'] = delta('gpu_tot_sim_insn')
    out['l1_accesses'] = delta('L1D_total_cache_accesses')
    out['l1_misses'] = delta('L1D_total_cache_misses')
    out['l1_pending_hits'] = delta('L1D_total_cache_pending_hits')
    out['l1_reservation_fails'] = delta('L1D_total_cache_reservation_fails')
    out['l2_accesses'] = delta('L2_total_cache_accesses')
    out['l2_misses'] = delta('L2_total_cache_misses')
    out['l2_pending_hits'] = delta('L2_total_cache_pending_hits')
    r, w = delta('total_dram_reads'), delta('total_dram_writes')
    out['dram_rd_bytes'] = None if r is None else r * GS_DRAM_BYTES
    out['dram_wr_bytes'] = None if w is None else w * GS_DRAM_BYTES
    out['dram_bwutil_gs'] = k2.get('dram_bwutil_mean')
    out['dram_lat_run'] = k2.get('averagemflatency')
    out['thread_loads'] = delta('gpgpu_n_load_insn')
    out['thread_stores'] = delta('gpgpu_n_store_insn')
    occ = k2.get('gpu_occupancy')
    out['occupancy_warps'] = None if occ is None else occ * WARPS_PER_SM / 100
    out['cta_per_core'] = k2.get('cta_per_core')
    out['stall_shd_mem'] = delta('gpgpu_n_stall_shd_mem')
    out['stall_dramfull'] = delta('gpu_stall_dramfull')
    out['stall_icnt2sh'] = delta('gpu_stall_icnt2sh')
    for k in ('ws_stall', 'ws_idle', 'ws_scoreboard'):
        out[k] = delta(k)
    return out


# ---------------------------------------------------------------- derived
def derive(d, pt):
    nx, ny, nz = pt['nx'], pt['ny'], pt['nz']
    interior = (nx - 2) * (ny - 2) * (nz - 2)
    cyc = d.get('cycles')
    if not cyc:
        return d
    sec = cyc / (CLOCK_MHZ * 1e6)
    wi = d.get('warp_instrs')
    d['ipc_chip'] = wi / cyc if wi else None                     # warp instructions per cycle, whole chip
    d['ipc_per_sm'] = d['ipc_chip'] / NUM_SM if wi else None
    if d.get('thread_instrs') and wi:
        d['simt_threads_per_warp'] = d['thread_instrs'] / wi
    d['points_per_cycle'] = interior / cyc
    d['gflops'] = FLOPS_PER_POINT * interior / sec / 1e9
    alg = 4 * (nx * ny * nz + interior)                           # read the grid once, write the interior
    d['alg_bytes'] = alg
    d['eff_bw_gbs'] = alg / sec / 1e9
    d['eff_bw_pct_peak'] = 100 * d['eff_bw_gbs'] / DRAM_PEAK_GBS
    for lvl in ('l1', 'l2'):
        a, m = d.get(f'{lvl}_accesses'), d.get(f'{lvl}_misses')
        d[f'{lvl}_hit_rate'] = None if not a or m is None else 1 - m / a
    rd, wr = d.get('dram_rd_bytes'), d.get('dram_wr_bytes')
    if rd is not None and wr is not None:
        d['dram_bytes'] = rd + wr
        d['dram_bytes_per_cycle'] = (rd + wr) / cyc
        d['dram_bw_gbs'] = (rd + wr) / sec / 1e9
        d['dram_bw_util_pct'] = 100 * d['dram_bw_gbs'] / DRAM_PEAK_GBS
        d['dram_bytes_over_alg'] = (rd + wr) / alg
    return d


points = []
pf = f'{root}/env/points.txt'
if not os.path.exists(pf):
    sys.exit(f'no {pf}')
for line in open(pf):
    f = line.split()
    if len(f) >= 5:
        points.append({'label': f'{f[0]}-t{f[4]}', 'nx': int(f[1]), 'ny': int(f[2]), 'nz': int(f[3]), 'tx': int(f[4])})

rows = []
for pt in points:
    for sim, fn in (('vortex', vortex_point), ('gpgpusim', gpgpusim_point)):
        d = fn(pt['label'])
        if d is None:
            continue
        r = {'point': pt['label'], 'sim': sim, 'nx': pt['nx'], 'ny': pt['ny'], 'nz': pt['nz'], 'tx': pt['tx']}
        r.update(derive(d, pt))
        if sim == 'vortex' and r.get('dram_bytes_over_alg') is not None and pt['nx'] * pt['ny'] * pt['nz'] * 8 > 40 << 20:
            ok = 0.6 < r['dram_bytes_over_alg'] < 2.5
            checks.append((f'vortex {pt["label"]}: DRAM bytes / algorithm bytes plausible (VX_MEM_BYTES={VX_MEM_BYTES})', ok,
                           f'{r["dram_bytes_over_alg"]:.2f}'))
        rows.append(r)

keys = []
for r in rows:
    for k in r:
        if k not in keys:
            keys.append(k)
with open(f'{root}/results.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, keys)
    w.writeheader()
    w.writerows({k: (f'{v:.6g}' if isinstance(v, float) else v) for k, v in r.items()} for r in rows)
with open(f'{root}/checks.txt', 'w') as fh:
    for name, ok, info in checks:
        fh.write(f'{"OK  " if ok else "FAIL"} {name}  [{info}]\n')
bad = sum(1 for _, ok, _ in checks if not ok)


def fmt(v, p=2):
    if v is None:
        return ''
    if isinstance(v, (int,)) or (isinstance(v, float) and v.is_integer() and abs(v) >= 1000):
        return f'{v:,.0f}'
    return f'{v:.{p}f}' if isinstance(v, float) else str(v)


cols = [('cycles', 'Cycles/launch', 0), ('warp_instrs', 'Warp instr.', 0), ('ipc_chip', 'IPC (chip)', 1),
        ('ipc_per_sm', 'IPC/SM', 3), ('l1_hit_rate', 'L1 hit', 3), ('l2_hit_rate', 'L2 hit', 3),
        ('dram_bw_gbs', 'DRAM GB/s', 0), ('dram_bw_util_pct', 'DRAM util %', 1), ('eff_bw_gbs', 'Effective GB/s', 0),
        ('gflops', 'GFLOP/s', 0), ('status', 'Status', 0)]
sep = ' | ' if MD else '  '
print(('| ' if MD else '') + sep.join(['Point', 'Sim'] + [c[1] for c in cols]) + (' |' if MD else ''))
if MD:
    print('|' + '---|' * (len(cols) + 2))
for r in rows:
    print(('| ' if MD else '') + sep.join([r['point'], r['sim']] + [fmt(r.get(k), p) for k, _, p in cols]) + (' |' if MD else ''))
by = {(r['point'], r['sim']): r for r in rows}
for pt in points:
    v, g = by.get((pt['label'], 'vortex')), by.get((pt['label'], 'gpgpusim'))
    if v and g and v.get('cycles') and g.get('cycles'):
        print(f"{pt['label']}: Vortex / GPGPU-Sim cycles = {v['cycles'] / g['cycles']:.2f}")
print(f'{len(rows)} rows -> {root}/results.csv; {len(checks)} checks, {bad} failed -> {root}/checks.txt')
sys.exit(1 if bad else 0)
