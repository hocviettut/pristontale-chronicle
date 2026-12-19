"""Roll up diff-<ref>-vs-client-normalized.tsv per folder (depth configurable) and status.

Statuses: identical, same-after-descramble (BMP/TGA header scrambling only), pixels-differ (BMP/TGA),
different (other types), moved-identical, missing. Prints a markdown table and writes
build/survey/assets/rollup-<ref>-d<depth>.tsv.

Usage: python -I tools/asset-survey/rollup.py <project_root> <ref> [depth=2] [folder-prefix]
"""
import collections
import os
import sys

ROOT = os.path.abspath(sys.argv[1])
REF = sys.argv[2]
DEPTH = int(sys.argv[3]) if len(sys.argv) > 3 else 2
PREFIX = sys.argv[4].lower() if len(sys.argv) > 4 else ''
DIR = os.path.join(ROOT, 'build', 'survey', 'assets')
COLS = ['identical', 'same-after-descramble', 'pixels-differ', 'different', 'moved-identical', 'missing']

cnt = collections.defaultdict(collections.Counter)
size = collections.defaultdict(collections.Counter)
with open(os.path.join(DIR, f'diff-{REF}-vs-client-normalized.tsv'), encoding='utf-8') as fh:
    next(fh)
    for line in fh:
        c = line.rstrip('\n').split('\t')
        key = c[0].lower()
        if PREFIX and not key.startswith(PREFIX):
            continue
        parts = c[0].split('/')
        folder = '/'.join(parts[:DEPTH]) if len(parts) > DEPTH else ('/'.join(parts[:-1]) or '(root)')
        st = c[1]
        if st == 'different' and c[9] != 'n/a':
            st = c[9]
        cnt[folder][st] += 1
        size[folder][st] += int(c[2])
out = os.path.join(DIR, f'rollup-{REF}-d{DEPTH}{"-" + PREFIX.replace("/", "_") if PREFIX else ""}.tsv')
with open(out, 'w', encoding='utf-8', newline='\n') as fh:
    fh.write('folder\t' + '\t'.join(COLS) + '\tmissing_mb\n')
    print('| Folder | ' + ' | '.join(COLS) + ' | missing MB |')
    print('|---|' + '---|' * (len(COLS) + 1))
    for f in sorted(cnt):
        vals = [str(cnt[f][k]) for k in COLS]
        mb = f'{size[f]["missing"] / 1e6:.1f}'
        fh.write(f + '\t' + '\t'.join(vals) + f'\t{mb}\n')
        print(f'| `{f}` | ' + ' | '.join(vals) + f' | {mb} |')
    tot = collections.Counter()
    for f in cnt:
        tot.update(cnt[f])
    print('| **total** | ' + ' | '.join(str(tot[k]) for k in COLS) + f' | {sum(size[f]["missing"] for f in size) / 1e6:.1f} |')
print(f'-> {out}', file=sys.stderr)
