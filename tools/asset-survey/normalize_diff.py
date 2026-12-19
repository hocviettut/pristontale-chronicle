"""Re-classify 'different' BMP/TGA rows whose only difference is header scrambling.

ZeroPT loads BMP as plain "BM" or header-scrambled "A8"/"C8" (smTexture.cpp:1798) and TGA as plain or
"G8" (smTexture.cpp:1902). Scrambling adds cnt*cnt (mod 256) to each of the first 14 (BMP) / 18 (TGA)
bytes. Two files that decode to the same bytes look the same in game.

Reads build/survey/assets/diff-<ref>-vs-client.tsv, writes diff-<ref>-vs-client-normalized.tsv with
an extra column `normalized` = same-after-descramble | pixels-differ | n/a, and prints counts.

Usage: python -I tools/asset-survey/normalize_diff.py <project_root> <ref: pt2026|bearpt>
"""
import collections
import hashlib
import os
import sys

ROOT = os.path.abspath(sys.argv[1])
REF = sys.argv[2]
REF_ROOT = {'pt2026': 'refBinaries/Priston_Tale', 'bearpt': 'refBinaries/BearPT'}[REF]
DIR = os.path.join(ROOT, 'build', 'survey', 'assets')


def descrambled_sha(path):
    with open(path, 'rb') as fh:
        data = bytearray(fh.read())
    sig = bytes(data[:2])
    if sig in (b'A8', b'G8'):
        # The loader subtracts cnt*cnt from the header bytes and never re-checks the 2-byte signature,
        # so the signature itself is normalized to the plain form ("BM" for BMP, 00 00 for TGA).
        n = 14 if sig == b'A8' else 18
        for i in range(min(n, len(data))):
            data[i] = (data[i] - i * i) & 0xFF
        data[0:2] = b'BM' if sig == b'A8' else b'\0\0'
    elif sig == b'C8':
        data[0:2] = b'BM'
    return hashlib.sha256(bytes(data)).hexdigest()


src = os.path.join(DIR, f'diff-{REF}-vs-client.tsv')
dst = os.path.join(DIR, f'diff-{REF}-vs-client-normalized.tsv')
counts = collections.Counter()
with open(src, encoding='utf-8') as fin, open(dst, 'w', encoding='utf-8', newline='\n') as fout:
    header = fin.readline().rstrip('\n')
    fout.write(header + '\tnormalized\n')
    for line in fin:
        cols = line.rstrip('\n').split('\t')
        norm = 'n/a'
        if cols[1] == 'different' and cols[0].lower().endswith(('.bmp', '.tga')):
            a = descrambled_sha(os.path.join(ROOT, REF_ROOT, cols[0]))
            b = descrambled_sha(os.path.join(ROOT, 'client', cols[5]))
            norm = 'same-after-descramble' if a == b else 'pixels-differ'
            counts[norm] += 1
        fout.write('\t'.join(cols) + '\t' + norm + '\n')
print(f'{REF}: ' + ', '.join(f'{k}={v}' for k, v in sorted(counts.items())) + f' -> {dst}')
