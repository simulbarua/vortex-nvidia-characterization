#!/usr/bin/env python3
"""Where does a warp's time go? From a SimX debug log (level 3).
  dbglog-commits.py <sim.log.gz> [top_n]
For each warp, the time between one instruction's last commit and the next one's is charged to
the later instruction. Prints the total by unit and the instructions (PC) with the most time."""
import gzip, re, sys, collections
path = sys.argv[1]; top = int(sys.argv[2]) if len(sys.argv) > 2 else 25
pat = re.compile(r'^TRACE +(\d+): \S+?-pipeline (schedule|issue|commit): cid=(\d+), wid=(\d+), .*?PC=(0x[0-9a-f]+), .*?ex=(\w+).*?(?:eop=(\d))? \(#(\d+)\)')
cur = {}; recs = collections.defaultdict(list)   # (cid,wid) -> [(commit, issue, schedule, pc, ex)]
for line in gzip.open(path, 'rt', errors='replace'):
    if not line.startswith('TRACE') or '-pipeline ' not in line: continue
    m = pat.match(line)
    if not m: continue
    cyc, st, cid, wid, pc, ex, eop, uid = int(m.group(1)), m.group(2), int(m.group(3)), int(m.group(4)), m.group(5), m.group(6), m.group(7), m.group(8)
    if st == 'schedule': cur[uid] = [cyc, None]
    elif st == 'issue' and uid in cur: cur[uid][1] = cyc
    elif st == 'commit' and eop == '1' and uid in cur:
        s, i = cur.pop(uid); recs[(cid, wid)].append((cyc, i, s, pc, ex))
byex = collections.Counter(); bypc = collections.Counter(); npc = collections.Counter(); expc = {}
waitpc = collections.Counter(); total = 0; n = 0
for w, L in recs.items():
    L.sort()
    for a, b in zip(L, L[1:]):
        d = b[0] - a[0]; total += d; n += 1
        byex[b[4]] += d; bypc[b[3]] += d; npc[b[3]] += 1; expc[b[3]] = b[4]
        if b[1] is not None: waitpc[b[3]] += b[0] - max(b[1], a[0])   # issue (or previous commit) to commit
print(f'{path}: {n} instructions in {len(recs)} warps, {total} warp-cycles, {total / max(n, 1):.1f} cycles per instruction')
print('by unit: ' + ', '.join(f'{k} {100 * v / total:.1f}%' for k, v in byex.most_common()))
print(f'{"PC":<12} {"unit":<5} {"count":>7} {"cycles each":>12} {"after issue":>12} {"share":>6}')
for pc, v in bypc.most_common(top):
    print(f'{pc:<12} {expc[pc]:<5} {npc[pc]:>7} {v / npc[pc]:>12.1f} {waitpc[pc] / npc[pc]:>12.1f} {100 * v / total:>5.1f}%')
