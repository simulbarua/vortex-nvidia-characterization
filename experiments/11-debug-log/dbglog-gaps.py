#!/usr/bin/env python3
"""Which instructions does a warp wait on, and where in the pipeline? From a SimX debug log (level 3).
  dbglog-gaps.py <sim.log.gz> [top_n]
For each warp, instructions are taken in schedule order. The time from the previous instruction's
schedule to this one's schedule is the warp's "fetch gap" (a warp fetches its next instruction only
when the scheduler picks it again). Prints, per instruction address: count, decoded text, mean
schedule-to-schedule gap charged to the PREVIOUS instruction (how long the warp stayed away after
fetching it), and that instruction's own schedule->issue and issue->commit times."""
import gzip, re, sys, collections
path = sys.argv[1]; top = int(sys.argv[2]) if len(sys.argv) > 2 else 25
pat = re.compile(r'^TRACE +(\d+): \S+?-pipeline (schedule|issue|commit): cid=(\d+), wid=(\d+), .*?PC=(0x[0-9a-f]+), .*?ex=(\w+).*\(#(\d+)\)')
ins = re.compile(r'^DEBUG Instr: (.*?) \(#(\d+)\)')
cur = {}; recs = collections.defaultdict(list); text = {}; uidpc = {}
for line in gzip.open(path, 'rt', errors='replace'):
    if line.startswith('DEBUG Instr'):
        m = ins.match(line)
        if m and m.group(2) in uidpc: text.setdefault(uidpc[m.group(2)], m.group(1).split(' [')[0])
        continue
    if not line.startswith('TRACE') or '-pipeline ' not in line: continue
    m = pat.match(line)
    if not m: continue
    cyc, st, cid, wid, pc, ex, uid = int(m.group(1)), m.group(2), int(m.group(3)), int(m.group(4)), m.group(5), m.group(6), m.group(7)
    if st == 'schedule':
        r = [cyc, None, None, pc, ex]; cur[uid] = r; recs[(cid, wid)].append(r); uidpc[uid] = pc
    elif uid in cur:
        if st == 'issue' and cur[uid][1] is None: cur[uid][1] = cyc
        elif st == 'commit': cur[uid][2] = cyc
        if st == 'commit' or st == 'issue': cur[uid][4] = ex
gap = collections.Counter(); n = collections.Counter(); s2i = collections.Counter(); i2c = collections.Counter(); unit = {}
total = 0; cnt = 0
for w, L in recs.items():
    for a, b in zip(L, L[1:]):
        d = b[0] - a[0]; pc = a[3]
        gap[pc] += d; n[pc] += 1; unit[pc] = a[4]; total += d; cnt += 1
        if a[1] is not None: s2i[pc] += a[1] - a[0]
        if a[1] is not None and a[2] is not None: i2c[pc] += a[2] - a[1]
byu = collections.Counter()
for pc in gap: byu[unit[pc]] += gap[pc]
print(f'{path}: {cnt} instructions, {len(recs)} warps, {total / max(cnt, 1):.1f} cycles from one fetch to the next')
print('time until the next fetch, by unit of the instruction just fetched: ' + ', '.join(f'{k} {100 * v / total:.1f}%' for k, v in byu.most_common()))
print(f'{"PC":<12} {"unit":<5} {"count":>7} {"to next fetch":>14} {"fetch to issue":>15} {"issue to commit":>16} {"share":>6}  instruction')
for pc, v in gap.most_common(top):
    print(f'{pc:<12} {unit[pc]:<5} {n[pc]:>7} {v / n[pc]:>14.1f} {s2i[pc] / n[pc]:>15.1f} {i2c[pc] / n[pc]:>16.1f} {100 * v / total:>5.1f}%  {text.get(pc, "?")}')
