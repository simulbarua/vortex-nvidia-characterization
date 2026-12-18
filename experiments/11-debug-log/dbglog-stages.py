#!/usr/bin/env python3
"""Break each instruction's time into pipeline stages from a SimX debug log (level 3).
  dbglog-stages.py <sim.log.gz> [first_cycle last_cycle]
Stages per instruction (uuid): schedule -> icache-rsp (fetch) -> decode -> issue -> first dispatch
-> last commit, and the gap until the same warp is scheduled again. Prints mean cycles per stage
by unit (ALU, LSU load, LSU store, SFU, FPU) and the share of all warp time each stage takes."""
import gzip, re, sys, collections
path = sys.argv[1]
lo = int(sys.argv[2]) if len(sys.argv) > 2 else 0
hi = int(sys.argv[3]) if len(sys.argv) > 3 else 1 << 62
pat = re.compile(r'^TRACE +(\d+): (\S+?)(?:-pipeline)? (schedule|icache-req|icache-rsp|decode|operands|issue|dispatch|commit|mem-req|mem-rsp): (.*)\(#(\d+)\)\s*$')
kv = re.compile(r'(cid|wid|PC|ex|wb|rd)=([^, ]+)')
cur = {}        # uuid -> record of the instruction now in flight (uuids are reused, so a
done = []       # 'schedule' line starts a new record)
for line in gzip.open(path, 'rt', errors='replace'):
    if not line.startswith('TRACE'): continue
    m = pat.match(line)
    if not m: continue
    cyc = int(m.group(1))
    if cyc < lo or cyc > hi: continue
    comp, st, rest, uid = m.group(2), m.group(3), m.group(4), int(m.group(5))
    if 'cache' in comp and st in ('mem-req', 'mem-rsp'): continue
    if st == 'schedule':
        if uid in cur: done.append(cur[uid])
        cur[uid] = {'schedule': cyc}
        continue
    d = cur.get(uid)
    if d is None: continue
    if st == 'commit' or st == 'mem-rsp':
        d[st] = cyc                      # last
    else:
        d.setdefault(st, cyc)            # first
    if st == 'mem-req':
        d['op'] = 'ST' if 'op=ST' in rest else 'LD'
    if st in ('issue', 'dispatch', 'commit') and 'info' not in d:
        f = dict(kv.findall(rest))
        if 'cid' in f: d['info'] = (int(f['cid']), int(f['wid']), f.get('ex', '?'), f.get('PC', '?'))
done.extend(cur.values())
order = ['schedule', 'icache-rsp', 'decode', 'issue', 'dispatch', 'commit']
names = ['fetch', 'decode', 'wait to issue', 'issue to dispatch', 'dispatch to commit']
agg = collections.defaultdict(lambda: [0, [0] * 6])     # kind -> [count, sums]
bywarp = collections.defaultdict(list)
for d in done:
    if 'info' not in d or any(k not in d for k in order): continue
    cid, wid, ex, pc = d['info']
    kind = ex if ex != 'LSU' else 'LSU ' + ('store' if d.get('op') == 'ST' else 'load')
    a = agg[kind]; a[0] += 1
    for i in range(5): a[1][i] += d[order[i + 1]] - d[order[i]]
    bywarp[(cid, wid)].append((d['schedule'], d['commit'], kind))
gapsum = collections.Counter(); gapn = collections.Counter()
for w, L in bywarp.items():
    L.sort()
    for (s0, c0, k0), (s1, c1, k1) in zip(L, L[1:]):
        gapsum[k0] += s1 - c0; gapn[k0] += 1
tot = sum(sum(a[1]) for a in agg.values()) + sum(gapsum.values())
print(f'{path}: {sum(a[0] for a in agg.values())} instructions, {len(bywarp)} warps, cycles {lo}..{hi if hi < 1 << 61 else "end"}')
print(f'{"unit":<10} {"count":>8} ' + ' '.join(f'{n:>18}' for n in names) + f' {"commit to next":>15} {"total":>8} {"share":>6}')
for kind in sorted(agg, key=lambda k: -sum(agg[k][1]) - gapsum[k]):
    n, s = agg[kind]
    g = gapsum[kind] / max(gapn[kind], 1)
    t = sum(s) / n + g
    print(f'{kind:<10} {n:>8} ' + ' '.join(f'{x / n:>18.1f}' for x in s[:5]) + f' {g:>15.1f} {t:>8.1f} {100 * (sum(s) + gapsum[kind]) / tot:>5.1f}%')
allsum = [sum(agg[k][1][i] for k in agg) for i in range(5)]
print('share of all warp time: ' + ', '.join(f'{names[i]} {100 * allsum[i] / tot:.1f}%' for i in range(5)) + f', commit to next {100 * sum(gapsum.values()) / tot:.1f}%')
