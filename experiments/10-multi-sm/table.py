#!/usr/bin/env python3
"""Tables from a multi-SM run folder (rows/<id>.txt written by experiments/common/sweep-one).
  table.py <results/<gpu>/10-multi-sm/<name>>
Prints, per job id: status, cycles, warp instructions, and the speed-up over the same job on one
core (the id with its -cN part replaced by -c1), when that job is in the folder.
Then, for stream programs run with one and with two launches (ids ...-r1/-r2, or ... and ...-r2):
the warm launch = cycles(2 launches) - cycles(1 launch), and its speed-up over one core."""
import os, re, sys
d = sys.argv[1]; rows = {}
for f in sorted(os.listdir(os.path.join(d, 'rows'))):
    kv = dict(p.split('=', 1) for p in open(os.path.join(d, 'rows', f)).read().split() if '=' in p)
    rows[f[:-4]] = kv
cyc = lambda i: int(rows[i]['cycles']) if i in rows and rows[i].get('status') == 'PASSED' and rows[i].get('cycles', '').isdigit() else None
one = lambda i: re.sub(r'(?<=-)c\d+(?=-|$)', 'c1', i)
print(f'{"job":44} {"status":8} {"cycles":>13} {"warp instr":>13} {"speed-up":>9}')
for i, kv in rows.items():
    c, b = cyc(i), cyc(one(i))
    s = f'{b / c:8.2f}x' if c and b else ''
    print(f'{i:44} {kv.get("status", "?"):8} {kv.get("cycles", ""):>13} {kv.get("instrs", ""):>13} {s:>9}')
warm = {}
for i in rows:
    if '-r2' not in i: continue
    j = i.replace('-r2', '-r1') if i.replace('-r2', '-r1') in rows else i.replace('-r2', '')
    if cyc(i) and cyc(j): warm[i.replace('-r2', '')] = cyc(i) - cyc(j)
if warm:
    print(f'\n{"warm launch (2 launches - 1 launch)":44} {"cycles":>13} {"speed-up":>9}')
    for i, c in warm.items():
        b = warm.get(one(i)); s = f'{b / c:8.2f}x' if b else ''
        print(f'{i:44} {c:>13} {s:>9}')
