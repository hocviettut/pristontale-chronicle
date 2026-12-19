"""Render the new-class skill rows (from sskill_table.tsv + sskill_info.tsv) as Markdown
tables for .planning/phases/016-new-classes/016-RESEARCH-RE.md.

Usage: python -I tools/re/pt2026_md_tables.py <survey_dir> <out.md>
"""
import os
import sys

CLASSES = [(0x10, "Assassin"), (0x20, "Martial"), (0x50, "Shaman")]
USE = {0x01000000: "R", 0x02000000: "L", 0x03000000: "R+L", 0x04000000: "passive"}


def main():
    sdir, out = sys.argv[1], sys.argv[2]
    kr = {}
    with open(os.path.join(sdir, "sskill_table.tsv"), encoding="utf-8") as f:
        next(f)
        for line in f:
            c = line.rstrip("\n").split("\t")
            kr[int(c[2], 16)] = (c[6].strip(), c[7].strip(), c[8].strip())
    rows = []
    with open(os.path.join(sdir, "sskill_info.tsv"), encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or line.startswith("idx"):
                continue
            c = line.rstrip("\n").split("\t")
            rows.append(c)
    with open(out, "w", encoding="utf-8") as f:
        for g, name in CLASSES:
            f.write("\n#### %s skills (group `0x%02X`)\n\n" % (name, g))
            f.write("| Code | Play | Lv | VI name (2026) | KR name | Button file | Use | SP (base,+/lv?) | Mastery | Elem | MP lv1..lv10 | Info VA |\n")
            f.write("|---|---|---|---|---|---|---|---|---|---|---|---|\n")
            for c in rows:
                code = int(c[2], 16)
                if code >> 24 != g:
                    continue
                tier = {0x01: 1, 0x02: 2, 0x04: 3, 0x08: 4, 0x10: 5}[(code >> 16) & 0xFF]
                slot = code & 0xF
                play = "0x%X%X" % (tier, 0x9 + slot)
                k = kr.get(code, ("", "", ""))
                use = USE.get(int(c[10], 16), c[10])
                mana = c[12] if c[12] else "-"
                f.write("| `%08X` | `%s` | %s | %s | %s | `%s` | %s | %s | %s | %s | %s | `%s` |\n" % (
                    code, play, c[4], c[3].strip(), k[0], k[1], use, c[5], c[6], c[7].split(",")[0],
                    mana.replace(",", " "), c[1]))


if __name__ == "__main__":
    main()
