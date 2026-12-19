"""Phase 020 NPC parity survey (read-only).

Usage: python -I tools/parity/020-023/survey-020.py
Writes TSV reports to build/parity/020-023/ and prints a summary.
Replaces the crashing Phase 012 catalog check for NPC records: the
ZeroPT label lookup now reads both *J_NAME and *E_NAME.
"""
import sys
from collections import Counter, defaultdict

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import npcsurvey as S  # noqa: E402


def placements(rows):
    out = defaultdict(list)
    for mp, slot, key, raw, name, x, y, z in rows:
        out[key].append(f"{mp.split('.')[0]}#{slot}({x},{z})")
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    zero, bear = S.load_npcs(S.ZERO), S.load_npcs(S.BEAR)
    zspc, bspc = S.load_spc(S.ZERO), S.load_spc(S.BEAR)
    zplace, bplace = placements(zspc), placements(bspc)
    codes = S.item_codes()
    zitems = S.openitem_codes(S.ZERO)

    # 1. Per-record catalog.
    rows = []
    for side, cat, place, client_root in (("zero", zero, zplace, S.CLIENT), ("bear", bear, bplace, S.BEAR_CLIENT)):
        for key, r in cat.items():
            model = r.get("model", "")
            model_ok = bool(model) and S.find_model(client_root, model) is not None
            in_2026 = bool(model) and S.find_model(S.PT2026, model) is not None
            issues = list(r["issues"])
            if model and not model_ok:
                issues.append("model-missing-in-client")
            if not model:
                issues.append("no-model")
            if side == "zero":
                for k, lst in r["shops"].items():
                    bad = [c for c in lst if c not in codes]
                    if bad:
                        issues.append(f"shop-{k}-unknown-codes:{','.join(bad)}")
                    nodef = [c for c in lst if c in codes and c not in zitems]
                    if nodef:
                        issues.append(f"shop-{k}-no-openitem:{','.join(nodef)}")
            rows.append([side, r["file"], ";".join(place.get(key, [])) or "-", r.get("rank", ""),
                         r.get("base_name", ""), r.get("label_name", ""), model, int(model_ok), int(in_2026),
                         r.get("level", ""), r.get("attr", ""), ";".join(r["services"]),
                         len(r["shops"]["weapons"]), len(r["shops"]["armor"]), len(r["shops"]["supplies"]),
                         len(r["label_chats"]), len(r["chats"]), r["link"], ";".join(issues)])
    hdr = ["side", "file", "placements", "rank", "base_name", "label_name", "model", "model_in_client",
           "model_in_2026", "level", "attr", "services", "n_weapons", "n_armor", "n_supplies",
           "n_label_chats", "n_base_chats", "link", "issues"]
    S.write_tsv(S.OUT / "020-npc-records.tsv", hdr, rows)

    # 2. Placements.
    prow = [["zero"] + list(r) + [int(r[2] in zero)] for r in zspc] + \
           [["bear"] + list(r) + [int(r[2] in bear)] for r in bspc]
    S.write_tsv(S.OUT / "020-npc-placements.tsv",
                ["side", "map", "slot", "npc_key", "spc_path", "spc_name", "x", "y", "z", "file_exists"], prow)

    # 3. Paired differences (by filename, as the server resolves the .spc path).
    diff = []
    for key in sorted(set(zero) | set(bear)):
        z, b = zero.get(key), bear.get(key)
        if not z or not b:
            diff.append([key, "zero-only" if z else "bear-only", ";".join((zplace if z else bplace).get(key, [])) or "-",
                         (z or b).get("rank", ""), (z or b).get("label_name", ""), "", "", ""])
            continue
        fields = []
        for f in ("rank", "model", "level", "attr", "label_name"):
            zv, bv = (z.get(f, "") or "").casefold(), (b.get(f, "") or "").casefold()
            if zv != bv:
                fields.append(f"{f}:{z.get(f, '')}|{b.get(f, '')}")
        if sorted(z["services"]) != sorted(b["services"]):
            fields.append(f"services:{','.join(z['services'])}|{','.join(b['services'])}")
        shop = []
        for k in ("weapons", "armor", "supplies"):
            zs, bs = set(z["shops"][k]), set(b["shops"][k])
            if zs != bs:
                shop.append(f"{k}:-{','.join(sorted(bs - zs))}/+{','.join(sorted(zs - bs))}")
        zp, bp = ";".join(zplace.get(key, [])) or "-", ";".join(bplace.get(key, [])) or "-"
        diff.append([key, "paired" if fields or shop else "same", zp + " | " + bp, z.get("rank", "") + "|" + b.get("rank", ""),
                     z.get("label_name", "") + " | " + b.get("label_name", ""), " ; ".join(fields), " ; ".join(shop),
                     f"{len(z['label_chats'])}|{len(b['label_chats'])}"])
    S.write_tsv(S.OUT / "020-npc-pairs.tsv",
                ["npc_key", "status", "placements(zero|bear)", "rank(zero|bear)", "label(zero|bear)",
                 "field_diffs", "shop_diffs(-missing_in_zero/+extra_in_zero)", "label_chats(zero|bear)"], diff)

    # 4. Rank map for placed NPCs (HaCheckQuestNpc 1014-1022, level quests 1001-1013).
    rank = []
    for side, cat, place in (("zero", zero, zplace), ("bear", bear, bplace)):
        for key, r in cat.items():
            if r.get("rank"):
                rank.append([side, r.get("rank"), r["file"], r.get("label_name", ""), ";".join(place.get(key, [])) or "UNPLACED"])
    rank.sort(key=lambda x: (x[1], x[0], x[2]))
    S.write_tsv(S.OUT / "020-npc-ranks.tsv", ["side", "rank", "file", "label", "placements"], rank)

    # Summary.
    st = Counter(d[1] for d in diff)
    print("NPC files: zero", len(zero), "bear", len(bear))
    print("spc slots: zero", len(zspc), "bear", len(bspc))
    print("pairing:", dict(st))
    print("zero placed NPC files:", len({r[2] for r in zspc}), "missing files referenced by spc:",
          sorted({r[3] for r in zspc if r[2] not in zero}))
    print("bear spc files missing:", sorted({r[3] for r in bspc if r[2] not in bear}))
    print("zero unplaced NPC files:", sorted(k for k in zero if k not in zplace))
    issues = [(r[1], r[-1]) for r in rows if r[0] == "zero" and r[-1]]
    print("zero issues:", len(issues))
    for f, i in issues:
        print("  ", f, i)
    print("outputs in", S.OUT)


if __name__ == "__main__":
    main()
