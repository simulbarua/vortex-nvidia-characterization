#!/usr/bin/env python3
# Per-PC time profile from a SimX DEBUG=3 trace (sim.log) and the kernel disassembly.
#   vx-trace-profile.py <sim.log> <disasm.txt> [top=40]
# For every warp, the cycles between two consecutive "pipeline issue" events are charged to the
# instruction issued second (the time that warp spent before it could issue it: waiting on operands,
# a barrier, a busy unit, or the front end). Summed over warps this is warp-cycles; divided by the
# run's cycles it is the average number of warps waiting on that instruction. Only the first
# micro-op's issue (sop=1) and the last micro-op's commit (eop=1) of an instruction count. Instruction counts come from commit events.
import re, sys, collections
log, dis = sys.argv[1], sys.argv[2]; top = int(sys.argv[3]) if len(sys.argv) > 3 else 40
# disassembly: pc -> (function, text)
fn, ins = {}, {}
cur = '?'
for line in open(dis, errors='replace'):
    m = re.match(r'^([0-9a-f]+) <(.+)>:', line)
    if m: cur = m[2]; continue
    m = re.match(r'^\s*([0-9a-f]+):\s+[0-9a-f]+\s+(.*)$', line)
    if m:
        pc = int(m[1], 16); fn[pc] = cur; ins[pc] = ' '.join(m[2].split())
rx = re.compile(r'TRACE\s+(\d+): \S+-pipeline (issue|commit): cid=\d+, wid=(\d+), cta_id=\d+, tmask=([01]+), PC=0x([0-9a-f]+).*\(#(\d+)\)')
rsop = re.compile(r'sop=(\d), eop=(\d)')
last = {}; seen = set()
wait = collections.Counter(); cnt = collections.Counter(); lanes = collections.Counter()
first = last_cyc = None
for line in open(log, errors='replace'):
    if 'pipeline ' not in line: continue
    m = rx.search(line)
    if not m: continue
    cyc, kind, wid, tmask, pc, uuid = int(m[1]), m[2], int(m[3]), m[4], int(m[5], 16), int(m[6])
    if first is None: first = cyc
    last_cyc = cyc
    so = rsop.search(line); sop, eop = (so[1] == '1', so[2] == '1') if so else (True, True)
    # An instruction split into micro-ops prints sop=1 on its first and eop=1 on its last one
    # (uuids restart with every launch, so they cannot be used to de-duplicate).
    if kind == 'issue':
        if not sop: continue
        if wid in last: wait[pc] += cyc - last[wid]
        last[wid] = cyc
    else:
        lanes[pc] += tmask.count('1')          # every micro-op's lanes
        if eop: cnt[pc] += 1
span = (last_cyc or 0) - (first or 0)
tw = sum(wait.values()); ti = sum(cnt.values())
print(f'trace span {span:,} cycles, {ti:,} warp instructions committed, {tw:,} warp-cycles charged '
      f'(= {tw / max(span, 1):.1f} warps on average)')
byfn = collections.defaultdict(lambda: [0, 0])
for pc in set(wait) | set(cnt):
    f = fn.get(pc, '?'); byfn[f][0] += wait[pc]; byfn[f][1] += cnt[pc]
PRO = {'__vx_cta_entry', '__init_tls', '__libc_init_array', 'memcpy', 'memset', '__vx_kernel_setup', 'vx_local_alloc'}
bar_pc = {pc for pc, t in ins.items() if fn.get(pc) == '_Z7barrierj' and t.startswith('.4byte')}
after_bar = {pc + 4 for pc in bar_pc}
grp = collections.defaultdict(lambda: [0, 0])
for pc in set(wait) | set(cnt):
    f = fn.get(pc, '?')
    g = ('barrier wait (instruction after the hardware barrier)' if pc in after_bar else
         'barrier() call, rest' if f == '_Z7barrierj' else
         'per-work-group runtime prologue' if f in PRO or f.startswith('__vx_kentry') else 'kernel body')
    grp[g][0] += wait[pc]; grp[g][1] += cnt[pc]
print('\n== by group: warp-cycles waiting (share), warp instructions (share)')
for g, (w, c) in sorted(grp.items(), key=lambda x: -x[1][0]):
    print(f'{g:56s} {w:12,} ({100 * w / tw:5.1f}%) {c:10,} ({100 * c / ti:5.1f}%)')
print('\n== by function: warp-cycles waiting (share), warp instructions (share), cycles per instruction')
for f, (w, c) in sorted(byfn.items(), key=lambda x: -x[1][0]):
    print(f'{f:40s} {w:12,} ({100 * w / tw:5.1f}%) {c:10,} ({100 * c / ti:5.1f}%) {w / max(c, 1):8.1f}')
def cls(t):
    op = t.split()[0] if t else '?'
    if re.match(r'(l[bhwd]u?|fl[wd])$', op): return 'load(sp)' if '(sp)' in t else 'load'
    if re.match(r'(s[bhwd]|fs[wd])$', op): return 'store(sp)' if '(sp)' in t else 'store'
    if op.startswith('.4byte'): return 'vortex-ext'
    if op.startswith('f'): return 'fp'
    if op.startswith(('b', 'j')) or op == 'ret': return 'branch/jump'
    if op.startswith('csr'): return 'csr'
    return 'alu'
bycls = collections.defaultdict(lambda: [0, 0])
for pc in set(wait) | set(cnt):
    k = cls(ins.get(pc, '')); bycls[k][0] += wait[pc]; bycls[k][1] += cnt[pc]
print('\n== by instruction class (all code)')
for k, (w, c) in sorted(bycls.items(), key=lambda x: -x[1][0]):
    print(f'{k:14s} {w:12,} ({100 * w / tw:5.1f}%) {c:10,} ({100 * c / ti:5.1f}%) {w / max(c, 1):8.1f}')
print(f'\n== top {top} PCs by warp-cycles waiting: pc, function, waiting (share), count, avg lanes, cycles/instr, instruction')
for pc, w in wait.most_common(top):
    c = cnt[pc]
    print(f'{pc:x} {fn.get(pc, "?")[:28]:28s} {w:11,} ({100 * w / tw:4.1f}%) {c:8,} {lanes[pc] / max(c, 1):5.1f} {w / max(c, 1):7.1f}  {ins.get(pc, "?")}')
