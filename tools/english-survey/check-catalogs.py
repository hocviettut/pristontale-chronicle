"""Compare server definitions by identity and build a display-only English index."""
import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "build/phase012/catalogs"
ZERO = ROOT / "server/GameServer"
BEAR = ROOT / "refBinaries/BearPT/GameServer"
KINDS = {"NPC": ("020", "*.npc"), "Monster": ("021", "*.inf"), "OpenItem": ("022", "*.txt")}
FIELD = re.compile(rb'^[ \t]*\*([^\s*]+)[ \t]*([^\r\n]*)', re.M)
LINK = "연결파일"


def require(ok, info):
    if not ok:
        raise ValueError(info)


def fields(data):
    result = defaultdict(list)
    if data.startswith(b"\xef\xbb\xbf"):
        result["bom"].append(b"utf8")
        data = data[3:]
    for key, value in FIELD.findall(data):
        key = key.decode("cp949", "replace").lower()
        value = value.strip().split(b"//", 1)[0].strip()
        result[key].append(value)
        if key == LINK:
            break
    return result


def first(record, key):
    value = record.get(key, [b""])[-1]
    if value.startswith(b'"'):
        return value[1:].split(b'"', 1)[0]
    return value.split(None, 1)[0] if value else b""


def text(value):
    try:
        decoded = value.decode("utf-8")
    except UnicodeError:
        decoded = value.decode("cp1252", "replace")
    return " ".join(decoded.split())


def load(root, kind):
    folder = root / kind
    labels = {f.name.casefold(): fields(f.read_bytes()) for f in (folder / "name").iterdir() if f.is_file()}
    records = []
    for path in sorted(folder.glob(KINDS[kind][1]), key=lambda p: p.name.casefold()):
        raw = fields(path.read_bytes())
        link = text(first(raw, LINK)).replace("\\", "/").casefold()
        key = link[5:] if link.startswith("name/") else ""
        label = labels.get(key, {})
        name = first(label, "j_name" if root == ZERO else "e_name")
        code = text(first(raw, "코드")).upper()
        variant = text(first(raw, "유니크")) or "0"
        model = text(first(raw, "모양파일")).replace("\\", "/").lower()
        ident = code + ":" + variant if kind == "OpenItem" else path.name.casefold()
        records.append(dict(file=path.name, ident=ident, internal=text(first(raw, "name")),
                            base=first(raw, "이름"), model=model, name=text(name), link=link,
                            level=text(first(raw, "레벨")), raw=raw, label=label))
    return records, labels


def groups(records, key):
    result = defaultdict(list)
    for r in records:
        result[r[key]].append(r)
    return result


def pair(kind, left, right):
    """Return one-to-one candidates. Never break a tie by file order."""
    if kind == "Monster":
        rules = [("model+base+name", ("model", "base", "internal")),
                 ("model+base", ("model", "base")),
                 ("model+name+level", ("model", "internal", "level")),
                 ("model+name", ("model", "internal"))]
    elif kind == "OpenItem":
        rules = [("code+variant+file", ("ident", "file")), ("code+variant", ("ident",))]
    else:
        rules = [("path", ("file",))]
    taken = set()
    matches = {}
    for rule, keys in rules:
        def index(records):
            result = defaultdict(list)
            for row in records:
                values = tuple(row[k].lower() for k in keys)
                if all(values):
                    result[values].append(row)
            return result

        a, b = index(left), index(right)
        for key in a.keys() & b.keys():
            if len(a[key]) != 1 or len(b[key]) != 1:
                continue
            x, y = a[key][0], b[key][0]
            if x["file"] not in matches and y["file"] not in taken:
                matches[x["file"]] = (y, rule)
                taken.add(y["file"])
    require(len(taken) == len(matches), "Duplicate match")
    return matches, taken


SKIP = {"이름", "name", LINK, "j_name", "e_name", "j_chat", "e_chat", "대화"}
TAGS = dict(zip(
    "레벨 모양파일 형상 파일 속성 무기판매 방어구판매 잡화판매 경험치 생명력 공격력 명중력 방어력 무게 가격 내구력 코드 유니크 아이템 아이템카운터".split(),
    "level model shape file type weapons armor supplies xp life damage accuracy defense weight price durability code variant drops drop-count".split()))


