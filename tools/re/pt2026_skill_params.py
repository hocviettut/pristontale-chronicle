"""Recover named per-level skill parameter tables for the 2026 client.

Inputs (all produced by the other pt2026_* tools, under build/survey/re-2026/pt2026/):
  - decomp/005ADDB0.c : Hex-Rays output of the skill info text builder
  - sskill_info.tsv   : static sSKILL_INFO table (gives each skill's UseMana array VA)
Method:
  1. Every array read in the info builder looks like `dword_B4xxxx[v351 + *(a1+108)]`
     (index = level-1 baked into the symbol, so the real array base is sym+4) or
     `dword_B4xxxx[2*v351 + 2*...]` for [10][2] min/max pairs (base = sym+8, pair array).
  2. The label printed for that row is the closest preceding `off_AFxxxx` pointer
     (a char* to the localized label text); it is dereferenced from the exe.
  3. Arrays are assigned to the skill whose UseMana array is the first one at or after
     the array address (ZeroPT Shared/skills.h declares each skill's arrays, then its
     UseMana); passive skills (no mana) are reported by address range only.
Usage: python -I tools/re/pt2026_skill_params.py <exe> <survey_dir> [group_hex ...]
"""
import os
import re
import struct
import sys

import pefile

REF = re.compile(r"(dword|flt|unk)_([0-9A-F]{6,8})\[(2 \* )?")
LABEL = re.compile(r"off_([0-9A-F]{6,8})(\[0\])?")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    exe, sdir = sys.argv[1], sys.argv[2]
    groups = [int(g, 16) for g in sys.argv[3:]] or [0x10, 0x20, 0x50]
    pe = pefile.PE(exe, fast_load=True)
    base = pe.OPTIONAL_HEADER.ImageBase
    img = pe.get_memory_mapped_image()

    def u32(a):
        return struct.unpack_from("<I", img, a - base)[0]

    def text_at(p):
        raw = img[p - base:p - base + 160].split(b"\x00", 1)[0]
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError:
            return raw.decode("cp949", "replace")

    def label(sym):
        p = u32(sym)
        if base < p < base + len(img):
            return text_at(p).replace("\r", "").strip()
        return "?"

    # skill list (code, name, mana VA)
    skills = []
    with open(os.path.join(sdir, "sskill_info.tsv"), encoding="utf-8") as f:
        for line in f:
            if line.startswith("#") or line.startswith("idx"):
                continue
            c = line.rstrip("\n").split("\t")
            skills.append((int(c[2], 16), c[3], int(c[11], 16), int(c[4])))

    # array refs with labels
    refs = {}
    lines = open(os.path.join(sdir, "decomp", "005ADDB0.c"), encoding="utf-8").read().splitlines()
    for i, ln in enumerate(lines):
        for m in REF.finditer(ln):
            sym = int(m.group(2), 16)
            pair = bool(m.group(3))
            arr = sym + (8 if pair else 4)
            if not (0xB41000 <= arr < 0xB4B000):
                continue
            if pair and (arr - 4) in refs:
                continue  # max element of a min-max pair already recorded
            lab = "?"
            for j in range(i - 1, max(i - 10, -1), -1):
                if "String2" not in lines[j]:
                    continue
                lm = LABEL.findall(lines[j])
                if lm:
                    lab = label(int(lm[-1][0], 16))
                    break
            fmt = re.search(r'"(%[^"]*)"', ln)
            refs.setdefault(arr, (pair, lab, fmt.group(1) if fmt else ""))

    # drop artifacts: `dword_X[v]` reads where v was pre-multiplied by 2 (pair arrays seen
    # through a temp index) show up as unpaired refs 4 or 8 bytes off a real pair array
    pairs = {a for a, (p, _, _) in refs.items() if p}
    for a in [a for a, (p, _, _) in refs.items() if not p]:
        if (a + 4) in pairs or (a - 4) in pairs or (a + 8) in pairs:
            del refs[a]
            if (a + 4) in pairs and refs[a + 4][1] == "?":
                pass
    # Layout rule for the three new classes (verified against the play-code switch in
    # the compiled-in rsSetSkillAttack 0x75C400 / rsSetSkillRangeAttack 0x761240):
    # each active skill's UseMana array comes FIRST and its parameter arrays follow it.
    # (The 8 classic classes use the opposite order: arrays, then UseMana.)
    out = []
    with_mana = sorted([s for s in skills if s[2]], key=lambda s: s[2])
    for g in groups:
        gsk = sorted([s for s in skills if (s[0] >> 24) == g], key=lambda s: s[0])
        for arr in sorted(refs):
            pair, lab, fmt = refs[arr]
            owner = None
            for s in with_mana:
                if s[2] <= arr:
                    owner = s
            if owner is None or (owner[0] >> 24) != g:
                continue
            # if a passive skill (no mana) follows the owner in code order, the array may
            # belong to that passive skill instead
            idx = [s[0] for s in gsk].index(owner[0])
            nxt = gsk[idx + 1] if idx + 1 < len(gsk) else None
            if nxt is not None and nxt[2] == 0:
                owner_txt = "%08X|%08X?" % (owner[0], nxt[0])
            else:
                owner_txt = "%08X" % owner[0]
            n = 20 if pair else 10
            vals = struct.unpack_from("<%di" % n, img, arr - base)
            if pair:
                vtxt = " ".join("%d-%d" % (vals[k], vals[k + 1]) for k in range(0, 20, 2))
            else:
                vtxt = " ".join(str(v) for v in vals)
            out.append((g, arr, owner_txt, owner[1] if owner else "", lab, fmt, vtxt))
    print("group\tarray_va\towner_code\towner_name\tlabel\tfmt\tlv1..lv10")
    for g, arr, oc, on, lab, fmt, v in out:
        print("%02X\t%08X\t%s\t%s\t%s\t%s\t%s" % (g, arr, oc, on, lab, fmt.replace("\\r", ""), v))


if __name__ == "__main__":
    main()
