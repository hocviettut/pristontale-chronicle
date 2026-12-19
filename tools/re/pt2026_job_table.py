"""Dump the JobDataBase table (ZeroPT fileread.h JOB_DATA_CODE, 44-byte records:
szName*, szName2*, JobBitCode, JobCode, Brood, Sight, Life/Mana/StaminaFunction,
short DamageFunction[3]) from a copy of the 2026 game.exe.

Usage: python -I tools/re/pt2026_job_table.py <exe> <start_va> [count]
"""
import struct
import sys

import pefile


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    exe, va = sys.argv[1], int(sys.argv[2], 16)
    count = int(sys.argv[3]) if len(sys.argv) > 3 else 80
    pe = pefile.PE(exe, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    img = pe.get_memory_mapped_image()

    def s(p):
        if not (base < p < base + len(img)):
            return "" if p == 0 else "?%08X" % p
        raw = img[p - base:p - base + 64].split(b"\x00", 1)[0]
        for enc in ("utf-8", "cp949"):
            try:
                return raw.decode(enc)
            except UnicodeDecodeError:
                pass
        return raw.decode("latin-1")

    print("idx\tva\tname\tname2\tjob_bit\tjob_code\tbrood\tsight\tlife\tmana\tstamina\tdmg")
    for i in range(count):
        a = va + i * 44
        n1, n2, bit, code, brood, sight, lf, mf, sf = struct.unpack_from("<9I", img, a - base)
        d = struct.unpack_from("<3h", img, a - base + 36)
        if n1 == 0 and bit == 0:
            print("%d\t%08X\t<end>" % (i, a))
            break
        print("%d\t%08X\t%s\t%s\t%08X\t%d\t%d\t%d\t%d\t%d\t%d\t%d,%d,%d" % (
            i, a, s(n1), s(n2), bit, code, brood, sight, lf, mf, sf, *d))


if __name__ == "__main__":
    main()
