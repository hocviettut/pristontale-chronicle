"""Phase 021/022 parity survey: monsters, spawns, drops, items, names (read-only).

Compares the installed ZeroPT server catalogs (`server/GameServer`, converted to English in
Phase 012) with the patched BearPT reference (`refBinaries/BearPT/GameServer`, K035) and the
shared item table (`source/Shared/items.h`). Writes TSV reports under `build/parity/021-022/`
and prints a JSON summary. Never writes outside `build/parity/021-022/`.

Usage:
    python -I tools/parity/021-022/survey.py
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ZERO = ROOT / "server" / "GameServer"
BEAR_ROOT = ROOT / "refBinaries" / "BearPT"
BEAR = BEAR_ROOT / "GameServer"
PT26 = ROOT / "refBinaries" / "Priston_Tale"
CLIENT = ROOT / "client"
OUT = ROOT / "build" / "parity" / "021-022"
ITEMS_H = ROOT / "source" / "Shared" / "items.h"
SINITEM_H = ROOT / "source" / "SrcGame" / "src" / "sinbaram" / "sinItem.h"
BEAR_CODES = BEAR_ROOT / "server-dotnet" / "item_codes.txt"
PATCH_LIST = ROOT / "build" / "parity" / "bearpt-patch-files.tsv"
VI_ITEMS = CLIENT / "vi" / "items.tsv"
VI_NAMES = CLIENT / "vi" / "names.tsv"

CHR_MONSTER_MAX = 400   # source/SrcServer/src/Server/OnSever.cpp:565
FALLITEM_MAX = 200      # source/Shared/smPacket.h:341
LINE_CODES_MAX = 32     # source/SrcServer/src/fileread.cpp:3511 dwItemCode[32]
MAX_ITEM = 2036         # source/SrcServer/src/sinbaram/sinItem.h:8


def k(s: str) -> str:
    """Korean tag in CP949 bytes."""
    return s.encode("cp949").decode("latin1")


def parse(data: bytes) -> dict[str, list[str]]:
    """Return tag -> list of raw values (latin1-decoded CP949). '**' spec lines use key '**tag'."""
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    out: dict[str, list[str]] = defaultdict(list)
    for line in data.decode("latin1").splitlines():
        s = line.strip()
        if not s.startswith("*"):
            continue
        spec = s.startswith("**")
        body = s[2:] if spec else s[1:]
        m = re.match(r"(\S+)\s*(.*)$", body)
        if not m:
            continue
        tag, val = m.group(1), m.group(2).split("//", 1)[0].strip()
        out[("**" if spec else "*") + tag].append(val)
    return out


def q(v: str) -> str:
    v = v.strip()
    if v.startswith('"'):
        return v[1:].split('"', 1)[0]
    return v.split()[0] if v.split() else ""


def kr(v: str) -> str:
    return v.encode("latin1").decode("cp949", "replace")


def one(rec, tag) -> str:
    vals = rec.get(tag) or [""]
    return vals[-1]


def name_from_link(folder: Path, link: str, tags: tuple[str, ...]) -> tuple[str, str]:
    if not link:
        return "", "no-link"
    p = folder / link.replace("\\", "/")
    if not p.exists():
        cands = [c for c in (folder / "name").glob("*") if c.name.lower() == Path(link.replace("\\", "/")).name.lower()]
        if not cands:
            return "", "missing-link"
        p = cands[0]
    rec = parse(p.read_bytes())
    low = {key.lower(): vals for key, vals in rec.items()}  # fileread.cpp:2576 uses lstrcmpi
    for t in tags:
        if low.get(t.lower()):
            return q(low[t.lower()][-1]), "ok"
    return "", "missing-tag"


# ---------------------------------------------------------------- items.h
def load_items_h():
    sin = {m.group(1): int(m.group(2), 16) for m in re.finditer(
        r"^\s*#define\s+(sin\w+)\s+(0x[0-9A-Fa-f]+)", SINITEM_H.read_bytes().decode("latin1"), re.M)}
    rows = {}
    dup = []
    pat = re.compile(r'^\s*\{\s*(sin\w+)\s*\|\s*(sin\w+|0x[0-9A-Fa-f]+)\s*,\s*"([^"]*)"\s*,\s*"([^"]*)"', re.M)
    text = ITEMS_H.read_bytes().decode("latin1")
    for m in pat.finditer(text):
        a, b, label, code = m.groups()
        hi = sin.get(a)
        lo = int(b, 16) if b.startswith("0x") else sin.get(b)
        if hi is None or lo is None:
            continue
        code = code.upper()
        line = text.count("\n", 0, m.start()) + 1
        if code in rows:
            dup.append((code, rows[code][2], line))
            continue
        rows[code] = (hi | lo, label.encode("latin1").decode("cp949", "replace"), line)
    return rows, dup


def load_bear_codes():
    rows = {}
    for line in BEAR_CODES.read_text("latin1").splitlines():
        if line.startswith("#") or not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) >= 3 and parts[2].strip():
            rows[parts[2].strip().upper()] = int(parts[1], 16)
    return rows


# ---------------------------------------------------------------- monsters
def load_monsters(root: Path, name_tag: str):
    folder = root / "Monster"
    recs = []
    for p in sorted(folder.iterdir(), key=lambda x: x.name.lower()):
        if not p.is_file() or p.suffix.lower() != ".inf":
            continue
        r = parse(p.read_bytes())
        link = q(one(r, "*" + k("연결파일")))
        disp, link_state = name_from_link(folder, link, ("*" + name_tag, "*J_NAME", "*E_NAME"))
        drops = []
        for v in r.get("*" + k("아이템"), []):
            toks = v.split()
            if not toks:
                continue
            drops.append((toks[0], toks[1:]))
        plus = [v.split() for v in r.get("*" + k("추가아이템"), [])]
        recs.append(dict(
            file=p.name, base=kr(q(one(r, "*" + k("이름")))), internal=q(one(r, "*Name")),
            model=q(one(r, "*" + k("모양파일"))).replace("\\", "/").lower(),
            level=one(r, "*" + k("레벨")).split()[0] if one(r, "*" + k("레벨")).split() else "",
            life=one(r, "*" + k("생명력")), attack=" ".join(one(r, "*" + k("공격력")).split()),
            defense=one(r, "*" + k("방어력")), absorb=one(r, "*" + k("흡수율")),
            exp=one(r, "*" + k("경험치")).split()[0] if one(r, "*" + k("경험치")).split() else "",
            dropcount=one(r, "*" + k("아이템카운터")), drops=drops, plus=plus,
            event=one(r, "*" + k("이벤트코드")), link=link, display=disp, link_state=link_state,
            raw=r))
    return recs


def category(rec) -> str:
    f = rec["file"].lower()
    b = rec["internal"].lower()
    if f.startswith("test") or "test" in f:
        return "test"
    if "sod" in f or b.startswith("sod_"):
        return "sod"
    if re.match(r"s\d+_", f) or (rec["base"].startswith(" ") and rec["base"].endswith(" ")):
        return "padded"  # BearPT S<level>_*.inf: space-padded names, the classic SOD/crystal variant convention
    if "cristal" in f or "crystal" in f or "cristal" in b:
        return "crystal"
    if "boss" in f or f.startswith("b_") or f.startswith("s1") or "fury" in f:
        return "boss"
    if "santa" in f or "event" in f or "pumpkin" in f or "_h_" in f or f.startswith("_"):
        return "event"
    return "regular"


def drop_tokens(rec):
    for pct, toks in rec["drops"]:
        if not toks:
            continue
        t0 = kr(toks[0])
        if t0 in ("없음", "돈"):
            continue
        for t in toks:
            yield t.upper()
    for row in rec["plus"]:
        if len(row) > 1:
            yield row[1].upper()


def fall_entries(rec, codes: set[str]):
    total = 0
    worst_line = 0
    for pct, toks in rec["drops"]:
        if not toks:
            continue
        t0 = kr(toks[0])
        if t0 in ("없음", "돈"):
            total += 1
            continue
        n = sum(1 for t in toks if t.upper() in codes)
        worst_line = max(worst_line, n)
        total += n
    return total, worst_line


def load_spawns(root: Path):
    res = {}
    for p in sorted((root / "Field").glob("*.spm"), key=lambda x: x.name.lower()):
        r = parse(p.read_bytes())
        actors = []
        for tag in ("*" + k("출연자"), "*" + k("출연자두목")):
            for v in r.get(tag, []):
                names = re.findall(r'"([^"]+)"', v)
                if not names:
                    continue
                if tag.endswith(k("출연자")) and not tag.endswith(k("두목")):
                    actors.append(("actor", kr(names[0]), v))
                else:
                    actors.append(("boss", kr(names[0]), v))
                    for n in names[1:]:
                        actors.append(("boss-escort", kr(n), v))
        res[p.name.lower()] = (p.name, actors, one(r, "*" + k("최대동시출현수")))
    return res


# ---------------------------------------------------------------- items
def load_openitems(root: Path, name_tag: str):
    folder = root / "OpenItem"
    recs = []
    for p in sorted(folder.iterdir(), key=lambda x: x.name.lower()):
        if not p.is_file() or p.suffix.lower() != ".txt":
            continue
        r = parse(p.read_bytes())
        link = q(one(r, "*" + k("연결파일")))
        disp, link_state = name_from_link(folder, link, ("*" + name_tag, "*J_NAME", "*E_NAME"))
        if not disp:
            low = {key.lower(): vals for key, vals in r.items()}
            disp = q((low.get("*j_name") or low.get("*e_name") or [""])[-1])
            link_state = link_state + "+inline" if disp else link_state
        specs = [kr(x) for x in r.get("**" + k("특화"), []) + r.get("**" + k("특화랜덤"), [])]
        recs.append(dict(
            file=p.name, code=q(one(r, "*" + k("코드"))).upper(), unique=one(r, "*" + k("유니크")).split()[0] if one(r, "*" + k("유니크")).split() else "0",
            internal=q(one(r, "*Name")), level=one(r, "*" + k("레벨")).strip(),
            price=one(r, "*" + k("가격")).strip(), weight=one(r, "*" + k("무게")).strip(),
            attack=" ".join(one(r, "*" + k("공격력")).split()), defense=" ".join(one(r, "*" + k("방어력")).split()),
            spec=" ".join(specs), link=link, display=disp, link_state=link_state, raw=r))
    return recs


SKIP_ITEM = {"*" + k("이름"), "*Name", "*" + k("연결파일"), "*J_NAME", "*E_NAME"}


def mech_diff(a, b):
    ra, rb = a["raw"], b["raw"]
    keys = (set(ra) | set(rb)) - SKIP_ITEM
    out = []
    for key in sorted(keys):
        va = [" ".join(x.split()) for x in ra.get(key, []) if x.strip()]
        vb = [" ".join(x.split()) for x in rb.get(key, []) if x.strip()]
        if va != vb:
            out.append(kr(key))
    return out


def icon_paths(root: Path) -> dict[str, list[str]]:
    res = defaultdict(list)
    base = root / "image" / "Sinimage" / "Items"
    if not base.exists():
        return res
    for p in base.rglob("*"):
        if p.is_file() and p.suffix.lower() == ".bmp" and p.name.lower().startswith("it"):
            res[p.stem[2:].upper()].append(str(p.relative_to(root)).replace("\\", "/"))
    return res


_FILES: dict[Path, set[str]] = {}


def has_file(root: Path, rel: str) -> bool:
    """Case-insensitive existence check of a client-relative path (index built once per root)."""
    if root not in _FILES:
        idx = set()
        for sub in ("char", "image", "Effect"):
            base = root / sub
            if base.exists():
                for p in base.rglob("*"):
                    if p.is_file():
                        idx.add(str(p.relative_to(root)).replace("\\", "/").lower())
        _FILES[root] = idx
    return rel.replace("\\", "/").lower() in _FILES[root]


def model_state(model: str) -> str:
    """Return a 3-letter Z/B/P mask: model .ini present in ZeroPT client, BearPT, 2026 client."""
    if not model:
        return "---"
    inx = re.sub(r"\.ini$", ".inx", model, flags=re.I)  # clients ship the compiled .inx
    return "".join(t if (has_file(r, model) or has_file(r, inx)) else "-"
                   for t, r in (("Z", CLIENT), ("B", BEAR_ROOT), ("P", PT26)))


def write_tsv(name, header, rows):
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / name).open("w", encoding="utf-8", newline="") as f:
        f.write("\t".join(header) + "\n")
        for r in rows:
            f.write("\t".join(str(x).replace("\t", " ") for x in r) + "\n")


def main() -> int:
    for p in (ZERO, BEAR, ITEMS_H, BEAR_CODES):
        if not p.exists():
            print(f"missing input: {p}", file=sys.stderr)
            return 2
    summary: dict = {}
    zcodes, zdup = load_items_h()
    bcodes = load_bear_codes()
    zset, bset = set(zcodes), set(bcodes)
    # 2026 client sItem[] extracted by scan-exe-codes.py (run it first)
    pcodes: dict[str, tuple[int, str]] = {}
    exe_tsv = OUT / "exe-item-table.tsv"
    if exe_tsv.exists():
        for line in exe_tsv.read_text("utf-8").splitlines()[1:]:
            c = line.split("\t")
            if len(c) > 2 and c[1]:
                pcodes[c[0]] = (int(c[1], 16), c[2])
    else:
        print("note: run scan-exe-codes.py first for 2026 columns", file=sys.stderr)
    pset = set(pcodes)

    # ---------- item table (items.h vs BearPT server.exe sItem[] vs 2026 client sItem[])
    rows = []
    for code in sorted(zset | bset | pset):
        zh = zcodes.get(code, (None,))[0]
        bh = bcodes.get(code)
        ph = pcodes.get(code, (None,))[0]
        present = "".join(x for x, h in (("Z", zh), ("B", bh), ("P", ph)) if h is not None)
        hexes = {h for h in (zh, bh, ph) if h is not None}
        st = present + ("-hexconflict" if len(hexes) > 1 else "")
        rows.append([code, st, f"0x{zh:08X}" if zh is not None else "", f"0x{bh:08X}" if bh is not None else "",
                     f"0x{ph:08X}" if ph is not None else "", zcodes.get(code, (0, "", ""))[1],
                     pcodes.get(code, (0, ""))[1], zcodes.get(code, (0, "", ""))[2]])
    write_tsv("item-table.tsv", ["code", "presence", "zero_hex", "bear_hex", "pt2026_hex", "zero_label",
                                 "pt2026_internal_name", "items_h_line"], rows)
    summary["item_table"] = dict(Counter(r[1] for r in rows))
    summary["item_table"]["zero_rows"] = len(zcodes)
    summary["item_table"]["bear_rows"] = len(bcodes)
    summary["item_table"]["pt2026_rows"] = len(pcodes)
    summary["item_table"]["zero_duplicate_codes"] = len(zdup)
    by_prefix = defaultdict(Counter)
    for r in rows:
        by_prefix[r[0][:2]][r[1]] += 1
    summary["item_table_by_prefix"] = {p: dict(c) for p, c in sorted(by_prefix.items()) if set(c) != {"ZBP"}}

    # ---------- reverse check: the hex CODE is the saved/wire identity, so one hex must mean one code
    by_hex: dict[int, dict[str, str]] = defaultdict(dict)
    for tag, src in (("zero", {c: v[0] for c, v in zcodes.items()}), ("bear", bcodes),
                     ("pt2026", {c: v[0] for c, v in pcodes.items()})):
        for c, h in src.items():
            by_hex[h][tag] = c
    rows = []
    for h, m in sorted(by_hex.items()):
        if len(set(m.values())) > 1:
            rows.append([f"0x{h:08X}", m.get("zero", ""), m.get("bear", ""), m.get("pt2026", ""),
                         pcodes.get(m.get("pt2026", ""), (0, ""))[1]])
    write_tsv("hex-reuse.tsv", ["hex", "zero_code", "bear_code", "pt2026_code", "pt2026_internal_name"], rows)
    summary["hex_reuse_rows"] = len(rows)
    summary["hex_reuse_examples"] = [" ".join(r[:4]) for r in rows[:30]]

    # ---------- OpenItem definitions
    zi = load_openitems(ZERO, "J_NAME")
    bi = load_openitems(BEAR, "E_NAME")
    bidx = defaultdict(list)
    for r in bi:
        bidx[(r["code"], r["unique"])].append(r)
    bfile = {r["file"].lower(): r for r in bi}
    taken = set()
    rows = []
    zicons, bicons, picons = icon_paths(CLIENT), icon_paths(BEAR_ROOT), icon_paths(PT26)
    vi_codes, vi_names = set(), set()
    if VI_ITEMS.exists():
        for line in VI_ITEMS.read_text("utf-8").splitlines():
            if line.startswith("#") or "\t" not in line:
                continue
            hx, en, *_ = line.split("\t")
            if hx.strip() and int(hx, 16):
                vi_codes.add(int(hx, 16))
            vi_names.add(en)
    for z in zi:
        y = bfile.get(z["file"].lower())
        if y and (y["code"], y["unique"]) == (z["code"], z["unique"]) and y["file"] not in taken:
            rule = "file+code"
        else:
            cands = [c for c in bidx.get((z["code"], z["unique"]), []) if c["file"] not in taken]
            y = cands[0] if len(cands) == 1 else None
            rule = "code+unique" if y else ""
        if y:
            taken.add(y["file"])
        diff = mech_diff(z, y) if y else []
        st = "zero-only" if not y else ("different" if diff else "same")
        hx = zcodes.get(z["code"], (None,))[0]
        vi = "code" if hx in vi_codes else "name" if z["display"] in vi_names else "MISSING"
        rows.append([st, z["file"], y["file"] if y else "", rule, z["code"], z["unique"], z["display"],
                     y["display"] if y else "", z["level"], y["level"] if y else "", z["price"], y["price"] if y else "",
                     z["spec"], y["spec"] if y else "", "yes" if z["code"] in zset else "NO",
                     vi, z["link_state"], "yes" if z["code"] in pset else "NO",
                     "yes" if z["code"] in picons else "no", " ".join(diff)])
    for y in bi:
        if y["file"] in taken:
            continue
        rows.append(["bear-only", "", y["file"], "", y["code"], y["unique"], "", y["display"], "", y["level"], "", y["price"],
                     "", y["spec"], "yes" if y["code"] in zset else "NO", "", y["link_state"],
                     "yes" if y["code"] in pset else "NO", "yes" if y["code"] in picons else "no", ""])
    write_tsv("openitem.tsv", ["status", "zero_file", "bear_file", "match", "code", "unique", "zero_name", "bear_name",
                               "zero_level", "bear_level", "zero_price", "bear_price", "zero_spec", "bear_spec",
                               "code_in_items_h", "vi_name", "link_state", "code_in_pt2026_exe", "pt2026_icon",
                               "changed_fields"], rows)
    summary["openitem_bear_only_in_2026"] = dict(Counter((r[4][:2], r[17]).__str__() for r in rows if r[0] == "bear-only"))
    summary["openitem_zero_not_in_2026"] = sorted({r[4] for r in rows if r[0] != "bear-only" and r[17] == "NO"})
    summary["openitem"] = dict(Counter(r[0] for r in rows))
    summary["openitem"]["zero_defs"] = len(zi)
    summary["openitem"]["bear_defs"] = len(bi)
    summary["openitem"]["zero_not_in_items_h"] = sum(1 for r in rows if r[0] != "bear-only" and r[14] == "NO")
    summary["openitem"]["bear_only_not_in_items_h"] = sum(1 for r in rows if r[0] == "bear-only" and r[14] == "NO")
    summary["openitem"]["zero_vi_missing"] = sum(1 for r in rows if r[0] != "bear-only" and r[15] == "MISSING")
    bo = Counter(r[4][:2] for r in rows if r[0] == "bear-only")
    summary["openitem_bear_only_by_prefix"] = dict(sorted(bo.items()))
    zo = Counter(r[4][:2] for r in rows if r[0] == "zero-only")
    summary["openitem_zero_only_by_prefix"] = dict(sorted(zo.items()))
    fld = Counter(f for r in rows if r[0] == "different" for f in r[19].split())
    summary["openitem_changed_fields_top"] = dict(fld.most_common(15))
    spec = Counter(r[13].split()[0] if r[13] else "-" for r in rows if r[13])
    summary["bear_spec_classes"] = dict(spec)

    # ---------- new-class weapon families (dependency for Phase 016)
    nc = []
    for pref in ("WD", "WV", "WN"):
        defs = [r for r in bi if r["code"].startswith(pref)]
        classes = Counter((r["spec"].split()[0] if r["spec"].split() else "-") for r in defs)
        icons_b = sum(1 for r in defs if r["code"] in bicons)
        icons_p = sum(1 for r in defs if r["code"] in picons)
        p26 = sorted(c for c in pset if c.startswith(pref))
        nc.append([pref, len(defs), " ".join(f"{a}:{b}" for a, b in classes.items()),
                   sum(1 for r in defs if r["code"] in zset), sum(1 for r in defs if r["code"] in bset), icons_b, icons_p,
                   len(p26), f"0x{pcodes[p26[0]][0] & 0xFFFF0000:08X}" if p26 else "",
                   sum(1 for r in defs if r["code"] in pset), " ".join(c for c in p26 if c not in {r['code'] for r in defs})])
    write_tsv("new-class-items.tsv", ["prefix", "bear_defs", "spec_classes", "in_items_h", "in_bear_server_table",
                                      "bear_icons", "pt2026_icons", "pt2026_exe_codes", "pt2026_group_hex",
                                      "bear_defs_in_pt2026", "pt2026_codes_without_bear_def"], nc)
    summary["new_class_items"] = {r[0]: dict(defs=r[1], specs=r[2], in_items_h=r[3], in_bear_table=r[4], bear_icons=r[5],
                                             pt2026_icons=r[6], pt2026_exe_codes=r[7], pt2026_group=r[8],
                                             bear_defs_in_pt2026=r[9], pt2026_only=r[10]) for r in nc}

    # ---------- BearPT patch records (OpenItem/Tables/Dungeon)
    prow = []
    if PATCH_LIST.exists():
        for line in PATCH_LIST.read_text("utf-8", "replace").splitlines():
            parts = line.split("\t")
            if len(parts) < 2 or not parts[1].startswith("GameServer/") or not Path(parts[1]).suffix:
                continue
            rel = parts[1]
            zp = ZERO / rel[len("GameServer/"):]
            bp = BEAR / rel[len("GameServer/"):]
            code = Path(rel).stem.upper()
            zexists = zp.exists() or any(c.name.lower() == zp.name.lower() for c in zp.parent.glob("*")) if zp.parent.exists() else False
            same = ""
            if zp.exists() and bp.exists():
                same = "identical" if zp.read_bytes() == bp.read_bytes() else "differs"
            prow.append([parts[0], rel, "yes" if zexists else "no", same,
                         "yes" if code in zset else "no", f"0x{bcodes[code]:08X}" if code in bcodes else "",
                         f"0x{pcodes[code][0]:08X}" if code in pcodes else "", pcodes.get(code, (0, ""))[1],
                         "yes" if code in zicons else "no", "yes" if code in bicons else "no", "yes" if code in picons else "no"])
    write_tsv("patch-records.tsv", ["patch", "path", "in_zero", "content", "code_in_items_h", "bear_hex",
                                    "pt2026_hex", "pt2026_internal_name", "zero_icon", "bear_icon", "pt2026_icon"], prow)
    summary["patch_records_hex_conflict_with_2026"] = sorted(r[1] for r in prow if r[5] and r[6] and r[5] != r[6])
    summary["patch_records"] = dict(Counter((r[1].split("/")[1], r[2], r[4]) .__str__() for r in prow))

    # ---------- monsters
    zs, bs = load_spawns(ZERO), load_spawns(BEAR)
    zspawn, bspawn = defaultdict(set), defaultdict(set)
    for idx, src in ((zspawn, zs), (bspawn, bs)):
        for key, (_, actors, _) in src.items():
            for _, a, _ in actors:
                idx[a].add(key.replace(".ase.spm", ""))
    zm = load_monsters(ZERO, "J_NAME")
    bm = load_monsters(BEAR, "E_NAME")
    zbase = defaultdict(list)
    for r in zm:
        zbase[r["base"]].append(r)
    bbase = defaultdict(list)
    for r in bm:
        bbase[r["base"]].append(r)
    summary["monsters"] = dict(zero=len(zm), bear=len(bm), cap=CHR_MONSTER_MAX,
                               zero_dup_base=sum(1 for v in zbase.values() if len(v) > 1),
                               bear_dup_base=sum(1 for v in bbase.values() if len(v) > 1))
    rows = []
    paired_b = set()
    for z in zm:
        cands = bbase.get(z["base"], [])
        pick = None
        if len(cands) == 1:
            pick, rule = cands[0], "base"
        elif cands:
            same_lvl = [c for c in cands if c["model"] == z["model"] and c["level"] == z["level"]]
            same_mod = [c for c in cands if c["model"] == z["model"]]
            if len(same_lvl) == 1:
                pick, rule = same_lvl[0], "base+model+level"
            elif len(same_mod) == 1:
                pick, rule = same_mod[0], "base+model"
            else:
                rule = f"ambiguous:{len(cands)}"
        else:
            rule = ""
        if pick:
            paired_b.add(pick["file"])
        diffs = []
        if pick:
            for f in ("level", "life", "attack", "defense", "absorb", "exp", "dropcount", "model"):
                if " ".join(z[f].split()) != " ".join(pick[f].split()):
                    diffs.append(f)
            zd = sorted(set(drop_tokens(z)))
            bd = sorted(set(drop_tokens(pick)))
            if zd != bd:
                diffs.append("drops")
        ratio = ""
        if pick and z["exp"].isdigit() and pick["exp"].isdigit() and int(pick["exp"]):
            ratio = f"{int(z['exp']) / int(pick['exp']):.2f}"
        unresolved = sorted({t for t in drop_tokens(z) if t not in zset})
        total, worst = fall_entries(z, zset)
        status = "zero-only" if not pick else ("different" if diffs else "same")
        if rule.startswith("ambiguous"):
            status = "ambiguous"
        # '*아이템 카운터 1' (space) is parsed as a drop line, so FallItemMax stays 0 (fileread.cpp:3533/4141)
        counter_ok = "BROKEN" if any(p == k("카운터") for p, _ in z["drops"]) else ""
        rows.append([status, category(z), z["file"], pick["file"] if pick else "", rule, z["base"], z["internal"], z["display"],
                     pick["display"] if pick else "", z["level"], pick["level"] if pick else "", z["exp"],
                     pick["exp"] if pick else "", ratio, total, worst, " ".join(unresolved), z["link_state"],
                     model_state(z["model"]), counter_ok, " ".join(sorted(zspawn.get(z["base"], ()))),
                     " ".join(sorted(bspawn.get(z["base"], ()))), " ".join(diffs)])
    for b in bm:
        if b["file"] in paired_b:
            continue
        unresolved = sorted({t for t in drop_tokens(b) if t not in zset})
        total, worst = fall_entries(b, zset | set(t for t in drop_tokens(b)))
        rows.append(["bear-only", category(b), "", b["file"], "", b["base"], b["internal"], "", b["display"], "", b["level"],
                     "", b["exp"], "", total, worst, " ".join(unresolved), b["link_state"], model_state(b["model"]), "", "",
                     " ".join(sorted(bspawn.get(b["base"], ()))), ""])
    write_tsv("monsters.tsv", ["status", "category", "zero_file", "bear_file", "match", "base_kr", "internal", "zero_name",
                               "bear_name", "zero_level", "bear_level", "zero_exp", "bear_exp", "exp_ratio",
                               "fall_entries", "max_codes_per_line", "drop_codes_missing_in_items_h", "link_state",
                               "model_zero_bear_2026", "drop_counter", "zero_spawn_maps", "bear_spawn_maps",
                               "changed_fields"], rows)
    summary["zero_monsters_not_in_any_spm"] = sum(1 for r in rows if r[0] != "bear-only" and not r[20])
    summary["bear_only_monsters_in_bear_spm"] = sum(1 for r in rows if r[0] == "bear-only" and r[21])
    summary["monster_model_presence"] = dict(Counter(f"{r[0]}:{r[18]}" for r in rows))
    summary["zero_broken_drop_counter"] = [r[2] for r in rows if r[19] == "BROKEN"]
    summary["monster_rows"] = {f"{s}/{c}": n for (s, c), n in sorted(Counter((r[0], r[1]) for r in rows).items())}
    summary["monster_diff_fields"] = dict(Counter(f for r in rows if r[0] == "different" for f in r[22].split()))
    ratios = [float(r[13]) for r in rows if r[13]]
    if ratios:
        ratios.sort()
        summary["exp_ratio_zero_over_bear"] = dict(n=len(ratios), min=ratios[0], median=ratios[len(ratios) // 2], max=ratios[-1],
                                                    eq1=sum(1 for x in ratios if abs(x - 1) < 0.005))
    summary["zero_fall_over_cap"] = [r[2] for r in rows if r[0] != "bear-only" and int(r[14]) > FALLITEM_MAX]
    summary["zero_line_over_32"] = [r[2] for r in rows if r[0] != "bear-only" and int(r[15]) > LINE_CODES_MAX]
    summary["bear_fall_over_cap"] = [r[3] for r in rows if r[0] == "bear-only" and int(r[14]) > FALLITEM_MAX]
    summary["bear_line_over_32"] = [r[3] for r in rows if r[0] == "bear-only" and int(r[15]) > LINE_CODES_MAX]
    summary["zero_unresolved_drop_monsters"] = sum(1 for r in rows if r[0] != "bear-only" and r[16])
    um = Counter(t for r in rows if r[0] != "bear-only" for t in r[16].split())
    summary["zero_unresolved_drop_codes"] = dict(um.most_common(40))
    bum = Counter(t[:2] for r in rows if r[0] in ("different", "same") for t in drop_tokens(next(b for b in bm if b["file"] == r[3])) if t not in zset)
    summary["bear_paired_drop_codes_missing_in_zero_by_prefix"] = dict(bum.most_common())
    dups = [[base, " ".join(x["file"] for x in v)] for base, v in sorted(zbase.items()) if len(v) > 1]
    write_tsv("monster-duplicate-base.tsv", ["base_kr", "zero_files"], dups)

    # ---------- spawns
    pass  # spawns loaded in the monster section
    rows = []
    unresolved_z = Counter()
    unresolved_b = Counter()
    for key in sorted(set(zs) | set(bs)):
        za = {a[1] for a in zs.get(key, ("", [], ""))[1]}
        ba = {a[1] for a in bs.get(key, ("", [], ""))[1]}
        for a in za:
            if a not in zbase:
                unresolved_z[a] += 1
        for a in ba:
            if a not in bbase:
                unresolved_b[a] += 1
        st = "both" if key in zs and key in bs else "zero-only" if key in zs else "bear-only"
        rows.append([st, key, zs.get(key, ("", [], ""))[2], bs.get(key, ("", [], ""))[2], len(za), len(ba),
                     len(za & ba), " ".join(sorted(za - ba)), " ".join(sorted(ba - za)),
                     " ".join(sorted(a for a in za if a not in zbase)),
                     " ".join(sorted(a for a in ba - za if a not in zbase))])
    write_tsv("spawns.tsv", ["status", "spm", "zero_max", "bear_max", "zero_actors", "bear_actors", "shared",
                             "zero_only_actors", "bear_only_actors", "zero_unresolved", "bear_actors_missing_in_zero_catalog"], rows)
    summary["spawns"] = dict(Counter(r[0] for r in rows))
    summary["spawns"]["same_actor_set"] = sum(1 for r in rows if r[0] == "both" and not r[7] and not r[8])
    summary["spawns"]["zero_unresolved_actor_names"] = len(unresolved_z)
    summary["spawns"]["bear_unresolved_actor_names"] = len(unresolved_b)
    summary["spawns"]["bear_actor_names_missing_in_zero"] = len({a for r in rows for a in r[10].split()})
    summary["spawns"]["zero_unresolved_list"] = sorted(unresolved_z)

    # ---------- VI names coverage for monsters
    vi_names_m = set()
    if VI_NAMES.exists():
        for line in VI_NAMES.read_text("utf-8").splitlines():
            if not line.startswith("#") and "\t" in line:
                vi_names_m.add(line.split("\t")[0])
    summary["monster_vi_missing"] = sorted({r["display"] for r in zm if r["display"] and r["display"] not in vi_names_m})

    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), "utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
