"""Pre-check the smFindFile mtime rule for every .inx row of the Phase 011 manifests.

smFindFile rejects an .inx that is older than its .inf/.ini sibling and the client then rewrites it
(smRead3d.cpp:1824-1885, fileread.cpp:975-988). After shutil.copy2 the destination keeps the source
mtime, so compare the source .inx mtime against any sibling .inf/.ini that will exist at the
destination: already in client/, or arriving in any Phase 011 manifest (with its source mtime).

Usage: python -I tools/asset-survey/inx_mtime_precheck.py <repo_root>
"""
import csv
import os
import sys

root = sys.argv[1]
man_dir = os.path.join(root, '.planning', 'phases', '011-restore-missing-assets', 'manifests')
TREE = {'pt2026': 'refBinaries/Priston_Tale', 'bearpt': 'refBinaries/BearPT'}

rows = []
for name in sorted(os.listdir(man_dir)):
    if name.startswith('011-') and name.endswith('.tsv'):
        with open(os.path.join(man_dir, name), encoding='utf-8') as fh:
            for r in csv.DictReader(fh, delimiter='\t'):
                r['_batch'] = name
                rows.append(r)

incoming = {}
for r in rows:
    tree = TREE.get(r['source_tree'])
    if tree:
        incoming[r['dest_relpath'].lower()] = os.path.getmtime(os.path.join(root, tree, r['source_relpath']))

bad = checked = 0
for r in rows:
    dest = r['dest_relpath']
    if not dest.lower().endswith('.inx') or r['source_tree'] not in TREE:
        continue
    checked += 1
    inx_m = incoming[dest.lower()]
    stem = dest[:-4]
    for ext in ('.inf', '.ini'):
        sib = (stem + ext)
        sib_m = incoming.get(sib.lower())
        where = 'manifest'
        if sib_m is None:
            p = os.path.join(root, sib)
            if not os.path.exists(p):
                continue
            sib_m = os.path.getmtime(p)
            where = 'client'
        if inx_m < sib_m:
            bad += 1
            print(f"OLDER\t{r['_batch']}\t{dest}\t{ext} ({where}) newer by {sib_m - inx_m:.0f}s")
print(f'checked {checked} .inx rows; {bad} older than a sibling')