def mechanics(row):
    return {key: [b" ".join(v.split()) for v in values] for key, values in row["raw"].items()
            if key not in SKIP}


def changes(x, y):
    a, b = mechanics(x), mechanics(y)
    return sorted(TAGS.get(k, k) for k in a.keys() | b.keys() if a.get(k) != b.get(k))


def export(name, header, rows):
    with (OUT / name).open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def read_map(filename):
    pairs = {}
    for line in (HERE / filename).read_text("utf-8-sig").splitlines():
        key, value = line.split("|")
        require(key not in pairs and value and value.isascii(), line)
        pairs[key] = value
    return pairs


def item_table(src):
    table = defaultdict(list)
    for code, idx, label, token in re.findall(
            rb'(?m)^\s*\{\s*sin(\w+)\s*\|\s*(sin\d+|0x[\dA-Fa-f]+)\s*,\s*"([^"]*)"\s*,\s*"(\w+)"', src.read_bytes()):
        table[token.decode().upper()].append((code + b"|" + idx).decode())
    return table


def actor_refs(root):
    actors = defaultdict(set)
    for path in sorted((root / "Field").glob("*.spm")):
        for key, values in fields(path.read_bytes()).items():
            if key in {"출연자", "출연자두목", "actor", "boss_actor"}:
                for value in values:
                    for token in re.findall(rb'"([^"]+)"', value):
                        actors[token].add(path.name)
    return actors


def compare(kind, phase, actors, items):
    left, local_names = load(ZERO, kind)
    right, bear_names = load(BEAR, kind)
    matches, taken = pair(kind, left, right)
    diffs, labels, preview = [], [], []
    npc = read_map("npc-names.txt")
    overrides = read_map("catalog-names.txt")
    for x in left:
        y, rule = matches.get(x["file"], ({}, ""))
        changed = changes(x, y) if y else []
        status = ("unpaired-zero" if not y else "different" if changed else "same-fields")
        code = x["ident"].split(":")[0]
        ref = y.get("name", "")
        name, basis = english(kind, x, y, npc, overrides)
        require(name and name.isascii() and len(name) < 32, (x["file"], name))
        refs = ""
        if kind == "Monster":
            refs = " ".join(sorted(actors.get(x["base"], set())))
        if kind == "OpenItem":
            refs = " ".join(items.get(code, [])) or "no literal"
        preview.append([kind, x["file"], x["link"], name, basis])
        diffs.append([phase, status, x["file"], y.get("file", ""), rule, x["ident"],
                      x["name"], name, ref, basis, x["level"], y.get("level", ""),
                      x["link"], y.get("link", ""), refs, " ".join(changed)])
    for y in right:
        if y["file"] not in taken:
            diffs.append([phase, "unpaired-bear", "", y["file"], "", y["ident"], "", "",
                          y["name"], "", "", y["level"], "", y["link"], "", ""])
    require(len(diffs) == len(left) + len(right) - len(taken), kind)
    for side, records, names, tag in [("zero", left, local_names, "j"), ("bear", right, bear_names, "e")]:
        owners = groups(records, "link")
        for key in sorted(owners.keys() | {"name/" + k for k in names}):
            data = names.get(key.removeprefix("name/"), {})
            consumers = owners.get(key, [])
            issues = []
            if not consumers:
                issues.append("unreferenced")
            if "bom" in data:
                issues.append("bom")
            if key.removeprefix("name/") not in names:
                issues.append("missing-link" if key else "no-link")
            elif not first(data, tag + "_name"):
                issues.append("missing-tag")
            if len(consumers) > 1 and key:
                issues.append("shared")
            if any(b"no chat found" in s.lower() for s in data.get(tag + "_chat", [])):
                issues.append("placeholder")
            labels.append([phase, side, key, len(consumers), " ".join(issues),
                           len(data.get(tag + "_chat", [])), ";".join(r["file"] for r in consumers)])
    export(kind + ".csv", ["phase", "status", "zero", "bear", "match", "key", "current", "english",
                          "bear_name", "basis", "zero_level", "bear_level", "zero_link", "bear_link",
                          "spawn_files_or_item_table", "changed_fields"], diffs)
    export(kind + "-links.csv", ["phase", "side", "link", "uses", "flags", "chat_rows", "definitions"], labels)
    print(kind, Counter(r[1] for r in diffs), Counter(r[-1] for r in preview))
    return preview


