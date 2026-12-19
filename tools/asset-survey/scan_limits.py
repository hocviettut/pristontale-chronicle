"""Count files that ZeroPT client start-up scans enumerate into fixed-size tables.

Usage: python -I tools/asset-survey/scan_limits.py <repo_root>

Scans checked (source/SrcGame/src):
- Effect\\Particle\\*.*            -> HoNewParticleResMgr materials, MAX_MATERIAL 150 (HoNewParticleMgr.h:17)
- image\\Sinimage\\AssaEffect + Effect\\AssaEffect (recursive) -> AssaRes, MAX_RES_BUFFER 1000 (AssaUtil.cpp:66)
- snFindEffects[] folders *.wav    -> snEffect[], snEFFECT_MAX 1300 (effectsnd.cpp:367); sangJuWav, NUM_SOUNDS 1700
Reports current counts in client/ and the counts after adding each Phase 011 manifest.
"""
import csv
import os
import re
import sys

root = sys.argv[1]
client = os.path.join(root, 'client')
src = os.path.join(root, 'source', 'SrcGame', 'src', 'effectsnd.cpp')
man_dir = os.path.join(root, '.planning', 'phases', '011-restore-missing-assets', 'manifests')


def listdir_ci(path):
    try:
        return os.listdir(path)
    except OSError:
        return []


def particle_top(c):
    d = os.path.join(c, 'Effect', 'Particle')
    return {f.lower() for f in listdir_ci(d) if os.path.isfile(os.path.join(d, f)) and len(f) > 3}


def assa_files(c):
    out = set()
    for base in (os.path.join(c, 'image', 'Sinimage', 'AssaEffect'), os.path.join(c, 'Effect', 'AssaEffect')):
        for dp, _dn, fn in os.walk(base):
            for f in fn:
                if len(f) > 4:
                    out.add(os.path.relpath(os.path.join(dp, f), c).replace('\\', '/').lower())
    return out


text = open(src, encoding='latin-1').read()
start = text.find('snFindEffects')
block = text[start:text.find('};', start)]
sound_dirs = [p.replace('\\\\', '/').lower() for p in re.findall(r'"(game\\\\[^"]+)"', block)]


def sound_files(c):
    out = set()
    for d in sound_dirs:
        full = os.path.join(c, *d.strip('/').split('/'))
        for f in listdir_ci(full):
            if f.lower().endswith('.wav'):
                out.add((d + f).lower())
    return out


cur_p, cur_a, cur_s = particle_top(client), assa_files(client), sound_files(client)
print(f'snFindEffects folders parsed: {len(sound_dirs)}')
print(f'current: particle_top={len(cur_p)}/150  assa_res<={len(cur_a)}/1000  snEffect={len(cur_s)}/1300')

for name in sorted(os.listdir(man_dir)):
    if not name.startswith('011-') or not name.endswith('.tsv'):
        continue
    with open(os.path.join(man_dir, name), encoding='utf-8') as fh:
        rows = list(csv.DictReader(fh, delimiter='\t'))
    add_p, add_a, add_s = set(), set(), set()
    for r in rows:
        dest = r['dest_relpath'].replace('\\', '/')
        if not dest.lower().startswith('client/'):
            continue
        rel = dest[len('client/'):].lower()
        parts = rel.split('/')
        if len(parts) == 3 and parts[0] == 'effect' and parts[1] == 'particle':
            add_p.add(parts[2])
        if rel.startswith('image/sinimage/assaeffect/') or rel.startswith('effect/assaeffect/'):
            add_a.add(rel)
        if rel.endswith('.wav') and any(rel.startswith(d) and '/' not in rel[len(d):] for d in sound_dirs):
            add_s.add(rel)
    print(f'{name}: particle_top +{len(add_p - cur_p)} -> {len(cur_p | add_p)}; '
          f'assa_res +{len(add_a - cur_a)} -> {len(cur_a | add_a)}; '
          f'snEffect +{len(add_s - cur_s)} -> {len(cur_s | add_s)}')
