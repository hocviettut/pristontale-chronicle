"""Generate the Phase 011 approval manifests (D003 gate) from the survey TSVs. Read-only on assets.

Inputs (build/survey/assets/, produced by index_trees.py, diff_trees.py, normalize_diff.py,
new_class_closure.py, missing264.py):
    index-{pt2026,bearpt,client}.tsv, diff-pt2026-vs-client-normalized.tsv,
    new-class-closure.tsv, missing264-status.tsv
Outputs (.planning/phases/011-restore-missing-assets/manifests/):
    011-01-manifest.tsv   code-referenced gaps (Phase 003 list re-checked), 2026 first (D020/D052)
    011-01-optional.tsv   gaps only BearPT / ExMachina can fill (optional; per-row user decision, D052)
    011-02-manifest.tsv   new-class additive pack (models, heads, costumes, Martial motion, icons, sounds, effects)
    011-03-manifest.tsv   new-class weapon item art (itWD / itWN / itWV icons and drop models), additive
    011-04-manifest.tsv   new-class overwrite set (files that exist in ZeroPT with other bytes) - GATE, 016-coupled
    summary.tsv           row and byte counts per manifest and reason

Source-priority rules (D020, D036, D052):
    * general assets: refBinaries/Priston_Tale (pt2026) first; BearPT only where 2026 lacks the file
      and the content is not BearPT-only custom content; ExMachina last.
    * text-bearing sprites: 2026 sprites carry Vietnamese text (K029) and go to client/vi/; the English
      base comes from BearPT only where BearPT has the same item (JobTitle 1-5 per class).
    * destination rule: wav/<x> -> client/game/Audio/<x> (K016); everything else keeps its relative path.

Manifest columns:
    source_tree  source_relpath  dest_relpath  size  sha256  dest_state  reason

Usage: python -I tools/asset-survey/build_manifests.py <project_root>
"""
import collections
import hashlib
import os
import re
import sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
SURVEY = os.path.join(ROOT, 'build', 'survey', 'assets')
OUT = os.path.join(ROOT, '.planning', 'phases', '011-restore-missing-assets', 'manifests')
TREE_ROOT = {'pt2026': 'refBinaries/Priston_Tale', 'bearpt': 'refBinaries/BearPT',
             'exmachina': 'refBinaries/PT-Files-ExMachina'}
COLS = ['source_tree', 'source_relpath', 'dest_relpath', 'size', 'sha256', 'dest_state', 'reason']

# Skill / effect name tokens of the three new classes (2026 skill icon file names, K-proposal in
# 016-RESEARCH-ASSETS.md). Lower-case, spaces and underscores removed before matching.
NEW_CLASS_EFFECT_TOKENS = [
    # Assassin
    'stinger', 'stingger', 'runninghit', 'wisp', 'venomthorn', 'venomthrone', 'alas', 'soulshock',
    'soresword', 'beatup', 'inpes', 'frostwind', 'polluted', 'pastingshadow', 'violencestab',
    'jbomb', 'jumbomb', 'roundslash', 'assassin',
    # Shaman
    'darkbolt', 'darkwave', 'curselazy', 'innerpeace', 'spiritualflare', 'spiritualmanacle',
    'chasinghunt', 'migal', 'rainmaker', 'landofghost', 'haunt', 'scratch', 'recallbloodyknight',
    'judgement', 'adventmidranda', 'mourningpray', 'creed', 'pressofdeity', 'ghostynail',
    'highregeneration', 'shaman',
    # Martial
    'martialartist', 'martial', 'lowkick', 'heelkick', 'typhoon', 'huntinghawk', 'linebreaking',
    'bodycheck', 'tornadocannon', 'risingelbow', 'warcry', 'rageup', 'instantbulkup', 'steelers',
    'hardtraining', 'combination', 'doubleblow', 'heavystraight', 'patriot',
]
EXCLUDE_TOKENS = ['goblinshaman', 'bs_midranda']
# Files the game writes itself (AssaUtil.cpp:12 debug log, OnSever.cpp:26221 castle state): never copied.
RUNTIME_GENERATED = {'assaloadingfile.txt', 'blesscastle.dat', 'server/blesscastle.dat', 'savedata'}
# Referenced but never shown: party_win.bmp only in the #else branch of USE_PROSTONTALE
# (cE_chatlist.cpp:2065, tjclanDEF.h:6 defines it); title-clan.bmp is loaded (cE_chatlist.cpp:2028)
# into hChatListBoxTitle, which is never drawn, and the 2026 copy carries Vietnamese text. Not copied.
NOT_SHOWN = {'image/party/party_win.bmp', 'image/party/title-clan.bmp'}
# Server-side config read by World.exe (OnSever.cpp:4373 Open_SODConfig("Bellatra\\bellatra.ini")).
SERVER_DEST = {'bellatra/bellatra.ini': 'server/Bellatra/bellatra.ini'}


