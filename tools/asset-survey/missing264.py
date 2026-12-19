"""Re-check the 264 originally missing ZeroPT paths (Phase 003, build/asset-check/found-in-ref.json)
against today's client/ and server/ and the 2026 / BearPT / ExMachina reference trees.

Read-only. Uses the indexes from index_trees.py for client, server, pt2026, bearpt and walks
refBinaries/PT-Files-ExMachina directly (names only).

Output: build/survey/assets/missing264-status.tsv with columns
    group, path, is_dir, now_in_zeropt, pt2026_hit, bearpt_hit, exmachina_hit, proposed_source
proposed_source follows D020/D052: pt2026 first; BearPT only where 2026 lacks the file; ExMachina last.

Usage: python -I tools/asset-survey/missing264.py <project_root>
"""
import json
import os
import re
import sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
DIR = os.path.join(ROOT, 'build', 'survey', 'assets')
ALT = {'ini': ['ini', 'inx'], 'inx': ['inx', 'ini'], 'ase': ['ase', 'smd', 'smb'], 'smd': ['smd', 'ase']}


def load_index(name):
    files = set()
    with open(os.path.join(DIR, f'index-{name}.tsv'), encoding='utf-8') as fh:
        next(fh)
        for line in fh:
            files.add(line.split('\t', 1)[0].lower())
    return files


def walk(base):
    files = set()
    for dp, _dn, fn in os.walk(base):
        rel = os.path.relpath(dp, base).replace('\\', '/').lower()
        rel = '' if rel == '.' else rel
        for f in fn:
            files.add((rel + '/' + f.lower()) if rel else f.lower())
    return files


def dirs_of(files):
    d = set()
    for f in files:
        parts = f.split('/')[:-1]
        for i in range(1, len(parts) + 1):
            d.add('/'.join(parts[:i]))
    return d


def map_audio(files):
    """2026 / BearPT keep audio under wav/; ZeroPT code asks for game/Audio/ (K016)."""
    out = set(files)
    for f in files:
        if f.startswith('wav/'):
            out.add('game/audio/' + f[4:])
    return out


def find(path, is_dir, files, dirs):
    p = path.replace('\\', '/').lower().lstrip('./').rstrip('/')
    if not p:
        return ''
    if is_dir:
        hits = [d for d in dirs if d == p or d.endswith('/' + p)]
        return hits[0] if hits else ''
    root, ext = (p.rsplit('.', 1) + [''])[:2] if '.' in p.rsplit('/', 1)[-1] else (p, '')
    for e in ALT.get(ext, [ext]):
        cand = root + ('.' + e if e else '')
        if cand in files:
            return cand
        hits = sorted(f for f in files if f.endswith('/' + cand))
        if hits:
            return hits[0]
    return ''


def main():
    src = json.load(open(os.path.join(ROOT, 'build', 'asset-check', 'found-in-ref.json'), encoding='utf-8'))
    trees = {
        'zeropt': load_index('client') | {'server/' + f for f in load_index('server')},
        'pt2026': map_audio(load_index('pt2026')),
        'bearpt': map_audio(load_index('bearpt')),
        'exmachina': walk(os.path.join(ROOT, 'refBinaries', 'PT-Files-ExMachina')),
    }
    # server/ entries are matched both with and without the server/ prefix
    trees['zeropt'] |= load_index('server')
    tdirs = {k: dirs_of(v) for k, v in trees.items()}
    rows = []
    counts = {k: 0 for k in ('zeropt', 'pt2026', 'bearpt', 'exmachina', 'none')}
    for e in src:
        group = e.get('group', e.get('nhom'))
        path = e.get('path', e.get('duong_dan'))
        is_dir = e.get('is_dir', e.get('thu_muc'))
        hits = {k: find(path, is_dir, trees[k], tdirs[k]) for k in trees}
        if hits['zeropt']:
            proposed = 'already-present'
            counts['zeropt'] += 1
        elif hits['pt2026']:
            proposed = 'pt2026'
            counts['pt2026'] += 1
        elif hits['bearpt']:
            proposed = 'bearpt'
            counts['bearpt'] += 1
        elif hits['exmachina']:
            proposed = 'exmachina'
            counts['exmachina'] += 1
        else:
            proposed = 'none'
            counts['none'] += 1
        rows.append([group, path, str(bool(is_dir)), hits['zeropt'], hits['pt2026'], hits['bearpt'],
                     hits['exmachina'], proposed])
    out = os.path.join(DIR, 'missing264-status.tsv')
    with open(out, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('group\tpath\tis_dir\tnow_in_zeropt\tpt2026_hit\tbearpt_hit\texmachina_hit\tproposed_source\n')
        for r in rows:
            fh.write('\t'.join(r) + '\n')
    hit_any = {k: sum(1 for r in rows if r[i]) for k, i in (('pt2026', 4), ('bearpt', 5), ('exmachina', 6))}
    print(f'{len(rows)} entries; first-choice source: ' + ', '.join(f'{k}={v}' for k, v in counts.items()))
    print('hits per tree (any): ' + ', '.join(f'{k}={v}' for k, v in hit_any.items()))
    print(f'-> {out}')


main()