# Names are indexed by definition. A shared link or a reused code cannot
# uniquely identify every variant. No lookup string in World is rewritten.
MONSTERS = {
    "coldeye": "Cold Eye", "icegolem": "Ice Golem", "frozen": "Frozen Mist",
    "castledoor": "Castle Door", "tower of valhala": "Tower of Valhalla",
    "HOPY": "Hopy", "HOPY KID": "Hopy Kid", "stingray": "Stingray", "strider": "Strider",
    "lizardfolk": "Lizardfolk", "ricarten militia": "Ricarten Militia",
    "ricarten guard": "Ricarten Guard", "bless royal guard": "Imperial Guard",
    "Armored Bettle": "Armored Beetle", "Bagon": "Bargon", "Hopy King": "King Hopy",
    "Master Raimon": "Master Raymon", "Glatiador": "Red Gladiator", "DevilShire": "Devil Shy",
    "Cristal_Cao_Infernal": "Hell Hound", "Cristal_Duende_Gelo": "Ice Goblin",
    "Cristal_Igolation": "Igolation", "Cristal_Valento": "Valento", "LavaGolem": "Lava Golem",
    "icegoblin": "Ice Goblin", "Great_Greven": "Great Greven", "m_lord": "Mummy Lord",
    "spidertrooper": "Spider Trooper", "CurseWeb": "Cursed Web", "Zombi": "Zombie",
    "NorthGoblin": "North Goblin", "Sadnesst": "Sadnesst", "Sadness": "Sadnesst",
    "Mudy Golem": "Muddy Golem", "Bee Dog": "Beedog", "MiniG Silver": "Silver Minigue",
}
MISSING_NPC = {"Clériga": "Priestess", "enquete": "Research Buma", "J_Kadomatsu": "Kadomatsu",
               "J_Zinjya": "Zinjya", "lake-guard": "Lake Guard"}


def english(kind, x, y, npc, overrides):
    ref = y.get("name", "")
    if kind == "NPC":
        key = Path(x["link"]).stem
        if not x["name"]:
            return MISSING_NPC[Path(x["file"]).stem], "review-link"
        name = next(v for k, v in npc.items() if k.casefold() == key)
        return name, "npc-reviewed"
    if kind == "Monster":
        if x["file"].startswith("Fury_QUEST"):
            return {"Fury_QUEST1.inf": "Hybrid Fury", "Fury_QUEST2.inf": "Defensive Fury",
                    "Fury_QUEST3.inf": "Offensive Fury"}[x["file"]], "monster-reviewed"
        prefix = "SOD_" if x["internal"].startswith("SOD_") else ""
        base = x["internal"].removeprefix(prefix)
        if base in MONSTERS:
            return prefix + MONSTERS[base], "monster-reviewed"
        if ref and ref.isascii():
            return ref.title() if ref.islower() else ref, "bear-name"
        return x["internal"], "local-internal"
    code = x["ident"].split(":")[0]
    if x["file"].upper() == code + ".TXT" and code in overrides:
        return overrides[code], "item-reviewed"
    if ref:
        return ref, "bear-name"
    if y.get("internal"):
        return y["internal"], "bear-internal"
    if code.startswith("BC"):
        return x["internal"].replace("RES", "Stamina"), "local-booster"
    return x["internal"], "local-internal"


