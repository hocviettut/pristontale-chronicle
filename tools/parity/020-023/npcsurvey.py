"""Shared, read-only parsers for the Phase 020/023 parity survey.

Mirrors the server loader semantics in source/SrcServer/src/fileread.cpp
(smCharDecode, lines 3497-4520) and the fixed-NPC loader in
source/SrcServer/src/Server/OnSever.cpp (LoadCharInfoFixed 6309, OpenNpc 6341).
Never writes anywhere except the output folder given by callers.
"""
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ZERO = ROOT / "server" / "GameServer"
BEAR = ROOT / "refBinaries" / "BearPT" / "GameServer"
CLIENT = ROOT / "client"
BEAR_CLIENT = ROOT / "refBinaries" / "BearPT"
PT2026 = ROOT / "refBinaries" / "Priston_Tale"
OUT = ROOT / "build" / "parity" / "020-023"

LINE = re.compile(rb"^[ \t]*(\*[^\s]+)[ \t]*([^\r\n]*)", re.M)
SPC_RECORD = 504          # sizeof(smTRNAS_PLAYERINFO), FIX_CHAR_MAX = 100 per file
SPC_COUNT = 100

# Tags recognised by the ZeroPT server for NPCs (fileread.cpp 3549-4507).
SERVICE_TAGS = {
    "*스킬수련": "skill-master", "*직업전환": "change-job", "*이벤트매표소": "event-npc",
    "*아이템보관": "warehouse", "*아이템조합": "item-mix", "*아이템제련": "smelting",
    "*아이템제작": "manufacture", "*아이템연금": "alchemy(mix200)", "*아이템에이징": "aging",
    "*믹스처리셋": "mixture-reset", "*모금함": "collect-money", "*꽝이지롱": "wow-event(VN)",
    "*경품추첨": "event-gift", "*클랜기능": "clan", "*경품배달": "gift-express",
    "*윙퀘스트": "wing-quest", "*퀘스트이벤트": "quest-event", "*별포인트적립": "star-point",
    "*기부함": "give-money", "*텔레포트": "teleport", "*블레스캐슬": "bless-castle",
    "*설문조사": "polling", "*동영상제목": "media-title", "*동영상경로": "media-path",
    "*출현간격": "open-interval", "*퀘스트코드": "quest-code", "*이벤트코드": "event-code",
    "*이벤트정보": "event-info", "*이벤트아이템": "event-item",
}
KNOWN_TAGS = set(SERVICE_TAGS) | {
    "*이름", "*J_NAME", "*모양파일", "*대화", "*J_CHAT", "*속성", "*크기", "*소리", "*효과음",
    "*레벨", "*두목", "*계급", "*모델크기", "*화면보정", "*무기판매", "*방어구판매", "*잡화판매",
    "*연결파일", "*이동범위", "*시야", "*예비모델",
}
NONE_TOKEN = "없음".encode("cp949")  # "none" placeholder in shop lists
SHOP_TAGS = {"*무기판매": "weapons", "*방어구판매": "armor", "*잡화판매": "supplies"}


def dec(b):
    return b.decode("cp949", "replace")


def unquote(raw):
    raw = raw.strip()
    if raw.startswith(b'"'):
        return raw[1:].split(b'"', 1)[0]
    return raw.split(b"//", 1)[0].strip()


