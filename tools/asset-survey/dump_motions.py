"""Dump the decoded motion table of a player motion-link .inx (e.g. char/tmABCD/M6Bip.inx).

Decodes MotionKeyWordDecode (fileread.cpp:5672) frames and prints State, Start/End frame, Repeat,
KeyCode, job bit mask, item-code list and skill-code list per motion. With two files it prints a
side-by-side comparison keyed by (State, SkillCodeList, frames).

Usage:
    python -I tools/asset-survey/dump_motions.py <inx> [<inx_b>] [--rel char\\tmABCD\\M6Bip.inx]
--rel gives the game-relative path used for the keyword (default: derived from 'char/tmABCD/<name>').
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_models as cm  # noqa: E402

STATE_NAMES = {0x40: 'STAND', 0x50: 'WALK', 0x60: 'RUN', 0x80: 'FALLDOWN', 0x100: 'ATTACK',
               0x110: 'DAMAGE', 0x120: 'DEAD', 0x130: 'SOMETIME', 0x140: 'EAT', 0x150: 'SKILL',
               0x170: 'FALLSTAND', 0x180: 'FALLDAMAGE', 0x200: 'RESTART', 0x210: 'WARP', 0x220: 'YAHOO',
               0x230: 'HAMMER', 0x400: 'TAUNT'}


def decode(path, rel):
    buf = bytearray(open(path, 'rb').read())
    code = cm.speed_sum(rel)
    count = struct.unpack_from('<I', buf, cm.OFF_MOTIONCOUNT)[0]
    out = []
    for i in range(min(count, cm.MOTION_INFO_MAX)):
        o = cm.OFF_MOTIONINFO + i * cm.SIZEOF_MOTIONINFO
        state, kw1, st, kw2, en = struct.unpack_from('<IIIII', buf, o)
        if i >= cm.CHRMOTION_EXT:
            if kw1 or st:
                st = ((st & 0xff) << 24) | (st & 0x00ff0000) | ((kw1 & 0x00ff0000) >> 8) | (kw1 & 0xff)
            if kw2 or en:
                en = ((kw2 & 0x00ff0000) << 8) | ((kw2 & 0xff) << 16) | ((en & 0x00ff0000) >> 8) | (en & 0xff)
        item_cnt = struct.unpack_from('<i', buf, o + 36)[0]
        items = bytes(buf[o + 40:o + 40 + max(0, min(item_cnt, 104))])
        job_bits = struct.unpack_from('<I', buf, o + 144)[0]
        skills = bytes(buf[o + 148:o + 156]).rstrip(b'\0')
        repeat = struct.unpack_from('<I', buf, o + 160)[0]
        key = buf[o + 164]
        out.append({'i': i, 'state': state, 'start': st, 'end': en, 'items': items.hex(),
                    'job': job_bits, 'skills': skills.hex(), 'repeat': repeat, 'key': key})
    return count, out


def rel_for(path, override):
    if override:
        return override
    return 'char\\tmABCD\\' + os.path.basename(path)


def fmt(m):
    s = STATE_NAMES.get(m['state'], hex(m['state']))
    return f"{s:9} {m['start']:>6}-{m['end']:<6} job={m['job']:#010x} skills={m['skills'] or '-'} items={len(m['items']) // 2}"


args = [a for a in sys.argv[1:] if not a.startswith('--')]
rel = None
if '--rel' in sys.argv:
    rel = sys.argv[sys.argv.index('--rel') + 1]
    args = [a for a in args if a != rel]
a_cnt, a = decode(args[0], rel_for(args[0], rel))
if len(args) == 1:
    print(f'{args[0]}: {a_cnt} motions')
    for m in a:
        print(f"{m['i']:3} {fmt(m)}")
else:
    b_cnt, b = decode(args[1], rel_for(args[1], rel))
    print(f'A {args[0]}: {a_cnt} motions; B {args[1]}: {b_cnt} motions')
    K = lambda m: (m['state'], m['skills'], m['start'], m['end'], m['items'], m['job'])
    ka = {K(m) for m in a}
    kb = {K(m) for m in b}
    print(f'common (state,skills,frames,items,job): {len(ka & kb)}; only A: {len(ka - kb)}; only B: {len(kb - ka)}')
    for m in b:
        if K(m) not in ka:
            print(f"  only B {m['i']:3} {fmt(m)}")
    for m in a:
        if K(m) not in kb:
            print(f"  only A {m['i']:3} {fmt(m)}")