def cross_check_2026(items):
    # Compare graphics as evidence of asset reuse only. The 2026 folder has no World catalog.
    from hashlib import sha256

    vi = ROOT / "refBinaries/Priston_Tale"
    roots = [ROOT / "client", BEAR.parent, vi]
    folders = [root / "image/Sinimage/Items" for root in roots]
    graphics = []
    for folder in folders:
        index = {}
        for path in folder.glob("*/*.bmp"):
            if path.parent.name.lower() == "dropitem":
                continue
            if re.fullmatch("it[a-zA-Z]{2}[0-9]{3}", path.stem, re.I):
                index.setdefault(path.stem[2:].upper(), {})[path.parent.name.lower()] = path
        graphics.append(index)
    rows = []
    for code in sorted(items):
        categories = sorted(set().union(*(set(g.get(code, {})) for g in graphics)))
        for category in categories or [""]:
            hashes = []
            for index in graphics:
                path = index.get(code, {}).get(category)
                if path:
                    data = path.read_bytes()
                    # A8 and BM use different headers. Compare only the bytes after the header.
                    hashes.append(sha256(data[14:]).hexdigest() if data[:2] in (b"A8", b"BM") else "")
                else:
                    hashes.append("")
            def same(i, j):
                return hashes[i] == hashes[j] if hashes[i] and hashes[j] else ""
            rows.append(["022", code, category, *map(bool, hashes), same(0, 1), same(0, 2), same(1, 2)])
    export("graphics.csv", ["phase", "code", "folder", "zero", "bear", "2026",
                             "zero_bear", "zero_2026", "bear_2026"], rows)

    audit = []
    for kind in ("NPC", "Monster"):
        for root in (ZERO, BEAR):
            for rec in load(root, kind)[0]:
                model = rec["model"]
                audit.append([KINDS[kind][0], "ZeroPT" if root == ZERO else "BearPT", rec["file"], model,
                              *(bool(model) and (tree / model).is_file() for tree in roots),
                              *(bool(model) and (tree / model).with_suffix(".inx").is_file() for tree in roots)])
    export("models.csv", ["phase", "side", "file", "model", "zero", "bear", "2026",
                          "zero_inx", "bear_inx", "2026_inx"], audit)
    folder = Path("image/Sinimage/Quest")
    paths = [{p.name.lower() for p in (tree / folder).glob("*.sin")} for tree in roots]
    export("three-way.csv", ["phase", "dialog", "zero", "bear", "2026"],
           [["023", path, *(path in keys for keys in paths)] for path in sorted(set.union(*paths))])
    # Distinguish named characters from the items named in reward journals.
    for path, terms in {
        "Quest/haQuesttired_Astart.sin": ["Ran"],
        "Quest/haQuestcandy_Cstart_M.sin": ["Bartz"],
        "Quest/ChangeJob2M_D1.sin": ["Defrain"],
        "Quest/LevelQuest85end.sin": ["Chaliar"],
        "Quest/LevelQuest90end.sin": ["Loytra"],
        "Quest/Puzzle.sin": ["100", "Hoppie"],
        "Quest/StarDust.sin": ["120", "Bụi Sao", "Bụi Sáng"],
        "Quest/103LVQuest_6Start.sin": ["2h chiều", "12h đêm"],
        "Quest/E_Wing_a.sin": ["80.000"],
        "Quest/NineTailFoxEvent.sin": ["Preia"],
        "Quest/SantaEvent.sin": ["30 tháng 12"],
        "LevelQuest/Quest85a.Msg": ["Calia"],
        "LevelQuest/Quest90a.Msg": ["Roitra"],
        "HaQuest/Quest_tired_1start_M.msg": ["Arent"],
    }.items():
        base = "Sinimage" if path.startswith("Quest/") else "party/party_DATA"
        content = " ".join((vi / "image" / base / path).read_text("utf-8-sig").split())
        require(all(t in content for t in terms), f"Review 2026 evidence for {path}")
    print("2026 coverage", Counter(tuple(path in keys for keys in paths) for path in set.union(*paths)))


