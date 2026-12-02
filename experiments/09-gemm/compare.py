#!/usr/bin/env python3
# Side-by-side table of the counters that measure the same thing on both simulators (the pairs used in
# results/a100/05-rodinia/rodinia-baseline-20261123/SUMMARY.md). One row per app and size, base points only.
#   compare.py <run dir> [<run dir> ...]     (each holds results.csv from table.py, and raw/ for GPGPU-Sim)
# Pairs (Vortex / GPGPU-Sim):
#   cycles; warp instructions (RISC-V instrs / PTX gpgpu_n_tot_w_icount); IPC = warp instructions per cycle;
#   resident warps (scheduler occupancy / gpu_tot_occupancy x 64); active threads per warp (simt_util /
#   gpu_tot_sim_insn per warp instruction); per-thread loads+stores (core loads+stores / global + shared +
#   kernel-argument instructions).
# Not paired: L1/L2 hit rates (64 B lines per-bank vs 128 B lines of 32 B sectors) and Vortex cache counters,
# which these class-1 Vortex runs do not have.
import csv, sys, re, os

def f(r, k):
    try: return float(r[k])
    except (KeyError, TypeError, ValueError): return None

def active_gs(root, r):
    p = f"{root}/raw/gpgpusim-{r['app']}-{r['label']}/sim.log"
    if not os.path.exists(p): return None
    m = re.findall(r'gpu_tot_sim_insn = (\d+)', open(p, errors='replace').read())
    w = f(r, 'warp_instrs')
    return int(m[-1]) / w if m and w else None

def mem(r):
    if r['sim'] == 'vortex':
        a, b = f(r, 'thread_loads'), f(r, 'thread_stores'); return a + b if a is not None and b is not None else None
    v = [f(r, k) for k in ('load_insn', 'store_insn', 'shmem_insn', 'param_mem_insn')]
    return sum(v) if None not in v else None

def pair(a, b, fmt, ratio=True):
    if a is None or b is None: return '|'.join([''] * (3 if ratio else 2))
    s = f'{fmt(a)} | {fmt(b)}'
    return s + (f' | {a / b:.2f}' if ratio and b else '')

M = lambda x: f'{x / 1e6:,.2f}M'
print('| Run | App | N | Cycles VX | Cycles GS | VX/GS | Warp instr. VX | Warp instr. GS | VX/GS | IPC VX | IPC GS '
      '| Resident warps VX | GS | Active threads/warp VX | GS | Thread ld+st VX | GS | VX/GS |')
print('|' + '---|' * 19)
for root in sys.argv[1:]:
    rows = list(csv.DictReader(open(f'{root}/results.csv')))
    gs = {(r['app'], r['label']): r for r in rows if r['sim'] == 'gpgpusim'}
    for v in rows:
        if v['sim'] != 'vortex' or (v['app'], v['label']) not in gs: continue
        g = gs[(v['app'], v['label'])]
        print(f"| {os.path.basename(root.rstrip('/'))} | {v['app']} | {v['n']} | "
              f"{pair(f(v,'cycles'), f(g,'cycles'), M)} | {pair(f(v,'warp_instrs'), f(g,'warp_instrs'), M)} | "
              f"{pair(f(v,'ipc_warp'), f(g,'ipc_warp'), lambda x: f'{x:.2f}', False)} | "
              f"{pair(f(v,'avg_warps'), f(g,'avg_warps'), lambda x: f'{x:.1f}', False)} | "
              f"{pair(f(v,'active_threads_per_warp'), active_gs(root, g), lambda x: f'{x:.1f}', False)} | "
              f"{pair(mem(v), mem(g), M)} |")
