#!/usr/bin/env python3
"""Where does a load or store spend its time? From a SimX debug log (level 3; the lite log is enough).
  dbglog-mem.py <sim.log.gz> [top_n]
For each LSU instruction: issue -> first LSU request -> last LSU request -> (L1 write-through) ->
(first and last L2 request carrying the instruction's id) -> last commit. Prints means per
instruction address, split into instructions that reached the L2 and those that did not.
Columns: n, share that reached the L2, issue->LSU request, first->last LSU request, last LSU
request->commit for those that stayed in the L1, and for those that went to the L2:
LSU request->first L2 request, first->last L2 request, last L2 request->commit."""
import gzip, re, sys, collections
path = sys.argv[1]; top = int(sys.argv[2]) if len(sys.argv) > 2 else 30
pp = re.compile(r'^TRACE +(\d+): \S+?-pipeline (schedule|issue|commit): cid=(\d+), wid=(\d+), .*?PC=(0x[0-9a-f]+), .*?ex=(\w+).*\(#(\d+)\)')
pm = re.compile(r'^TRACE +(\d+): \S+-lsu mem-req: op=(\w+), .*\(#(\d+)\)')
pl = re.compile(r'^TRACE +(\d+): cluster\d+-l2cache-bank\d+ core-req: op=(\w+), .*\(#(\d+)\)')
pw = re.compile(r'^TRACE +(\d+): \S+-dcache\d+-bank\d+ writethrough: .*\(#(\d+)\)')
ins = re.compile(r'^DEBUG Instr: (.*?) \(#(\d+)\)')
cur = {}; text = {}
S = collections.defaultdict(lambda: collections.defaultdict(float))   # pc -> sums
def done(r):
    if r['ex'] != 'LSU' or r['issue'] is None or r['commit'] is None or not r['mem']: return
    s = S[r['pc']]; m0, m1 = r['mem'][0], r['mem'][-1]
    s['n'] += 1; s['i2m'] += m0 - r['issue']; s['mspan'] += m1 - m0; s['i2c'] += r['commit'] - r['issue']
    s['nreq'] += len(r['mem'])
    if r['l2']:
        s['nl2'] += 1; s['m2l'] += r['l2'][0] - m0; s['lspan'] += r['l2'][-1] - r['l2'][0]
        s['l2c'] += r['commit'] - r['l2'][-1]; s['l2reqs'] += len(r['l2'])
    else:
        s['m2c'] += r['commit'] - m1
l2ops = collections.Counter(); maxc = 0
for line in gzip.open(path, 'rt', errors='replace'):
    if line.startswith('DEBUG Instr'):
        m = ins.match(line)
        if m and m.group(2) in cur: text.setdefault(cur[m.group(2)]['pc'], m.group(1).split(' [')[0])
        continue
    if not line.startswith('TRACE'): continue
    if '-pipeline ' in line:
        m = pp.match(line)
        if not m: continue
        cyc, st, pc, ex, uid = int(m.group(1)), m.group(2), m.group(5), m.group(6), m.group(7)
        if st == 'schedule':
            if uid in cur: done(cur[uid])
            cur[uid] = {'pc': pc, 'ex': ex, 'issue': None, 'commit': None, 'mem': [], 'l2': []}
        elif uid in cur:
            cur[uid]['ex'] = ex            # the unit is known only after decode
            if st == 'issue': cur[uid]['issue'] = cyc
            else: cur[uid]['commit'] = cyc
        maxc = max(maxc, cyc)
    elif '-lsu mem-req' in line:
        m = pm.match(line)
        if m and m.group(3) in cur: cur[m.group(3)]['mem'].append(int(m.group(1)))
    elif 'l2cache-bank' in line:
        m = pl.match(line)
        if m:
            l2ops[m.group(2)] += 1
            if m.group(3) in cur: cur[m.group(3)]['l2'].append(int(m.group(1)))
for r in cur.values(): done(r)
print(f'{path}: {maxc} cycles; L2 requests ' + ', '.join(f'{k} {v} ({v / maxc:.2f}/cycle)' for k, v in l2ops.most_common()))
print('PC           n      toL2  iss>lsu  lsu-span  reqs | L1 only: lsu>commit | via L2: lsu>L2  L2-span  L2reqs  L2>commit | issue>commit  instruction')
tot = sorted(S.items(), key=lambda kv: -kv[1]['i2c'])[:top]
for pc, s in sorted(tot):
    n = s['n']; a = s['nl2']; b = n - a
    print(f"{pc} {int(n):>7} {100 * a / n:5.1f}% {s['i2m'] / n:8.1f} {s['mspan'] / n:9.1f} {s['nreq'] / n:5.1f} | "
          f"{(s['m2c'] / b if b else 0):19.1f} | {(s['m2l'] / a if a else 0):15.1f} {(s['lspan'] / a if a else 0):8.1f} {(s['l2reqs'] / a if a else 0):7.1f} {(s['l2c'] / a if a else 0):10.1f} | "
          f"{s['i2c'] / n:12.1f}  {text.get(pc, '')}")