def timers(world, codes):
    cap = world.split(b"int SendUpdatePremiumItemTime(", 1)[1].split(b"int srBillingMain(", 1)[0]
    limited = set(re.findall(rb"dwTime_PrimeItem_(\w+) > PRIME_ITEM_TIME_12H", cap))
    results = []
    for family, suffix, body in re.findall(
            rb"lpTransCommandEx->WParam == \(sinBI([12]) \| sin(\d+)\)\)\s*\{([^}]+)", world):
        key = "BI" + (family + suffix).decode()
        if key not in codes:
            continue
        for effect, initial in re.findall(rb"dwTime_PrimeItem_(\w+) = PRIME_ITEM_TIME_(\w+)", body):
            results.append(["022", key, effect.decode(), initial.decode(), effect in limited])
    export("timers.csv", ["phase", "key", "effect", "initial_macro", "update_caps_at_12h"], results)





def review(actors, items, preview):
    """Cross-check the content against ZeroPT files, without starting World."""
    server = ROOT / "source/SrcServer/src"
    game = ROOT / "source/SrcGame/src"
    names = {(kind, path.lower()): label for kind, path, _, label, _ in preview}
    inventory = (game / "sinbaram/sinInvenTory.cpp").read_bytes()
    rewards = (server / "sinbaram/sinSubMain.cpp").read_bytes()
    world = (server / "Server/OnSever.cpp").read_bytes()
    reader = (server / "fileread.cpp").read_bytes()
    dialogs = dict(re.findall(r"^@@ (.+?)\n(.*?)(?=^@@ |\Z)",
                              (HERE / "quest-dialogs-en.txt").read_text("ascii"), re.M | re.S))
    dialogs = {k: " ".join(v.split()) for k, v in dialogs.items()}
    for quest_key in ("sinLevelQuestMonster", "haQuestMonsterName", "sinLevelQuest90_2Mon"):
        source = (game / "Language/Brazil/b_sinMsg.h").read_bytes()
        array = re.search(quest_key.encode() + rb"\[\]\s*=\s*\{([^}]*)", source)[1]
        monsters = {value for (kind, key), value in names.items()
                    if kind == "Monster" and not key.startswith("cristal_")}
        for label in re.findall(rb'"([^"]+)"', array):
            require(label.decode() in monsters, (quest_key, label))
    codes = {row["ident"].split(":")[0] for row in load(ZERO, "OpenItem")[0]}
    cross_check_2026(codes)
    timers(world, codes)
    for key, name in [("QT107", "Roitra"), ("QT108", "Khalia's Tear")]:
        journal = (HERE / "quest-journal.txt").read_text("ascii")
        require(names["OpenItem", key.lower() + ".txt"] == name and name in journal and
                any(name in line for line in dialogs.values()), key)
    for token, expected in {"BI150": "EXP +100% Potion (12h cap)", "BI241": "Hairtint Potion (O)",
                            "QT108": "Khalia's Tear", "QW106": "Extreme Wing"}.items():
        require(names["OpenItem", token.lower() + ".txt"] == expected, token)
    for idx, effect in [(26, "EXPUPx7"), (27, "PACKAGE4"), (28, "6H"), (29, "12H"),
                        (30, "EXPUPx7"), (31, "PACKAGE4"), (50, "PACKAGE4")]:
        marker = f"lpTransCommandEx->WParam == (sinBI1 | sin{idx})".encode()
        branch = world.split(marker, 1)[1].split(b"}", 1)[0]
        require(b"PRIME_ITEM_TIME_" + effect.encode() in branch, idx)
        if idx == 50:
            require(b"PRIME_ITEM_PACKAGE_NONE_100_EXPUP" in branch, idx)

    roles = []
    for root in (ZERO, BEAR):
        for rec in load(root, "NPC")[0]:
            raw = rec["raw"]
            rank = text(first(raw, "계급"))
            event = (text(first(raw, "퀘스트이벤트")) or "2") if "퀘스트이벤트" in raw else ""
            job = text(first(raw, "직업전환"))
            quest = text(raw.get("퀘스트코드", [b""])[0])
            if event or job or quest or rank:
                roles.append(["020", "zero" if root == ZERO else "bear", rec["file"], rank, event,
                              job, quest, rec["model"], rec["link"]])
    export("roles.csv", ["phase", "side", "file", "rank", "event", "job", "quest", "model", "link"], roles)
    guides = [r[2].lower() for r in roles if r[3] == "1014"]
    require(guides == ["ricarden-civilian1.npc", "ji_woo.npc"], guides)
    require(names["NPC", guides[0]] == "Guide Ran" and names["NPC", "ji_woo.npc"] != "Guide Ran", guides)
    require(b"case 1014:" in (game / "sinbaram/HaQuest.cpp").read_bytes(), "Guide dispatch")

    # Only read numeric event directives. Other config data stays out of reports.
    require(b'smConfigDecode("Server\\\\Config.ini")' in world, "Check config location")
    flags = {k: "" for k in re.findall(rb'"\*(EVENT_\w+)"', reader)}
    alias = dict(re.findall(rb'lstrcmpi?\(decode, "\*([^"]+)"\) == 0 \|\|\s*lstrcmpi\(decode, "\*(EVENT_\w+)"', reader))
    for line in (ROOT / "server/Server/Config.ini").read_bytes().splitlines():
        m = re.match(rb"^\s*\*([^\s]+)(?:\s+(-?\d+))?", line)
        if m:
            key = alias.get(m[1], m[1].upper())
            if key in flags:
                flags[key] = m[2].decode() if m[2] else "present"
    export("flags.csv", ["phase", "directive", "configured_value"],
           [["023", key.decode(), flags[key]] for key in sorted(flags)])

    # Event IDs are local to a build. Resolve their ZeroPT dispatch before comparing NPCs.
    netplay = (game / "netplay.cpp").read_bytes()
    handlers = {m[1].decode(): m[2].decode() for m in re.finditer(
        rb"case (\d+):\s*cInvenTory\.(\w+)\(\);", netplay)}
    event_npcs = defaultdict(list)
    for row in roles:
        if row[4]:
            event_npcs[row[4], row[1]].append(row[2])
    dispatch = []
    for i in range(1, 17):
        k = str(i)
        dispatch.append(["023", k, handlers.get(k, ""), ";".join(event_npcs[k, "zero"]),
                         ";".join(event_npcs[k, "bear"])])
    require(handlers.get("12") == "CheckMagicalGreenEventItem" and
            handlers.get("13") == "CheckTearOfKaraEventItem", "Recheck event routing")
    export("dispatch.csv", ["phase", "id", "zero_handler", "zero_event_npc", "bear_event_npc"], dispatch)
    dialogs_dir = Path("image/Sinimage/Quest")
    local = {p.name.casefold(): p for p in (ROOT / "client" / dialogs_dir).glob("*.sin")}
    other = {p.name.casefold(): p for p in (BEAR.parent / dialogs_dir).glob("*.sin")}
    paths = []
    for k in sorted(local.keys() | other.keys()):
        a, b = local.get(k), other.get(k)
        status = ("unpaired-zero" if not b else "unpaired-bear" if not a else
                  "identical" if a.read_bytes() == b.read_bytes() else "different-text")
        paths.append(["023", status, a.name if a else "", b.name if b else ""])
    export("dialogs.csv", ["phase", "status", "zero", "bear"], paths)

    checks = []
    for file, method, need, weight, size, gate in [
            ("BaBelEvent", "SendEventItem", ["GF102"], 30, "2x2", "BABELHORN"),
            ("NineTailFoxEvent", "SendFoxEventItem", ["GF103", "GF104"], 100, "3x4", "NINEFOX"),
            ("StarDust", "SendChristmasEventItem", ["GF105"], 100, "3x4", "CHRISTMAS"),
            ("Puzzle", "CheckSendPuzzle", [f"PZ{i}0{j}" for i in (1, 2) for j in range(1, 9)],
             120, "", "PUZZLE"),
            ("CristalEvent", "SendCristalEventItem", [f"GP1{i:02}" for i in range(1, 14) if i != 10],
             100, "3x4", "")]:
        body = inventory.split(f"int cINVENTORY::{method}()".encode(), 1)[1].split(b"\n}", 1)[0]
        message = dialogs[file + ".sin"]
        require(f"Weight[0] + {weight} >".encode() in body and f"{weight} weight" in message, file)
        if size:
            require(size in message and all(f"TempItem.{axis} = 22 * {n}".encode() in body
                                            for axis, n in zip("wh", size.split("x"))), file)
        for code in need:
            if code.startswith("GF"):
                token = f"sinGF1 | sin{code[-2:]}".encode()
                require(token in body and token in rewards, code)
        if file == "CristalEvent":
            for root in (game, server):
                src = (root / "sinbaram/sinInvenTory.cpp").read_bytes()
                block = src.split(b"CristalEventCODE[12]", 1)[1].split(b"}", 1)[0]
                require(["GP1" + n.decode() for n in re.findall(rb"sinGP1 \| sin(\d+)", block)] == need, file)
            require(b"CristalCount == 7" in rewards, file)
        if file == "Puzzle":
            require(b"ItemCountPuzzle == 8 || ItemCountPuzzle == 16" in rewards, file)
        checks.append(["023", file + ".sin", method, " ".join(need), " ".join(sorted(set(need) - codes)),
                       size, weight, gate, flags[("EVENT_" + gate).encode()] if gate else ""])
    export("hand-ins.csv", ["phase", "dialog", "client_check", "pool", "missing_definitions",
                             "space", "weight", "related_drop_flag", "configured_value"], checks)

    wings = [(root / "sinbaram/sinWingItem.h").read_bytes().split() for root in (game, server)]
    require(wings[0] == wings[1], "Client and server wing requirements differ")
    recipes = re.findall(rb"\{([^{}]+)\},(\d+),\(sinQW1\|sin(\d+)\)", b"".join(wings[0]))
    require(len(recipes) == 6, "Wing recipe count")
    for (inputs, price, result), letter in zip(recipes, "MSGDKE"):
        msg = dialogs[letter + "_Wing_a.sin"]
        require(f"{int(price):,}" in msg, letter)
        for token in re.findall(rb"sin(\w+)\|sin(\d+)", inputs):
            item = names["OpenItem", b"".join(token).decode().lower() + ".txt"]
            require(item in msg, (letter, item))
        require(names["OpenItem", "qw1" + result.decode() + ".txt"] in dialogs[letter + "_Wing_b.sin"], letter)

    # The project includes Shared/items.h. Keep the legacy client copy separate.
    legacy = item_table(game / "Items/items.h")
    export("item-table.csv", ["phase", "key", "shared", "legacy", "has_definition"],
           [["022", k, " ".join(items.get(k, [])), " ".join(legacy.get(k, [])), k in codes]
            for k in sorted(items.keys() | legacy.keys() | codes)])
    monsters = groups(load(ZERO, "Monster")[0], "base")
    export("spawns.csv", ["phase", "lookup_bytes_hex", "fields", "matching_inf"],
           [["021", key.hex(), " ".join(sorted(paths)), ";".join(x["file"] for x in monsters.get(key, []))]
            for key, paths in sorted(actors.items())])
    left, right = [{p.name.casefold(): p for p in (root / "Field").glob("*.spm")}
                   for root in (ZERO, BEAR)]
    fields_review = []
    for k in sorted(left.keys() | right.keys()):
        a, b = left.get(k), right.get(k)
        status = ("unpaired-zero" if not b else "unpaired-bear" if not a else
                  "same-fields" if fields(a.read_bytes()) == fields(b.read_bytes()) else "different")
        fields_review.append(["021", status, a.name if a else "", b.name if b else ""])
    export("fields.csv", ["phase", "status", "zero", "bear"], fields_review)
    print("Checked guide role, six wing recipes and five event hand-ins.")


