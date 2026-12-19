"""Heuristic scan of .text in a game.exe copy for classic Priston Tale packet codes
(smTRANSCODE style 0x4847xxxx / 0x4848xxxx / 0x5032xxxx / 0x5047xxxx / 0x5048xxxx) used as
32-bit immediates, preceded by a typical opcode byte (mov r32/m32 imm, cmp, push).
Prints distinct values with occurrence counts.

Usage: python -I tools/re/pt2026_opcode_scan.py <exe> [<exe2>]
"""
import struct
import sys
from collections import Counter

import pefile

PREFIX_HI = {0x4847, 0x4848, 0x5032, 0x5047, 0x5048}
OPC = {0x68, 0x3D, 0xB8, 0xB9, 0xBA, 0xBB, 0xBE, 0xBF, 0xC7, 0x81}


def scan(path):
    pe = pefile.PE(path, fast_load=True)
    text = next(s for s in pe.sections if s.Name.rstrip(b"\x00") == b".text")
    data = text.get_data()
    c = Counter()
    for i in range(1, len(data) - 4):
        v = struct.unpack_from("<I", data, i)[0]
        if (v >> 16) in PREFIX_HI and (v & 0xFFFF) < 0x400:
            b = data[i - 1]
            b2 = data[i - 2] if i >= 2 else 0
            b3 = data[i - 3] if i >= 3 else 0
            if b in OPC or b2 in (0xC7, 0x81) or b3 in (0xC7, 0x81):
                c[v] += 1
    return c


def main():
    a = scan(sys.argv[1])
    b = scan(sys.argv[2]) if len(sys.argv) > 2 else Counter()
    print("value\tcount_a\tcount_b")
    for v in sorted(set(a) | set(b)):
        print("%08X\t%d\t%d" % (v, a[v], b[v]))


if __name__ == "__main__":
    main()
