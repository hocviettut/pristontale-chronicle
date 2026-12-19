"""List which ZeroPT .inx files reference each file of the 011-04 overwrite set (model, motion, link).

Usage: python -I tools/asset-survey/overwrite_users.py <repo_root>
A file used by .inx outside the Assassin/Shaman families (e/me bodies, Tfh-E/Mmh-E heads, ce/cme costumes)
would change an existing class when overwritten.
"""
import csv
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_models as cm  # noqa: E402

root = sys.argv[1]
client = os.path.join(root, 'client')
man = os.path.join(root, '.planning', 'phases', '011-restore-missing-assets', 'manifests', '011-04-manifest.tsv')
with open(man, encoding='utf-8') as fh:
    targets = {r['dest_relpath'][len('client/'):].lower() for r in csv.DictReader(fh, delimiter='\t')}

files = cm.index_tree(client)
users = {t: set() for t in targets}
base = os.path.join(client, 'char', 'tmABCD')
for f in os.listdir(base):
    if not f.lower().endswith('.inx'):
        continue
    rel = 'char/tmABCD/' + f
    try:
        res = cm.check_inx(client, files, rel, want_deps=False)
    except OSError:
        continue
    if not res['status'].startswith(('OK', 'WARN', 'BAD-MODEL')):
        continue
    for d in (res['model'], res['motion'], cm.change_ext(res['link'], 'inx') if res['link'] else ''):
        if not d:
            continue
        r = cm.resolve(files, 'char/tmABCD', d)
        if r and r.lower() in users:
            users[r.lower()].add(f)

NEW_CLASS = re.compile(r'^(e\d{3}|me\d{3}|tfh-e\d+|mmh-e\d+|c(m)?e\d{3}|m[67]bip)\.inx$', re.I)
for t in sorted(users):
    if t.endswith(('.tga', '.bmp')):
        continue
    u = sorted(users[t])
    other = [x for x in u if not NEW_CLASS.match(x)]
    print(f"{t}\tusers={len(u)}\tother_class={other}")
