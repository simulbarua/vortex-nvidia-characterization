#!/usr/bin/env python3
# Table for a GEMM or conv run (experiments/09-gemm/run, experiments/10-conv/run).
#   table.py <results/<gpu>/<experiment>/<name>>   -> writes results.csv and prints a markdown table
# results.csv has the same columns as experiments/05-rodinia/table.py (its per-run parsers are reused, so the
# two stay in step), then n, vx_gs_cycles and config. Run folders: raw/<sim>-<app>-<label>/. Vortex runs
# here use counter class 1 only (core: stalls, instruction mix, loads/stores), so the Vortex L1/L2/lmem/DRAM
# columns are empty unless a run used another VORTEX_PROFILING class.
# Ratio = Vortex cycles / GPGPU-Sim cycles of the base point (label without -inl/-alu32/... suffix).
import re, sys, os, glob, csv, types, tempfile, shutil
root = sys.argv[1]

# Load the per-run parsers (wall, vortex, gpgpusim) from the Rodinia table script, without its main part.
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../05-rodinia/table.py')).read()
ns = {'__name__': 'rodinia_table', 'root': root}
ns.update(re=re, os=os, glob=glob, csv=csv, sys=sys)
exec(src.split('# Rodinia run folders only')[0].split('root = sys.argv[1]')[1], ns)

def vortex_run(d):
    # 05's vortex() globs raw/vortex-<app>-<label>-c*/; point it at this one run folder instead. Multi-core logs
    # also print every counter per core ("PERF: coreN: ..."), so parse a copy without those lines (chip totals).
    t = open(os.path.join(d, 'sim.log'), errors='replace').read() if os.path.exists(os.path.join(d, 'sim.log')) else ''
    tmp = tempfile.mkdtemp(suffix='-c1')
    open(os.path.join(tmp, 'sim.log'), 'w').write(re.sub(r'(?m)^PERF: core\d+:.*\n', '', t))
    if os.path.exists(os.path.join(d, 'time.log')): shutil.copy(os.path.join(d, 'time.log'), tmp)
    ns['glob'] = types.SimpleNamespace(glob=lambda pat: [tmp + '/'])
    r = ns['vortex'](None, None)
    ns['glob'] = glob
    shutil.rmtree(tmp)
    cf = os.path.join(d, 'configs.txt')
    m = re.search(r'VORTEX_PROFILING=(\d+)', open(cf).read()) if os.path.exists(cf) else None
    r['classes'] = 'c' + (m[1] if m else '1')
    r['config'] = open(cf).read().strip() if os.path.exists(cf) else ''
    return r

def gpgpusim_run(d):
    ns['root'] = os.path.dirname(os.path.dirname(d.rstrip('/')))
    app_label = os.path.basename(d.rstrip('/')).split('-', 1)[1]
    app, label = app_label.split('-', 1)
    return ns['gpgpusim'](app, label)

rows = []
for d in sorted(glob.glob(f'{root}/raw/*/')):
    rid = os.path.basename(d.rstrip('/'))
    sim, app, label = rid.split('-', 2)
    r = {'app': app, 'label': label, 'sim': sim}
    r.update(vortex_run(d) if sim == 'vortex' else gpgpusim_run(d))
    r['n'] = int(re.match(r'n(\d+)', label)[1])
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
        if k not in keys and k not in ('n', 'vx_gs_cycles', 'config'): keys.append(k)
keys += ['n', 'vx_gs_cycles', 'config']
with open(f'{root}/results.csv', 'w', newline='') as fh:
    w = csv.DictWriter(fh, keys); w.writeheader(); w.writerows(rows)

def g(r, k):
    v = r.get(k); return '' if v is None else (f'{v:,}' if isinstance(v, int) else str(v))
print('| App | N | Simulator (variant) | Cycles | Warp instructions | IPC | VX/GS cycles | Wall (s) | Check |')
print('|---|---:|---|---:|---:|---:|---:|---:|---|')
for r in rows:
    var = r['label'].split('-', 1)[1] if '-' in r['label'] else ''
    sim = ('Vortex' if r['sim'] == 'vortex' else 'GPGPU-Sim') + (f' ({var})' if var else '')
    wall = r.get('wall_s_max', r.get('wall_s'))
    print(f"| {r['app']} | {r['n']} | {sim} | {g(r,'cycles')} | {g(r,'warp_instrs')} | {g(r,'ipc_warp')} | "
          f"{g(r,'vx_gs_cycles')} | {round(wall) if wall else ''} | {r['status']} |")
