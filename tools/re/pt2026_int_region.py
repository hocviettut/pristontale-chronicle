"""Print a .data region of a copy of the 2026 game.exe as rows of 10 int32 values,
to recover per-level skill parameter arrays (ZeroPT Shared/skills.h layout: int X[10]
or int X[10][2]).

Usage: python -I tools/re/pt2026_int_region.py <exe> <start_va> <end_va>
"""
import struct
import sys

import pefile


def main():
    exe, a, b = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3], 16)
    pe = pefile.PE(exe, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    img = pe.get_memory_mapped_image()
    va = a
    while va < b:
        vals = struct.unpack_from("<10i", img, va - base)
        print("%08X  %s" % (va, " ".join("%d" % v for v in vals)))
        va += 40


if __name__ == "__main__":
    main()
