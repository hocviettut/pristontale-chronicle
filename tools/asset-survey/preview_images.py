"""Write PNG previews of game BMP/TGA files (A8/G8 header scrambling undone) for visual review.

Read-only on the inputs; previews go to build/survey/assets/preview/<tree>/<relpath>.png.
Usage: python -I tools/asset-survey/preview_images.py <project_root> <tree: pt2026|bearpt|client> <relpath> [...]
"""
import io
import os
import sys

from PIL import Image

ROOT = os.path.abspath(sys.argv[1])
TREE = sys.argv[2]
BASE = os.path.join(ROOT, {'pt2026': 'refBinaries/Priston_Tale', 'bearpt': 'refBinaries/BearPT', 'client': 'client'}[TREE])
OUT = os.path.join(ROOT, 'build', 'survey', 'assets', 'preview', TREE)


def plain_bytes(path):
    data = bytearray(open(path, 'rb').read())
    sig = bytes(data[:2])
    if sig in (b'A8', b'G8'):
        n = 14 if sig == b'A8' else 18
        for i in range(min(n, len(data))):
            data[i] = (data[i] - i * i) & 0xFF
        data[0:2] = b'BM' if sig == b'A8' else b'\0\0'
    elif sig == b'C8':
        data[0:2] = b'BM'
    return bytes(data)


for rel in sys.argv[3:]:
    src = os.path.join(BASE, rel)
    raw = plain_bytes(src)
    fmt = 'TGA' if rel.lower().endswith('.tga') else 'BMP'
    img = Image.open(io.BytesIO(raw), formats=[fmt])
    dst = os.path.join(OUT, rel + '.png')
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    img.save(dst)
    print(f'{rel}: {img.size[0]}x{img.size[1]} {img.mode} -> {dst}')