def load_index(name):
    rows = {}
    with open(os.path.join(SURVEY, f'index-{name}.tsv'), encoding='utf-8') as fh:
        next(fh)
        for line in fh:
            rel, size, _m, sha, _h = line.rstrip('\n').split('\t')
            rows[rel.lower()] = (rel, int(size), sha)
    return rows


def load_tsv(name):
    with open(os.path.join(SURVEY, name), encoding='utf-8') as fh:
        header = fh.readline().rstrip('\n').split('\t')
        return [dict(zip(header, line.rstrip('\n').split('\t'))) for line in fh]


def dest_for(src_rel, vi=False):
    rel = src_rel
    if rel.lower().startswith('wav/'):
        rel = 'game/Audio/' + rel[4:]
    return ('client/vi/' if vi else 'client/') + rel


def main():
    pt = load_index('pt2026')
    bear = load_index('bearpt')
    client = load_index('client')
    diff = {r['ref_relpath'].lower(): r for r in load_tsv('diff-pt2026-vs-client-normalized.tsv')}
    exm = {}
    exm_base = os.path.join(ROOT, TREE_ROOT['exmachina'])
    for dp, _dn, fn in os.walk(exm_base):
        for f in fn:
            rel = os.path.relpath(os.path.join(dp, f), exm_base).replace('\\', '/')
            exm[rel.lower()] = rel
    manifests = collections.defaultdict(list)
    seen_dest = set()

    def dest_state(dest):
        if dest.startswith('server/'):
            return 'exists' if os.path.exists(os.path.join(ROOT, dest)) else 'absent'
        hit = client.get(dest[len('client/'):].lower())
        return 'absent' if not hit else 'exists'

    def add(batch, tree, rel, reason, vi=False):
        idx = {'pt2026': pt, 'bearpt': bear}[tree]
        _r, size, sha = idx[rel.lower()]
        dest = dest_for(rel, vi)
        if dest.lower() in seen_dest:
            return
        seen_dest.add(dest.lower())
        manifests[batch].append([tree, rel, dest, str(size), sha, dest_state(dest), reason])

    # ---- 011-01: Phase 003 code-referenced gaps (re-checked by missing264.py)
    for r in load_tsv('missing264-status.tsv'):
        src = r['proposed_source']
        if src not in ('pt2026', 'bearpt', 'exmachina'):
            continue
        hit = r[{'pt2026': 'pt2026_hit', 'bearpt': 'bearpt_hit', 'exmachina': 'exmachina_hit'}[src]]
        reason = f"code reference '{r['path']}' (Phase 003 list, group {r['group']})"
        if hit.lower() in RUNTIME_GENERATED:
            continue  # written by the game itself at run time; never copied
        if hit.lower() in NOT_SHOWN:
            continue
        if src == 'exmachina':
            real = exm.get(hit)
            if not real:
                continue
            side = 'server/' if hit.startswith('server/') else 'client/'
            dest = SERVER_DEST.get(real.split('/', 1)[1].lower(), side + real.split('/', 1)[1])
            if dest.lower() in seen_dest:
                continue
            seen_dest.add(dest.lower())
            full = os.path.join(ROOT, TREE_ROOT['exmachina'], real)
            sha = hashlib.sha256(open(full, 'rb').read()).hexdigest()
            manifests['011-01-optional'].append(['exmachina', real, dest, str(os.path.getsize(full)), sha,
                                                 dest_state(dest), reason + '; ExMachina only, D052 optional'])
            continue
        idx = pt if src == 'pt2026' else bear
        if hit.startswith('game/audio/'):
            hit = 'wav/' + hit[len('game/audio/'):]  # reference trees keep audio under wav/ (K016)
        targets = [k for k in idx if k == hit or k.startswith(hit + '/')] if r['is_dir'] == 'True' else [hit]
        for k in targets:
            rel = idx[k][0]
            if src == 'pt2026':
                add('011-01', 'pt2026', rel, reason)
            else:
                _r, size, sha = bear[k]
                dest = SERVER_DEST.get(k, dest_for(rel))
                if dest.lower() in seen_dest:
                    continue
                seen_dest.add(dest.lower())
                manifests['011-01-optional'].append(['bearpt', rel, dest, str(size), sha,
                                                     dest_state(dest), reason + '; BearPT only, D052 optional'])

    # ---- 011-02 / 011-04: new-class closure
    for r in load_tsv('new-class-closure.tsv'):
        rel = r['pt2026_relpath']
        st = r['vs_zeropt']
        reason = f"{r['class']} {r['role']}"
        if st in ('missing', 'moved-identical'):
            add('011-02', 'pt2026', rel, reason + (' (bytes exist elsewhere in ZeroPT; loader needs this path)' if st == 'moved-identical' else ''))
        elif st == 'different':
            add('011-04', 'pt2026', rel, reason + ' (overwrites ZeroPT file; motion/mesh revision; couple with 016)')

    # ---- 011-02: skill icons, job titles, sounds, effects
    for k, (rel, size, sha) in sorted(pt.items()):
        m = re.match(r'image/sinimage/skill/(assassin|shaman|martial)/(button|jobtitle)/', k)
        if m:
            d = diff.get(k)
            if m.group(2) == 'button':
                if d and d['status'] in ('missing', 'moved-identical'):
                    add('011-02', 'pt2026', rel, f'{m.group(1).title()} skill button (2026 = BearPT bytes)')
            else:
                # Vietnamese text in 2026 sprites -> vi overlay; English base from BearPT (D036/D052)
                add('011-02', 'pt2026', rel, f'{m.group(1).title()} job title, Vietnamese text (vi overlay)', vi=True)
                if k in bear:
                    add('011-02', 'bearpt', bear[k][0], f'{m.group(1).title()} job title, English text (base)')
            continue
        if re.match(r'startimage/login/tff0\d-[ab]\.tga$', k):
            add('011-02', 'pt2026', rel, 'Martial character-creation portrait (no text)')
            continue
        if re.match(r'startimage/login/charselect/t_c(hr|ls)-ma', k):
            # Vietnamese class name/description baked in; no English source exists (BearPT lacks Martial
            # CharSelect sprites) -> vi overlay now, English base is rendered in 011-02 step (GATE)
            add('011-02', 'pt2026', rel, 'Martial class-select sprite, Vietnamese text (vi overlay)', vi=True)
            continue
        if re.match(r'image/sinimage/skill/keep/ma\d?_', k):
            d = diff.get(k)
            if d and d['status'] in ('missing', 'moved-identical'):
                add('011-02', 'pt2026', rel, 'Martial buff keep-icon')
            continue
        if k.startswith(('effect/', 'image/sinimage/assaeffect/', 'wav/effects/skill/', 'wav/effects/player/martial/')):
            d = diff.get(k)
            if not d or d['status'] not in ('missing', 'moved-identical'):
                continue
            flat = k.replace(' ', '').replace('_', '')
            if any(t in flat for t in EXCLUDE_TOKENS):
                continue
            if 'skill5' in flat and 'martial' not in flat:
                continue  # tier-5 skills of the 8 existing classes: not new-class content (D005)
            if k.startswith('wav/effects/skill/'):
                # all 17 skill sounds missing in ZeroPT are the Martial skill set (survey 2026-12-19)
                add('011-02', 'pt2026', rel, 'Martial skill sound')
                continue
            if k.startswith('wav/effects/player/martial/') or any(t in flat for t in NEW_CLASS_EFFECT_TOKENS):
                add('011-02', 'pt2026', rel, 'new-class skill effect/sound (name match, review in UAT)')

    # ---- 011-03: new weapon types (icons + drop models)
    for k, (rel, size, sha) in sorted(pt.items()):
        name = k.rsplit('/', 1)[-1]
        if k.startswith('image/sinimage/items/') and re.match(r'l?(it)?w[dnv]\d', name):
            d = diff.get(k)
            if d and d['status'] in ('missing', 'moved-identical'):
                add('011-03', 'pt2026', rel, 'new-class weapon art (dagger WD / phantom WN / Martial WV)')

    os.makedirs(OUT, exist_ok=True)
    summary = []
    for batch, rows in sorted(manifests.items()):
        path = os.path.join(OUT, f'{batch}-manifest.tsv' if not batch.endswith('optional') else f'{batch}.tsv')
        rows.sort(key=lambda r: (r[2].lower()))
        with open(path, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write('\t'.join(COLS) + '\n')
            for r in rows:
                fh.write('\t'.join(r) + '\n')
        by_state = collections.Counter(r[5] for r in rows)
        total = sum(int(r[3]) for r in rows if r[3])
        summary.append([batch, str(len(rows)), str(total), ','.join(f'{k}={v}' for k, v in sorted(by_state.items()))])
        print(f'{batch}: {len(rows)} rows, {total / 1e6:.1f} MB, dest states {dict(by_state)} -> {path}')
    with open(os.path.join(OUT, 'summary.tsv'), 'w', encoding='utf-8', newline='\n') as fh:
        fh.write('batch\trows\tbytes\tdest_states\n')
        for s in summary:
            fh.write('\t'.join(s) + '\n')


main()
