"""Parse the static sSKILL_INFO table (300-byte entries, ZeroPT sinSkill.h layout) from a
copy of the official 2026 game.exe and print TSV: code, name, description, required
level, stamina, mastery, element, weapon codes, function pointer, use code and the
10-level mana array the UseMana pointer refers to.

Usage: python -I tools/re/pt2026_skill_info.py <exe> <any_entry_va>
The script walks backwards and forwards from the given entry while CODE looks valid.
"""
import struct
import sys

import pefile

VALID_GROUPS = {0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x10, 0x11, 0x20, 0x50}


def text(b):
    b = b.split(b"\x00", 1)[0]
    for enc in ("utf-8", "cp949"):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass
    return b.decode("latin-1")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    exe, va = sys.argv[1], int(sys.argv[2], 16)
    pe = pefile.PE(exe, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    img = pe.get_memory_mapped_image()

    def u32(a):
        return struct.unpack_from("<I", img, a - base)[0]

    def valid(a):
        try:
            c = u32(a + 284)
        except struct.error:
            return False
        return (c >> 24) in VALID_GROUPS

    start = va
    while valid(start - 300):
        start -= 300
    print("# table_start=%08X" % start)
    print("idx\tva\tcode\tname\treq_lvl\tstamina\tmastery\telement\tweapons\tfunc\tusecode\tmana_ptr\tmana[10]\tskillnum\tdoc")
    i = 0
    a = start
    while valid(a):
        e = img[a - base:a - base + 300]
        name = text(e[0:64])
        doc = text(e[64:214]).replace("\t", " ").replace("\r", "").replace("\n", " | ")
        req, s0, s1, m0, m1, el0, el1, el2 = struct.unpack_from("<8i", e, 216)
        weapons = struct.unpack_from("<8I", e, 248)
        func, code, usecode, mana, num = struct.unpack_from("<5I", e, 280)
        mana_vals = ""
        if base < mana < base + len(img):
            mana_vals = ",".join(str(v) for v in struct.unpack_from("<10i", img, mana - base))
        print("%d\t%08X\t%08X\t%s\t%d\t%d,%d\t%d,%d\t%d,%d,%d\t%s\t%08X\t%08X\t%08X\t%s\t%d\t%s" % (
            i, a, code, name, req, s0, s1, m0, m1, el0, el1, el2,
            ",".join("%08X" % w for w in weapons if w), func, usecode, mana, mana_vals, num, doc))
        i += 1
        a += 300


if __name__ == "__main__":
    main()
