"""Parse the static sSKILL table (528-byte entries, ZeroPT sinSkill.h layout) out of a
copy of the official 2026 game.exe (or BearPT game.exe) and print it as TSV.

Usage: python -I tools/re/pt2026_skill_table.py <exe> <table_va> [max_entries]
Only reads the file; run it on re/work/ copies.
"""
import struct
import sys

import pefile


def cstr(b, enc="cp949"):
    b = b.split(b"\x00", 1)[0]
    try:
        return b.decode("utf-8") if any(c > 0x7F for c in b) and _is_utf8(b) else b.decode(enc, "replace")
    except Exception:
        return b.decode("latin-1")


def _is_utf8(b):
    try:
        b.decode("utf-8")
        return True
    except UnicodeDecodeError:
        return False


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    exe, va = sys.argv[1], int(sys.argv[2], 16)
    maxn = int(sys.argv[3]) if len(sys.argv) > 3 else 400
    pe = pefile.PE(exe, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    data = pe.get_memory_mapped_image()
    print("idx\tva\tcode\tgroup\tjob\tnum\tkr_name\tbutton\ticon\tinfo_name\treq_lvl\tstamina\tmastery\tusecode\tmana_ptr")
    blank = 0
    for i in range(maxn):
        off = va - base + i * 528
        e = data[off:off + 528]
        if len(e) < 528:
            break
        name = cstr(e[0:32])
        code = struct.unpack_from("<I", e, 32)[0]
        button = cstr(e[36:68])
        icon = cstr(e[68:100])
        info = e[228:528]
        iname = cstr(info[0:64])
        req, st0, st1, m0, m1 = struct.unpack_from("<5i", info, 216)
        func, icode, usecode, mana, num = struct.unpack_from("<5I", info, 280)
        if code == 0 and not name:
            blank += 1
            if blank > 3:
                break
            continue
        blank = 0
        print("%d\t%08X\t%08X\t%02X\t%X\t%X\t%s\t%s\t%s\t%s\t%d\t%d,%d\t%d,%d\t%08X\t%08X" % (
            i, va + i * 528, code, code >> 24, (code >> 16) & 0xFF, code & 0xFFFF,
            name, button, icon, iname, req, st0, st1, m0, m1, usecode, mana))


if __name__ == "__main__":
    main()
