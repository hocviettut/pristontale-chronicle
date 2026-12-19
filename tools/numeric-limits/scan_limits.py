"""Phase 036 scanner: data values that exceed narrow (16/32-bit) game types.

Read-only. Scans monster (.inf) and item (.txt) definition files in ZeroPT
`server/` and in the read-only references (BearPT, ExMachina), and reports the
largest value per field against the width ZeroPT stores it in.

Usage: python -I tools/numeric-limits/scan_limits.py [--out build/survey/numeric-limits]
"""
import argparse
import csv
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

INT16_MAX = 32767
INT32_MAX = 2147483647

# tag (CP949) -> (field label, ZeroPT storage, limit)
MONSTER_FIELDS = {
    "*생명력": ("monster life", "short Life[2] (smPacket.h:495)", INT16_MAX),
    "*경험치": ("monster exp", "int GetExp (smPacket.h:371)", INT32_MAX),
    "*공격력": ("monster attack", "int Attack_Damage[2] (smPacket.h:477)", INT32_MAX),
    "*방어력": ("monster defense", "int Defence (smPacket.h:482)", INT32_MAX),
    "*흡수력": ("monster absorb", "int Absorption (smPacket.h:484)", INT32_MAX),
    "*명중력": ("monster rating", "int Attack_Rating (smPacket.h:476)", INT32_MAX),
}
ITEM_FIELDS = {
    "*가격": ("item price", "int Price (sinItem.h sITEMINFO)", INT32_MAX),
    "*공격력": ("item damage", "short Damage[2] (sinItem.h sITEMINFO)", INT16_MAX),
    "*생명력추가": ("item life add", "short Life[2] (sinItem.h sITEMINFO)", INT16_MAX),
}

SOURCES = [
    ("zeropt", "server/GameServer/Monster", "monster"),
    ("zeropt", "server/GameServer/OpenItem", "item"),
    ("bearpt", "refBinaries/BearPT/GameServer/Monster", "monster"),
    ("bearpt", "refBinaries/BearPT/GameServer/OpenItem", "item"),
    ("exmachina", "refBinaries/PT-Files-ExMachina/server/GameServer/Monster", "monster"),
    ("exmachina", "refBinaries/PT-Files-ExMachina/server/GameServer/OpenItem", "item"),
]

NUM = re.compile(r"-?\d+")


def scan_file(path, fields):
    try:
        text = open(path, "rb").read().decode("cp949", "replace")
    except OSError:
        return []
    hits = []
    for line in text.splitlines():
        s = line.strip()
        for tag, meta in fields.items():
            if s.startswith(tag) and (len(s) == len(tag) or s[len(tag)] in " \t"):
                nums = [int(n) for n in NUM.findall(s[len(tag):])]
                if nums:
                    hits.append((tag, meta, max(nums)))
    return hits


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "build", "survey", "numeric-limits"))
    ap.add_argument("--exp-thresholds", action="store_true",
                    help="count monsters whose EXP overflows int after x100, x400, x1000 multiplies")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    rows = []
    best = {}
    for ref, rel, kind in SOURCES:
        base = os.path.join(ROOT, rel)
        if not os.path.isdir(base):
            continue
        fields = MONSTER_FIELDS if kind == "monster" else ITEM_FIELDS
        ext = ".inf" if kind == "monster" else ".txt"
        for name in sorted(os.listdir(base)):
            if not name.lower().endswith(ext):
                continue
            for tag, (label, storage, limit), value in scan_file(os.path.join(base, name), fields):
                over = value > limit
                key = (ref, label)
                if key not in best or value > best[key][0]:
                    best[key] = (value, name, storage, limit)
                if over:
                    rows.append((ref, label, name, value, storage, limit))
    with open(os.path.join(args.out, "over-limit.tsv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["ref", "field", "file", "value", "zeropt_storage", "limit"])
        w.writerows(sorted(rows))
    with open(os.path.join(args.out, "max-values.tsv"), "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow(["ref", "field", "max_value", "file", "zeropt_storage", "limit", "over"])
        for (ref, label), (value, name, storage, limit) in sorted(best.items()):
            w.writerow([ref, label, value, name, storage, limit, "YES" if value > limit else ""])
    if args.exp_thresholds:
        exp_vals = {}
        for ref, rel, kind in SOURCES:
            base = os.path.join(ROOT, rel)
            if kind != "monster" or not os.path.isdir(base):
                continue
            for name in os.listdir(base):
                if name.lower().endswith(".inf"):
                    for tag, _meta, value in scan_file(os.path.join(base, name), {"*경험치": MONSTER_FIELDS["*경험치"]}):
                        exp_vals.setdefault(ref, []).append(value)
        for ref, vals in sorted(exp_vals.items()):
            for div in (1000, 400, 100, 1):
                count = sum(v > INT32_MAX // div for v in vals)
                sys.stdout.write(f"{ref:10} monster exp > INT_MAX/{div:<5} ({INT32_MAX // div:>10}): {count} of {len(vals)}\n")
    for (ref, label), (value, name, storage, limit) in sorted(best.items()):
        flag = "OVER" if value > limit else "ok"
        sys.stdout.write(f"{ref:10} {label:16} max={value:>14} ({name}) limit={limit} {flag}\n")
    sys.stdout.write(f"over-limit rows: {len(rows)}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
