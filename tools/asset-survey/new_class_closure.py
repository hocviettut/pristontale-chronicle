"""Dependency closure of the Assassin / Shaman / Martial player assets in the 2026 client, compared
with ZeroPT client/ and BearPT. Read-only; no game executable is run.

Class file families (verified in the 2026 tree, see .planning/phases/016-new-classes/016-RESEARCH-ASSETS.md):
    Assassin  body e###.inx, head tfh-e*.inx, costume ce*.inx, motion M6Bip.inx + m6.smb, Player/Assassin
    Shaman    body me###.inx, head mmh-e*.inx, costume cme*.inx, motion M7Bip.inx + m7.smb, Player/Shaman
    Martial   body f###.inx, head tfh-f*.inx, costume cf*.inx,  motion M8Bip.inx + m8.smb, Player/Martial

Inputs: build/survey/assets/index-{pt2026,bearpt,client}.tsv and diff-pt2026-vs-client-normalized.tsv
Output: build/survey/assets/new-class-closure.tsv and a summary on stdout.

Usage: python -I tools/asset-survey/new_class_closure.py <project_root>
"""
import collections
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_models as cm  # noqa: E402

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
DIR = os.path.join(ROOT, 'build', 'survey', 'assets')
BASE = os.path.join(ROOT, 'refBinaries', 'Priston_Tale')

CLASSES = {
    'Assassin': {
        'seed': re.compile(r'^char/tmabcd/(e\d{3}|tfh-e[^/]*|ce\d+[^/]*|m6bip)\.inx$'),
        'extra': re.compile(r'^(char/tmabcd/(m6\.smb|tfbe[^/]*|ctfbe[^/]*|tfh-e[^/]*\.inf|e\d{3}\.inf)|wav/effects/player/assassin/.*)$'),
    },
    'Shaman': {
        'seed': re.compile(r'^char/tmabcd/(me\d{3}|mmh-e[^/]*|cme\d+[^/]*|m7bip)\.inx$'),
        'extra': re.compile(r'^(char/tmabcd/(m7\.smb|mmbe[^/]*|cmmbe[^/]*|mmh-e[^/]*\.inf|me\d{3}\.inf)|wav/effects/player/shaman/.*)$'),
    },
    'Martial': {
        'seed': re.compile(r'^char/tmabcd/(f\d{3}|tfh-f[^/]*|cf\d+[^/]*|m8bip)\.inx$'),
        'extra': re.compile(r'^(char/tmabcd/(m8\.smb|tfbf[^/]*|ctfbf[^/]*|tfh-f[^/]*\.inf|f\d{3}\.inf)|wav/effects/player/martial/.*)$'),
    },
}


def load_index(name):
    rows = {}
    with open(os.path.join(DIR, f'index-{name}.tsv'), encoding='utf-8') as fh:
        next(fh)
        for line in fh:
            rel, size, _m, sha, head = line.rstrip('\n').split('\t')
            rows[rel.lower()] = (rel, int(size), sha, head)
    return rows


def load_diff():
    rows = {}
    with open(os.path.join(DIR, 'diff-pt2026-vs-client-normalized.tsv'), encoding='utf-8') as fh:
        next(fh)
        for line in fh:
            c = line.rstrip('\n').split('\t')
            rows[c[0].lower()] = c
    return rows


def role_of(key):
    name = key.rsplit('/', 1)[-1]
    if key.startswith('wav/'):
        return 'sound'
    if name.endswith('.smb'):
        return 'motion'
    if re.match(r'm\dbip\.inx$', name):
        return 'motion-link'
    if name.endswith(('.bmp', '.tga')):
        return 'texture'
    if name.endswith('.smd'):
        return 'mesh'
    if re.match(r'(tfh|mmh)-', name):
        return 'head'
    if re.match(r'c(e|me|f)\d', name):
        return 'costume'
    return 'body'


def main():
    pt = load_index('pt2026')
    bear = load_index('bearpt')
    diff = load_diff()
    files = {k: v[0] for k, v in pt.items()}
    out_rows = []
    summary = collections.Counter()
    bad_inx = []
    for cls, spec in CLASSES.items():
        todo = [files[k] for k in files if spec['seed'].search(k)]
        seen = set()
        checks = {}
        while todo:
            rel = todo.pop()
            key = rel.lower()
            if key in seen:
                continue
            seen.add(key)
            if key.endswith('.inx'):
                r = cm.check_inx(BASE, files, rel, True)
                checks[key] = r['status']
                if r['status'] != 'OK':
                    bad_inx.append((cls, rel, r['status']))
                for d in r['found']:
                    if d.lower() not in seen:
                        todo.append(d)
        for k in files:
            if spec['extra'].search(k):
                seen.add(k)
        for key in sorted(seen):
            rel, size, sha, head = pt[key]
            d = diff.get(key)
            status = d[1] if d else 'n/a'
            if d and d[1] == 'different' and d[9] == 'same-after-descramble':
                status = 'same-after-descramble'
            b = bear.get(key)
            bear_status = 'absent' if not b else ('same-as-2026' if b[2] == sha else 'differs-from-2026')
            loader = checks.get(key, '')
            if key.endswith(('.smd', '.smb')):
                ok, _h = cm.smd_header_ok(os.path.join(BASE, rel))
                loader = 'OK' if ok else 'BAD-HEADER'
            elif key.endswith('.bmp'):
                loader = 'OK' if head[:4] in ('424d', '4138', '4338') else 'BAD-HEADER'
            elif key.endswith('.tga'):
                loader = 'OK' if head[:4] in ('4738',) or head[:4] == '0000' else 'CHECK'
            elif key.endswith('.wav'):
                loader = 'OK' if head[:8] in ('4a4f444f', '52494646') else 'BAD-HEADER'
            role = role_of(key)
            out_rows.append([cls, role, rel, str(size), sha, status, bear_status, loader])
            summary[(cls, role, status)] += 1
            summary[(cls, 'ALL', status)] += 1
            summary[(cls, 'BYTES', status)] += size
    out = os.path.join(DIR, 'new-class-closure.tsv')
    with open(out, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('class\trole\tpt2026_relpath\tsize\tsha256\tvs_zeropt\tbearpt\tloader_check\n')
        for r in out_rows:
            fh.write('\t'.join(r) + '\n')
    for cls in CLASSES:
        print(f'== {cls}')
        for (c, role, st), n in sorted(summary.items()):
            if c == cls and role not in ('BYTES',):
                extra = f' ({summary[(cls, "BYTES", st)] / 1e6:.1f} MB)' if role == 'ALL' else ''
                print(f'   {role:12} {st:22} {n}{extra}')
    print(f'inx not OK: {len(bad_inx)}')
    for b in bad_inx[:20]:
        print('  ', b)
    print(f'-> {out}')


main()
