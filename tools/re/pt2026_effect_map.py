"""Map particle script names (Effect\\Particle\\Script\\<name>.part) referenced by the
2026 game.exe to the functions that start them by bare name, and list the sound files
of the three new classes. Input: strings.tsv from pt2026_dump_strings.py.

Usage: python -I tools/re/pt2026_effect_map.py <strings.tsv> <name_regex>
"""
import re
import sys


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    tsv, pat = sys.argv[1], re.compile(sys.argv[2], re.I)
    rows = []
    with open(tsv, encoding="utf-8") as f:
        next(f)
        for line in f:
            c = line.rstrip("\n").split("\t")
            if len(c) >= 6:
                rows.append(c)
    scripts = {}
    for c in rows:
        m = re.match(r"(?i)effect\\particle\\script\\(.+)\.part$", c[5])
        if m:
            scripts[m.group(1).lower()] = c[0]
    print("name\tpart_va\tstarter_funcs")
    for c in rows:
        t = c[5]
        if "\\" in t or not pat.search(t):
            continue
        if t.lower() in scripts:
            print("%s\t%s\t%s" % (t, scripts[t.lower()], c[3]))
    print()
    print("sound_va\tfuncs\tpath")
    for c in rows:
        if c[5].lower().startswith("wav\\") and pat.search(c[5]):
            print("%s\t%s\t%s" % (c[0], c[3], c[5]))


if __name__ == "__main__":
    main()
