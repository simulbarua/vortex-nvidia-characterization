#!/usr/bin/env python3
"""How busy is the shared second-level TLB? From a SimX debug log at level 4 that kept the
'tlb-miss:' and 'walk-req:' lines (vx-debuglog-lite with DEBUG_LEVEL=4 KEEP_EXTRA='tlb-miss:|walk-req:').
  dbglog-tlb.py <sim.log.gz> [bin_cycles] [windows.txt]
Every 'tlb-miss' line is one first-level TLB miss sent by a core to the cluster's shared TLB, which
accepts one lookup and returns one answer per cycle (sim/simx/mem/tlb_l2.cpp). Prints the number
of misses by sender, the rate per cycle, and how much of the run the shared TLB is near its limit. With a third argument it also writes one line per
window (window start in cycles from the first commit, misses per cycle) in time order."""
import gzip, re, sys, collections
path = sys.argv[1]; B = int(sys.argv[2]) if len(sys.argv) > 2 else 1000
pm = re.compile(r'^TRACE +(\d+): (\S+) tlb-miss: vpn=0x([0-9a-f]+)')
pw = re.compile(r'^TRACE +(\d+): \S+ walk-req:')
pc = re.compile(r'^TRACE +(\d+): \S+?-pipeline commit:')
kind = collections.Counter(); core = collections.Counter(); miss_cycles = []
vpns = collections.defaultdict(set); walks = 0; first = None; last = 0; n = 0
for line in gzip.open(path, 'rt', errors='replace'):
    if 'tlb-miss:' in line:
        m = pm.match(line)
        if not m: continue
        c = int(m.group(1)); name = m.group(2); n += 1
        k = 'data' if 'dcache_mmu' in name else 'instruction' if 'icache_mmu' in name else 'other'
        kind[k] += 1; miss_cycles.append(c); vpns[k].add(m.group(3))
        s = re.search(r'socket(\d+)', name); core[int(s.group(1)) if s else -1] += 1
    elif 'walk-req:' in line:
        if pw.match(line): walks += 1
    elif '-pipeline commit:' in line:
        m = pc.match(line)
        if m:
            c = int(m.group(1)); last = max(last, c)
            if first is None: first = c
span = last - first + 1
# Windows are counted from the first event, and the last partial window is kept, so every miss is in one.
t0 = min([first] + miss_cycles[:1]); bins = collections.Counter((c - t0) // B for c in miss_cycles)
print(f'{path}: {n} first-level TLB misses in {span} cycles of kernel execution ({n / span:.3f} per cycle; the shared TLB can take 1.0)')
print('  by sender: ' + ', '.join(f'{k} {v} ({len(vpns[k])} pages)' for k, v in kind.most_common()))
print('  by core: ' + ', '.join(f'{c}: {v}' for c, v in sorted(core.items())))
print(f'  page walks (misses of the shared TLB too): {walks}')
nb = max(span // B + 1, max(bins) + 1 if bins else 1)
assert sum(bins.values()) == n
if len(sys.argv) > 3:
    with open(sys.argv[3], 'w') as f:
        for i in range(nb): f.write(f'{i * B} {bins.get(i, 0) / B:.4f}\n')
rates = sorted((bins.get(i, 0) / B for i in range(nb)), reverse=True)
hot = sum(v for v in bins.values() if v / B >= 0.95)
print(f'  misses that fall in windows with at least 0.95 per cycle: {hot} of {n} ({100 * hot / n:.1f}%)')
for lim in (0.95, 0.9, 0.75, 0.5):
    k = sum(1 for r in rates if r >= lim)
    print(f'  {B}-cycle windows with at least {lim:.2f} misses per cycle: {k} of {nb} ({100 * k / nb:.1f}%)')
print(f'  busiest window: {rates[0]:.3f} per cycle; median window: {rates[len(rates) // 2]:.3f}')
