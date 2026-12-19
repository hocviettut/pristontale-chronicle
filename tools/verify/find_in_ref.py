"""Search for assets missing from ZeroPT across the reference sets in refBinaries/.

Inputs: build/asset-check/paths-in-code.json, data-references.json (from compare_assets.py / compare_data.py).
Usage:  python -I tools/verify/find_in_ref.py <project_root>
Output: build/asset-check/found-in-ref.json and summary table on stdout.
"""
import json
import os
import re
import sys

ROOT = sys.argv[1]
OUT_DIR = os.path.join(ROOT, 'build', 'asset-check')

# Reference sets: name -> root directory (containing char/, Field/, image/...)
REFS = {
    'BearPT': 'refBinaries/BearPT',
    'ExMachina-client': 'refBinaries/PT-Files-ExMachina/client',
    'ExMachina-server': 'refBinaries/PT-Files-ExMachina/server',
}
ALT = {'ini': ['ini', 'inx'], 'inx': ['inx', 'ini'], 'ase': ['ase', 'smd', 'smb'], 'smd': ['smd', 'ase']}
# Non-game-asset entries: skip
SKIP = re.compile(r'(^|\\)(software|windows)\\|\.(dll|exe)$|^\.?\\?$|%|\*', re.I)


def index(base):
    files, dirs = {}, set()
    for dp, dn, fn in os.walk(base):
        rel = os.path.relpath(dp, base).replace('\\', '/').lower()
        rel = '' if rel == '.' else rel
        if rel:
            dirs.add(rel)
        for f in fn:
            p = (rel + '/' + f.lower()) if rel else f.lower()
            files[p] = os.path.join(dp, f)
    return files, dirs


def wanted():
    out = []  # (group, path, is_dir)
    a = json.load(open(os.path.join(OUT_DIR, 'paths-in-code.json'), encoding='utf-8'))
    for x in a['client']['results']:
        c = x['literal']
        if x['category'] != 'asset' or SKIP.search(c):
            continue
        if x['status'] == 'missing' or (x['status'] == 'present-alt-ext' and c.lower().endswith('.bmp')):
            out.append(('client-code', c, c.endswith('\\') or '.' not in c.rsplit('\\', 1)[-1]))
    b = json.load(open(os.path.join(OUT_DIR, 'data-references.json'), encoding='utf-8'))
    for x in b['monster_npc']:
        if not x['client_has'] or not x['server_has']:
            out.append(('npc-model', x['reference'], False))
    for x in b['maps']:
        if not x['present'] and x['side'] == 'client':
            out.append(('map', x['reference'], False))
    for p in ('Bellatra\\bellatra.ini', 'FindGoodSoft.ini', 'cpItem.dat', 'char\\tmABCD\\'):
        out.append(('server', p, p.endswith('\\')))
    seen, uniq = set(), []
    for g, p, d in out:
        k = p.lower().replace('/', '\\').lstrip('.\\')
        if k not in seen:
            seen.add(k)
            uniq.append((g, p, d))
    return uniq


def find(path, is_dir, files, dirs):
    p = path.replace('\\', '/').lower().lstrip('./').rstrip('/')
    if is_dir:
        return [d for d in dirs if d == p or d.endswith('/' + p)][:1]
    root, ext = (p.rsplit('.', 1) + [''])[:2]
    hits = []
    for e in ALT.get(ext, [ext]):
        cand = root + '.' + e
        hits += [f for f in files if f == cand or f.endswith('/' + cand)]
        if hits:
            break
    return hits[:3]


idx = {k: index(os.path.join(ROOT, v)) for k, v in REFS.items() if os.path.isdir(os.path.join(ROOT, v))}
res = []
for g, p, d in wanted():
    found = {}
    for k, (files, dirs) in idx.items():
        h = find(p, d, files, dirs)
        if h:
            found[k] = h
    res.append({'group': g, 'path': p, 'is_dir': d, 'found_in': found})

json.dump(res, open(os.path.join(OUT_DIR, 'found-in-ref.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
hit = [r for r in res if r['found_in']]
print(f'Total {len(res)} missing entries; found in refBinaries: {len(hit)}')
for r in res:
    print(('FOUND  ' if r['found_in'] else 'MISSING'), r['group'], r['path'], '|', ', '.join(
        f'{k}:{v[0]}' for k, v in r['found_in'].items()))
