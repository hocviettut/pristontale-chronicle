"""Diff reference file trees against ZeroPT client/ (and server/) using the indexes from index_trees.py.

Read-only. Inputs: build/survey/assets/index-{pt2026,bearpt,client,server}.tsv.
Outputs (build/survey/assets/):
    diff-<ref>-vs-client.tsv     one row per reference file with status:
        identical          same mapped path, same SHA-256
        different          same mapped path, different bytes
        moved-identical    path missing in ZeroPT but the same bytes exist elsewhere in client/
        missing            not present in ZeroPT client/ at the mapped path, bytes not present anywhere
    diff-bearpt-vs-server.tsv    BearPT GameServer/ vs server/GameServer/ (same statuses)
    only-in-client-vs-<ref>.tsv  ZeroPT client files with no counterpart in the reference (base tree, vi/ overlay excluded)
    summary-<ref>.tsv            counts and bytes per folder (2 levels) x extension x status

Path mapping (reference -> ZeroPT): wav/<x> -> game/Audio/<x> (K016); everything else is the same
relative path, compared case-insensitively with '/' separators. client/vi/ (Phase 014 overlay) is
excluded from the base comparison and reported separately as status column `vi_overlay`.

Usage:  python -I tools/asset-survey/diff_trees.py <project_root>
"""
import collections
import os
import sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
DIR = os.path.join(ROOT, 'build', 'survey', 'assets')


def load(name):
    rows = {}
    path = os.path.join(DIR, f'index-{name}.tsv')
    with open(path, encoding='utf-8') as fh:
        next(fh)
        for line in fh:
            rel, size, _mtime, sha, head = line.rstrip('\n').split('\t')
            rows[rel.lower()] = (rel, int(size), sha, head)
    return rows


def map_ref_to_client(key):
    if key.startswith('wav/'):
        return 'game/audio/' + key[4:]
    return key


def group_of(key):
    parts = key.split('/')
    if len(parts) == 1:
        return '(root)'
    if len(parts) == 2:
        return parts[0]
    return parts[0] + '/' + parts[1]


def ext_of(key):
    base = key.rsplit('/', 1)[-1]
    return base.rsplit('.', 1)[-1] if '.' in base else '(none)'


def diff(ref_name, ref, dst, dst_label, prefix_filter=None, dst_prefix=''):
    base = {k: v for k, v in dst.items() if not k.startswith('vi/')}
    vi = {k[3:]: v for k, v in dst.items() if k.startswith('vi/')}
    by_hash = collections.defaultdict(list)
    for k, v in base.items():
        by_hash[v[2]].append(v[0])
    out_rows = []
    summary = collections.Counter()
    summary_bytes = collections.Counter()
    matched_dst = set()
    for key, (rel, size, sha, head) in sorted(ref.items()):
        if prefix_filter and not key.startswith(prefix_filter):
            continue
        mapped = dst_prefix + map_ref_to_client(key[len(prefix_filter):] if prefix_filter else key)
        hit = base.get(mapped)
        elsewhere = ''
        if hit:
            matched_dst.add(mapped)
            status = 'identical' if hit[2] == sha else 'different'
            dst_rel, dst_sha = hit[0], hit[2]
        else:
            dst_rel, dst_sha = '', ''
            others = by_hash.get(sha)
            if others:
                status = 'moved-identical'
                elsewhere = others[0]
            else:
                status = 'missing'
        v = vi.get(mapped)
        vi_status = '' if not v else ('vi-identical' if v[2] == sha else 'vi-different')
        out_rows.append([rel, status, str(size), sha, head, dst_rel, dst_sha, elsewhere, vi_status])
        g = (group_of(key), ext_of(key), status)
        summary[g] += 1
        summary_bytes[g] += size
    out = os.path.join(DIR, f'diff-{ref_name}-vs-{dst_label}.tsv')
    with open(out, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('ref_relpath\tstatus\tsize\tref_sha256\thead16\tzeropt_relpath\tzeropt_sha256\tsame_bytes_at\tvi_overlay\n')
        for r in out_rows:
            fh.write('\t'.join(r) + '\n')
    sout = os.path.join(DIR, f'summary-{ref_name}-vs-{dst_label}.tsv')
    with open(sout, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('folder\text\tstatus\tfiles\tbytes\n')
        for (g, e, s), n in sorted(summary.items()):
            fh.write(f'{g}\t{e}\t{s}\t{n}\t{summary_bytes[(g, e, s)]}\n')
    totals = collections.Counter()
    for (g, e, s), n in summary.items():
        totals[s] += n
    print(f'{ref_name} vs {dst_label}: ' + ', '.join(f'{k}={v}' for k, v in sorted(totals.items())) + f' -> {out}')
    return matched_dst, base


def only_in_client(ref_name, ref, base):
    mapped_ref = {map_ref_to_client(k) for k in ref}
    out = os.path.join(DIR, f'only-in-client-vs-{ref_name}.tsv')
    cnt = collections.Counter()
    with open(out, 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('client_relpath\tsize\tsha256\n')
        for k, (rel, size, sha, head) in sorted(base.items()):
            if k not in mapped_ref:
                fh.write(f'{rel}\t{size}\t{sha}\n')
                cnt[group_of(k)] += 1
    print(f'only in client vs {ref_name}: {sum(cnt.values())} files -> {out}')


client = load('client')
for ref_name in ('pt2026', 'bearpt'):
    p = os.path.join(DIR, f'index-{ref_name}.tsv')
    if not os.path.exists(p):
        print(f'skip {ref_name}: no index')
        continue
    ref = load(ref_name)
    if ref_name == 'bearpt':
        ref_client = {k: v for k, v in ref.items() if not k.startswith(('gameserver/', 'gameserver_backup/', 'server-dotnet/', 'dataserver/', 'tools/', 'logfile/', 'logitemdata/', 'postbox/', 'blackuser/', 'pritator/'))}
    else:
        ref_client = ref
    _m, base = diff(ref_name, ref_client, client, 'client')
    only_in_client(ref_name, ref_client, base)
    if ref_name == 'bearpt' and os.path.exists(os.path.join(DIR, 'index-server.tsv')):
        server = load('server')
        diff('bearpt-gameserver', ref, server, 'server', prefix_filter='gameserver/', dst_prefix='gameserver/')
    if ref_name == 'pt2026' and os.path.exists(os.path.join(DIR, 'index-server.tsv')):
        # World.exe loads models (char/) and stage meshes (Field/<map>/*.smd) from server/ too
        server = load('server')
        ref_srv = {k: v for k, v in ref.items()
                   if k.startswith('char/') or (k.startswith('field/') and k.endswith('.smd'))}
        diff('pt2026-serverside', ref_srv, server, 'server')