def parse_npc(path):
    """Follow *연결파일 exactly like smCharDecode and collect every directive."""
    rec = {"file": path.name, "path": path, "tags": [], "chats": [], "label_chats": [],
           "shops": {"weapons": [], "armor": [], "supplies": []}, "services": [],
           "issues": [], "link": "", "link_ok": None}
    data = path.read_bytes()
    if data.startswith(b"\xef\xbb\xbf"):
        rec["issues"].append("utf8-bom")
    seen_link = False
    current = data
    while True:
        next_file = None
        for m in LINE.finditer(current):
            tag_b, val = m.group(1), m.group(2)
            try:
                tag = tag_b.decode("cp949")
            except UnicodeDecodeError:
                rec["issues"].append("undecodable-tag:" + tag_b.hex())
                continue
            utag = tag.upper()
            rec["tags"].append(tag)
            if tag == "*이름":
                rec["base_name"] = dec(unquote(val))
            elif utag in ("*J_NAME", "*E_NAME"):
                rec.setdefault("label_name", dec(unquote(val)))
                rec["label_tag"] = utag
            elif tag == "*모양파일":
                rec["model"] = dec(unquote(val)).replace("\\", "/")
            elif tag == "*대화":
                rec["chats"].append(dec(unquote(val)))
            elif utag in ("*J_CHAT", "*E_CHAT"):
                rec["label_chats"].append(dec(unquote(val)))
            elif tag == "*계급":
                rec["rank"] = dec(val.split(b"//")[0]).split()[0] if val.split() else "?"
            elif tag == "*레벨":
                rec["level"] = dec(val).split()[0] if val.split() else ""
            elif tag == "*속성":
                rec["attr"] = dec(unquote(val))
            elif tag in SHOP_TAGS:
                rec["shops"][SHOP_TAGS[tag]] += [dec(w).upper() for w in val.split(b"//")[0].split()
                                                  if w != NONE_TOKEN]
            elif tag in SERVICE_TAGS:
                arg = " ".join(dec(val.split(b"//")[0]).split())
                rec["services"].append(SERVICE_TAGS[tag] + ("=" + arg if arg else ""))
            elif tag == "*연결파일" and not seen_link:
                seen_link = True
                link = dec(unquote(val)).replace("\\", "/")
                rec["link"] = link
                target = find_ci(path.parent, link)
                rec["link_ok"] = bool(target)
                if target:
                    next_file = target
                else:
                    rec["issues"].append("missing-link:" + link)
                break
            elif tag not in KNOWN_TAGS and utag not in ("*NAME",):
                rec["issues"].append("ignored-tag:" + tag)
        if next_file is None:
            break
        current = next_file.read_bytes()
    for k, v in rec["shops"].items():
        if len(v) > 32:
            rec["issues"].append(f"shop-{k}-over-32:{len(v)}")
    return rec


def find_ci(base, rel):
    """Case-insensitive lookup (Windows semantics) relative to base."""
    cur = base
    for part in [p for p in rel.split("/") if p]:
        if not cur.is_dir():
            return None
        hit = [c for c in cur.iterdir() if c.name.casefold() == part.casefold()]
        if not hit:
            return None
        cur = hit[0]
    return cur


def find_model(base, rel):
    """The client loads the compiled .inx when data names an .ini/.ase model."""
    hit = find_ci(base, rel)
    if hit is None and "." in rel:
        hit = find_ci(base, rel.rsplit(".", 1)[0] + ".inx")
    return hit


def load_npcs(root):
    return {p.name.casefold(): parse_npc(p) for p in sorted((root / "NPC").iterdir())
            if p.is_file() and p.suffix.casefold() == ".npc"}


def load_spc(root):
    """Return [(map, slot, npcfile_casefold, raw_path, spc_name, x, y, z)]."""
    rows = []
    for spc in sorted((root / "Field").glob("*.spc"), key=lambda p: p.name.casefold()):
        data = spc.read_bytes()
        for i in range(min(SPC_COUNT, len(data) // SPC_RECORD)):
            r = data[i * SPC_RECORD:(i + 1) * SPC_RECORD]
            code = struct.unpack_from("<i", r, 4)[0]
            if not code:
                continue
            name = dec(r[8:40].split(b"\0")[0]).strip()
            model2 = dec(r[104:164].split(b"\0")[0]).replace("\\", "/")
            x, y, z = (v >> 8 for v in struct.unpack_from("<3i", r, 476))
            rows.append((spc.name, i, model2.rsplit("/", 1)[-1].casefold(), model2, name, x, y, z))
    return rows


def item_codes():
    """Codes the server can sell: LastCategory strings in source/Shared/items.h."""
    data = (ROOT / "source" / "Shared" / "items.h").read_bytes()
    return {m.decode().upper() for m in re.findall(rb'^\s*\{[^"\n]*"[^"\n]*"\s*,\s*"([A-Za-z]{2}\d{3})"', data, re.M)}


def openitem_codes(root):
    codes = set()
    for p in (root / "OpenItem").glob("*.txt"):
        m = re.search(rb"^[ \t]*\*\xc4\xda\xb5\xe5[ \t]+\"?([A-Za-z]{2}\d{3})", p.read_bytes(), re.M)  # *코드
        if m:
            codes.add(m.group(1).decode().upper())
    return codes


def write_tsv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\t".join(header) + "\n")
        for r in rows:
            f.write("\t".join(str(c).replace("\t", " ").replace("\n", " ") for c in r) + "\n")
