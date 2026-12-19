#!/usr/bin/env python3
# Compare rebuilt DLL export table (dumpbin /exports output) against re/dump/<Name>/exports.json.
# Prints: missing (in original, missing in rebuilt), extra, and mismatched ordinals.
# Usage: python tools/re/compare_exports.py <dumpbin_exports.txt> <exports.json>
# Exit code: 0 on exact match, 1 on any mismatch (build script reports without aborting).
import json
import re
import sys


def parse_dumpbin(path):
    # Lines like: "    ordinal hint RVA      name" e.g. "          1    0 00001005 CharLog = ..."
    exports = {}
    line_re = re.compile(r"^\s+(\d+)\s+[0-9A-Fa-f]+\s+[0-9A-Fa-f]{8}\s+(\S+)")
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = line_re.match(line)
            if m:
                exports[m.group(2)] = int(m.group(1))
    return exports


def main():
    if len(sys.argv) != 3:
        print(__doc__ or "python compare_exports.py <dumpbin.txt> <exports.json>")
        return 2
    rebuilt = parse_dumpbin(sys.argv[1])
    with open(sys.argv[2], encoding="utf-8") as f:
        orig = {e["name"]: e["ordinal"] for e in json.load(f)}

    missing = sorted(n for n in orig if n not in rebuilt)
    extra = sorted(n for n in rebuilt if n not in orig)
    bad_ord = sorted((n, orig[n], rebuilt[n]) for n in orig if n in rebuilt and orig[n] != rebuilt[n])

    print("Original: %d exports, rebuilt: %d exports" % (len(orig), len(rebuilt)))
    print("Missing (%d): %s" % (len(missing), ", ".join(missing) if missing else "-"))
    print("Extra   (%d): %s" % (len(extra), ", ".join(extra) if extra else "-"))
    print("Ordinal mismatch (%d):" % len(bad_ord))
    for n, o_orig, o_rebuilt in bad_ord:
        print("  %-28s orig %3d  rebuilt %3d" % (n, o_orig, o_rebuilt))
    return 0 if not (missing or extra or bad_ord) else 1


if __name__ == "__main__":
    sys.exit(main())
