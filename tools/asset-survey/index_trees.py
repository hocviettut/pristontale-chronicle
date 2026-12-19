"""Index file trees (relative path, size, SHA-256, 16-byte header) for the asset survey.

Read-only on every input tree (refBinaries/ is read-only, D023). Output goes to
build/survey/assets/index-<name>.tsv. Re-running reuses hashes from the previous index
when size and mtime are unchanged, so a second run is fast.

Usage:
    python -I tools/asset-survey/index_trees.py <project_root> [name ...]

Names (default: all):
    pt2026   refBinaries/Priston_Tale
    bearpt   refBinaries/BearPT
    client   client
    server   server   (GameServer/, Field/, char/ only; binaries and logs skipped)
"""
import hashlib
import os
import sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
OUT = os.path.join(ROOT, 'build', 'survey', 'assets')
TREES = {
    'pt2026': ('refBinaries/Priston_Tale', None),
    'bearpt': ('refBinaries/BearPT', None),
    'client': ('client', None),
    'server': ('server', ('GameServer', 'Field', 'char', 'Bellatra', 'DataServer')),
}
COLS = ['relpath', 'size', 'mtime', 'sha256', 'head16']


def load_prev(path):
    prev = {}
    if not os.path.exists(path):
        return prev
    with open(path, encoding='utf-8') as fh:
        next(fh, None)
        for line in fh:
            parts = line.rstrip('\n').split('\t')
            if len(parts) == len(COLS):
                prev[parts[0]] = parts
    return prev


def sha_and_head(path):
    h = hashlib.sha256()
    head = b''
    with open(path, 'rb') as fh:
        first = True
        while True:
            chunk = fh.read(1 << 20)
            if not chunk:
                break
            if first:
                head = chunk[:16]
                first = False
            h.update(chunk)
    return h.hexdigest(), head.hex()


def index_tree(name):
    rel_root, only = TREES[name]
    base = os.path.join(ROOT, rel_root)
    out_path = os.path.join(OUT, f'index-{name}.tsv')
    prev = load_prev(out_path)
    rows = []
    reused = 0
    for dp, dn, fn in os.walk(base):
        rel_dir = os.path.relpath(dp, base).replace('\\', '/')
        rel_dir = '' if rel_dir == '.' else rel_dir
        if only and rel_dir == '':
            dn[:] = [d for d in dn if d in only]
        dn.sort()
        for f in sorted(fn):
            if only and rel_dir == '':
                continue
            full = os.path.join(dp, f)
            rel = f'{rel_dir}/{f}' if rel_dir else f
            try:
                st = os.stat(full)
            except OSError:
                continue
            p = prev.get(rel)
            if p and p[1] == str(st.st_size) and p[2] == str(int(st.st_mtime)):
                rows.append(p)
                reused += 1
                continue
            digest, head = sha_and_head(full)
            rows.append([rel, str(st.st_size), str(int(st.st_mtime)), digest, head])
    os.makedirs(OUT, exist_ok=True)
    tmp = out_path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('\t'.join(COLS) + '\n')
        for r in rows:
            fh.write('\t'.join(r) + '\n')
    os.replace(tmp, out_path)
    total = sum(int(r[1]) for r in rows)
    print(f'{name}: {len(rows)} files, {total / 1e9:.2f} GB, reused {reused} hashes -> {out_path}')


names = sys.argv[2:] or list(TREES)
for n in names:
    index_tree(n)
