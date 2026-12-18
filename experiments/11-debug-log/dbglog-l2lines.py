#!/usr/bin/env python3
"""Which cache lines get the L2's requests? From a SimX debug log (level 3).
  dbglog-l2lines.py <sim.log.gz> [top_n]
Counts L2 bank requests per 128-byte line and per bank, and the busiest bank's share of cycles."""
import gzip, re, sys, collections
path = sys.argv[1]; top = int(sys.argv[2]) if len(sys.argv) > 2 else 6
pat = re.compile(r'^TRACE +(\d+): cluster0-l2cache-bank(\d+) core-req: op=(\w+), addr=0x([0-9a-f]+)')
line = collections.Counter(); bank = collections.Counter(); first = {}; last = {}; n = 0; maxc = 0
for s in gzip.open(path, 'rt', errors='replace'):
    if 'l2cache-bank' not in s: continue
    m = pat.match(s)
    if not m: continue
    c, b, op, a = int(m.group(1)), int(m.group(2)), m.group(3), int(m.group(4), 16) & ~127
    k = (op, a, b); line[k] += 1; bank[b] += 1; n += 1; maxc = max(maxc, c)
    first.setdefault(k, c); last[k] = c
print(f'{path}: {n} L2 requests over {maxc} cycles ({n / maxc:.2f} per cycle), {len(bank)} banks used')
for (op, a, b), v in line.most_common(top):
    span = last[(op, a, b)] - first[(op, a, b)] + 1
    print(f'  {op} line 0x{a:x} bank {b}: {v} requests ({100 * v / n:.1f}% of all), {v / span:.2f} per cycle while active')
b, v = bank.most_common(1)[0]
print(f'  busiest bank {b}: {v} requests ({100 * v / n:.1f}%); median bank: {sorted(bank.values())[len(bank) // 2]}')
