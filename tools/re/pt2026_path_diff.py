"""Compare asset paths referenced by the 2026 game.exe (strings.tsv from
pt2026_dump_strings.py) with string literals in the ZeroPT client source, and print
directories / files that only the 2026 client references.

Usage: python -I tools/re/pt2026_path_diff.py <strings.tsv> <source/SrcGame/src> <out.tsv>
"""
import os
import re
import sys
from collections import defaultdict

EXT = re.compile(r"\.(bmp|tga|png|dds|smd|smb|ase|part|wav|ogg|inx|ini|lua|txt|msg|sin|dat|jpg|ani|sod|inf|bin|efx)$", re.I)
LIT = re.compile(r'"((?:[^"\\]|\\.)*)"')


def norm(p):
    p = p.replace("\\\\", "\\").replace("/", "\\").lower()
    p = re.sub(r"^\.\\", "", p)
    p = p.replace("game\\audio\\", "wav\\")  # ZeroPT moved wav/ to game/Audio/ (K016)
    return p


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    tsv, src, out = sys.argv[1:4]
    pt = {}
    with open(tsv, encoding="utf-8") as f:
        next(f)
        for line in f:
            c = line.rstrip("\n").split("\t")
            if len(c) < 6:
                continue
            t = c[5]
            if EXT.search(t) or "\\" in t:
                pt[norm(t)] = (c[0], c[3])
    zero = set()
    for root, _, files in os.walk(src):
        for fn in files:
            if not fn.lower().endswith((".cpp", ".h")):
                continue
            try:
                text = open(os.path.join(root, fn), encoding="cp1252", errors="replace").read()
            except OSError:
                continue
            for m in LIT.finditer(text):
                s = m.group(1)
                if EXT.search(s) or "\\\\" in s:
                    zero.add(norm(s))
    zero_dirs = {os.path.dirname(z) for z in zero}
    only = defaultdict(list)
    for p, (va, funcs) in sorted(pt.items()):
        if p in zero:
            continue
        d = os.path.dirname(p)
        only[d].append((p, va, funcs))
    with open(out, "w", encoding="utf-8") as f:
        f.write("dir\tdir_in_zeropt\tcount\texample_va\texample_funcs\texamples\n")
        for d in sorted(only, key=lambda k: -len(only[k])):
            items = only[d]
            f.write("%s\t%s\t%d\t%s\t%s\t%s\n" % (d, "yes" if d in zero_dirs else "NO", len(items), items[0][1],
                                                  items[0][2], " | ".join(os.path.basename(i[0]) for i in items[:6])))
    print("2026 paths: %d, ZeroPT literals: %d, 2026-only dirs: %d (new dirs: %d)" % (
        len(pt), len(zero), len(only), sum(1 for d in only if d not in zero_dirs)))


if __name__ == "__main__":
    main()
