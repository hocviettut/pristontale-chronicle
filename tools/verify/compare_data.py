"""Cross-check references between data files:
- GameServer/Monster/*.inf, GameServer/NPC/*.npc -> models in char/ (server and client)
- field.cpp (map list) -> Field/ in server and client

Usage: python -I tools/verify/compare_data.py <project_root> <out_json>
"""
import json
import os
import re
import sys

ROOT, OUT = sys.argv[1], sys.argv[2]


def index(base):
    s = set()
    for dp, dn, fn in os.walk(base):
        rel = os.path.relpath(dp, base).replace('\\', '/').lower()
        for f in fn:
            s.add(f.lower() if rel == '.' else rel + '/' + f.lower())
    return s


SV = index(os.path.join(ROOT, 'server'))
CL = index(os.path.join(ROOT, 'client'))

# Model fallbacks: PT loads compiled .inx if present, else .ini; .ase -> .smd/.smb
ALT = {'.ini': ['.ini', '.inx'], '.inx': ['.inx', '.ini'], '.ase': ['.ase', '.smd', '.smb'],
       '.smd': ['.smd', '.ase']}


def exists(path, pool):
    p = path.replace('\\', '/').lower().lstrip('./')
    root, ext = os.path.splitext(p)
    for e in ALT.get(ext, [ext]):
        if root + e in pool:
            return True
    return False


QUOTED = re.compile(rb'"([^"\r\n]+\.(?:ini|inx|ase|smd|smb))"', re.I)
res = {'monster_npc': [], 'maps': []}

for sub in ('Monster', 'NPC'):
    d = os.path.join(ROOT, 'server', 'GameServer', sub)
    for f in sorted(os.listdir(d)):
        if not f.lower().endswith(('.inf', '.npc')):
            continue
        data = open(os.path.join(d, f), 'rb').read()
        for m in QUOTED.finditer(data):
            ref = m.group(1).decode('latin-1')
            res['monster_npc'].append({
                'file': f'server/GameServer/{sub}/{f}', 'reference': ref,
                'server_has': exists(ref, SV), 'client_has': exists(ref, CL)})

# Map list in field.cpp: strings formatted as "folder\\name.ase" after field\ prefix
for side, src in (('client', 'source/SrcGame/src/field.cpp'), ('server', 'source/SrcServer/src/field.cpp')):
    txt = open(os.path.join(ROOT, src), 'r', encoding='latin-1').read()
    pool = CL if side == 'client' else SV
    seen = set()
    for m in re.finditer(r'"([\w\-]+\\\\[\w\-. ]+\.(?:ase|smd))"', txt, re.I):
        ref = 'field/' + m.group(1).replace('\\\\', '/')
        if ref.lower() in seen:
            continue
        seen.add(ref.lower())
        line = txt.count('\n', 0, m.start()) + 1
        res['maps'].append({'side': side, 'reference': ref, 'present': exists(ref, pool),
                            'location': f'{src}:{line}'})

json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

q = res['monster_npc']
print('monster/NPC: references', len(q),
      '| missing on server', sum(not x['server_has'] for x in q),
      '| missing on client', sum(not x['client_has'] for x in q))
for side in ('client', 'server'):
    b = [x for x in res['maps'] if x['side'] == side]
    print(f'maps {side}: {len(b)} files, missing {sum(not x["present"] for x in b)}')
