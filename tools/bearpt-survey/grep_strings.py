"""Read-only ASCII/UTF-16LE string grep over a binary (survey helper for Phase 029).

Usage: python -I grep_strings.py <binary> <regex> [min_len]
Prints "offset<TAB>encoding<TAB>string" for every string matching the regex (case-insensitive).
Never writes anything; safe to point at files under refBinaries/ (D023).
"""
import re
import sys


def main() -> int:
    path, pattern = sys.argv[1], sys.argv[2]
    min_len = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    rx = re.compile(pattern, re.IGNORECASE)
    with open(path, "rb") as f:
        data = f.read()
    ascii_rx = re.compile(rb"[\x20-\x7e]{%d,}" % min_len)
    for m in ascii_rx.finditer(data):
        s = m.group().decode("ascii")
        if rx.search(s):
            print(f"{m.start():#010x}\tascii\t{s}")
    wide_rx = re.compile(rb"(?:[\x20-\x7e]\x00){%d,}" % min_len)
    for m in wide_rx.finditer(data):
        s = m.group().decode("utf-16le")
        if rx.search(s):
            print(f"{m.start():#010x}\tutf16\t{s}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