def inventory_index():
    # Keep the record-level work list available even without the local game trees.
    def rows(name):
        with (OUT / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
            yield from csv.DictReader(stream)

    for kind, (phase, _) in KINDS.items():
        lines = ["status\tzero\tbear\tflags"]
        for r in rows(kind):
            flags = []
            if r["zero"] and r["bear"]:
                if r["english"] != r["bear_name"]:
                    flags.append("name")
                if r["zero_link"] != r["bear_link"]:
                    flags.append("link")
                if r["zero_level"] != r["bear_level"]:
                    flags.append("level")
            if r["spawn_files_or_item_table"] == "no literal":
                flags.append("check-code")
            lines.append("\t".join([r["status"], r["zero"] or "-", r["bear"] or "-", ",".join(flags) or "-"]))
        for r in rows(kind + "-links"):
            if r["flags"]:
                path = r["link"] or r["definitions"]
                lines.append("\t".join(["label", path if r["side"] == "zero" else "-",
                                        path if r["side"] == "bear" else "-", r["flags"]]))
        if kind == "Monster":
            for r in rows("fields"):
                lines.append("\t".join([r["status"], r["zero"] or "-", r["bear"] or "-", "spawns"]))
        if kind == "OpenItem":
            for r in rows("timers"):
                cap = "12h-cap" if r["update_caps_at_12h"] == "True" else "check-duration"
                lines.append("\t".join(["timer", r["key"], "-", r["initial_macro"] + "," + cap]))
            for r in rows("item-table"):
                if r["shared"] != r["legacy"] or r["has_definition"] == "False":
                    lines.append(f"table\t{r['key']}\t-\tcheck-registration")
        (OUT / f"{phase}-inventory.tsv").write_bytes(("\n".join(lines) + "\n").encode())
    lines = ["status\tzero\tbear\t2026"]
    third = {r["dialog"] for r in rows("three-way") if r["2026"] == "True"}
    for r in rows("dialogs"):
        lines.append("\t".join([r["status"], r["zero"] or "-", r["bear"] or "-", "present" if (r["zero"] or r["bear"]).lower() in third else "-"]))
    for r in rows("dispatch"):
        lines.append("\t".join(["event-" + r["id"], r["zero_event_npc"] or "-", r["bear_event_npc"] or "-", "-"]))
    for r in rows("three-way"):
        if r["2026"] == "True" and r["zero"] == r["bear"] == "False":
            lines.append("\t".join(["2026-only", "-", "-", r["dialog"]]))
    for r in rows("flags"):
        lines.append("\t".join(["directive", r["directive"], "-", "-"]))
    (OUT / "023-inventory.tsv").write_bytes(("\n".join(lines) + "\n").encode())


def render_preview(preview):
    # Isolate the label samples from both the installation and the quest preview.
    # Emit a shared sample only when all owners agree on its display name.
    target = OUT / "label-preview"
    links = defaultdict(set)
    for kind, definition, link, display, basis in preview:
        if link and basis != "review-link":
            links[kind, link].add(display)
    results = []
    pattern = re.compile(rb'(?im)^\*j_name[ \t]+"([^"]*)"')
    for (kind, link), values in sorted(links.items()):
        source = ZERO / kind / link
        require(source.resolve().is_relative_to((ZERO / kind / "name").resolve()), link)
        if len(values) != 1 or not source.is_file():
            results.append([kind, link, "shared-conflict" if len(values) > 1 else "missing"])
            continue
        raw = source.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf*"):
            results.append([kind, link, "review-bom"])
            continue
        matches = list(pattern.finditer(raw))
        if len(matches) != 1:
            results.append([kind, link, "check-tag"])
            continue
        start, end = matches[0].span(1)
        name = next(iter(values)).encode("ascii")
        require(b'"' not in name and all(32 <= byte <= 126 for byte in name), link)
        out = target / kind / link
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(raw[:start] + name + raw[end:])
        check = out.read_bytes()
        require(first(fields(check), "j_name") == name and pattern.sub(b"", raw) == pattern.sub(b"", check), link)
        results.append([kind, link, "sample"])
    export("label-preview.csv", ["kind", "link", "status"], results)
    print("Isolated name samples", Counter(row[-1] for row in results))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    actors = actor_refs(ZERO)
    items = item_table(ROOT / "source/Shared/items.h")
    preview = []
    for kind, (phase, _) in KINDS.items():
        preview.extend(compare(kind, phase, actors, items))
    require(len(preview) == len({tuple(row[:2]) for row in preview}) == 1366, "Definition coverage")
    review(actors, items, preview)
    inventory_index()
    export("english.csv", ["kind", "definition", "link", "display", "basis"], preview)
    render_preview(preview)


if __name__ == "__main__":
    main()
