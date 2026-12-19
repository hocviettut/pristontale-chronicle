"""Dump a table of fixed-size records whose fields are string pointers or integers
from a copy of the 2026 game.exe. Each 4-byte field is printed as its string when it
points into the image at a printable string, otherwise as hex.

Usage: python -I tools/re/pt2026_ptr_table.py <exe> <start_va> <record_size> <count>
"""
import struct
import sys

import pefile


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    exe, va, rsz, count = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3]), int(sys.argv[4])
    pe = pefile.PE(exe, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    img = pe.get_memory_mapped_image()

    def field(v):
        if base + 0x43E000 <= v < base + len(img):
            raw = img[v - base:v - base + 96].split(b"\x00", 1)[0]
            if raw and all(c >= 0x20 or c in (9,) for c in raw):
                for enc in ("utf-8", "cp949"):
                    try:
                        return '"%s"' % raw.decode(enc)
                    except UnicodeDecodeError:
                        pass
        return "%X" % v

    for i in range(count):
        a = va + i * rsz
        vals = struct.unpack_from("<%dI" % (rsz // 4), img, a - base)
        print("%d\t%08X\t%s" % (i, a, "\t".join(field(v) for v in vals)))


if __name__ == "__main__":
    main()
