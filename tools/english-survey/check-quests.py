"""Check paired ZeroPT tables and stage English text without changing installed data."""
import csv
import hashlib
import re
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "build/phase012"
BEAR = ROOT / "refBinaries/BearPT"
BOARD = Path("image/party/party_DATA")
NPC = Path("GameServer/NPC")
# Raw C string contents, in slot order, including duplicates and the malformed key.
KEY_HASH = "c7ff6ef88d7013a9d29c16079b58afb1844eccbfbaa265add3b206a977dc9694"
ROW = rb'\{\s*"([^"]*)"\s*,\s*"([^"]*)"\s*,\s*"([^"]*)"\s*,\s*"([^"]*)"\s*\}'
CHAT = {
    "szAngerMonster": 5, "szMorifChatMsg": 18, "szMorifChatDropMsg": 15,
    "szMollyWolfChatMsg": 28, "szMollyWolfChatDropMsg": 25, "szSantaGoblinChatMsg": 18,
    "szSkillMasterChatMsg": 16, "szMagicMasterChatMsg": 16,
    "szPaPaChichenChatMsg": 7, "szPaPaChichenChatDropMsg": 5,
}
TARGETS = {
    "QuestMonsterName": 9, "sinLevelQuestMonster": 7, "sinLevelQuest90_2Mon": 3,
    "sinMonCodeName": 40, "haQuestMonsterName": 8, "ha100LVQuestMonterName": 2,
}
NAME = rb'(?im)^\*J_NAME[ \t]+"([^"]+)"'


def tables(tree):
    folder = ROOT / f"source/Src{tree}/src/Language/Brazil"
    board = (folder / "b_QuestMsg.h").read_bytes()
    parts = board.split(b"mgHaQuestName")
    assert [len(re.findall(ROW, part)) for part in parts] == [34, 15]
    rows = re.findall(ROW, board)
    keys = b"\0".join(k for row in rows for k in row[2:])
    assert hashlib.sha256(keys).hexdigest() == KEY_HASH
    assert all(0 < len(s) < 128 and s.isascii() for row in rows for s in row)
    entries = {}
    for header, counts in [("ServerMsg", CHAT), ("sinMsg", TARGETS)]:
        data = (folder / f"b_{header}.h").read_bytes()
        for key, size in counts.items():
            body = re.search(rb'\b' + key.encode() + rb'\[\w*\]\s*=\s*\{([^}]*)\}', data)[1]
            values = re.findall(rb'"([^"]*)"', body)
            assert len(values) == size and all(v and v.isascii() and b"%" not in v for v in values), key
            if key == "sinMonCodeName":
                assert re.fullmatch(rb'\s*0\s*,(?:\s*"[^"]+"\s*,){40}\s*0\s*,?\s*', body)
            entries[key] = values
    for suffix, fmt in zip(["", "2", "3", "4"], [b"sd", b"ds", b"s", b"ds"]):
        key = "sinLevelQusetDoc" + suffix
        text = re.search(rb'\b' + key.encode() + rb'\s*=\s*"([^"]*)"', data)[1]
        assert b"".join(re.findall(rb'%(.)', text)) == fmt
        entries[key] = text
    return rows, entries


def translations(name):
    result = {}
    for line in (HERE / name).read_text("utf-8-sig").splitlines():
        key, value = line.split("|")
        assert key not in result and value and value.isascii() and '"' not in value
        result[key] = value
    return result


def report(name, header, rows):
    with (OUT / name).open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(rows)


def stage(path, data):
    dest = OUT / "quest-preview" / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)


def journals(rows, entries):
    texts = translations("quest-journal.txt")
    keys = {key.decode().replace("\\\\", "/") for row in rows for key in row[2:]}
    assert len(keys) == 79
    audit = []
    found = set()
    hunts = dict(zip(["30", "55", "55_2", "70", "80", "85", "90"], entries["sinLevelQuestMonster"]))
    targets = {f"LevelQuest/Quest{k}.Msg": v for k, v in hunts.items()}
    for i, code in enumerate([17, 28, 38, 39, 35, 40], 1):
        targets[f"Quest4/ChangeJob4_3_{i}.msg"] = entries["sinMonCodeName"][code - 1]
    for key in sorted(keys):
        local, bear = (root / BOARD / key for root in (ROOT / "client", BEAR))
        numbers = [re.findall(rb'\d+', f.read_bytes()) if f.is_file() else [] for f in (local, bear)]
        audit.append([key, local.is_file(), bear.is_file(), *(" ".join(n.decode() for n in ns) for ns in numbers)])
        if not local.is_file():
            continue
        found.add(key)
        assert bear.is_file(), key
        if key in targets:
            english = b" ".join(bear.read_bytes().split()).lower()
            target = targets[key].lower()
            assert target in english and target in texts[key].lower().encode(), key
            if key.startswith("LevelQuest"):
                count = {5: b"five", 10: b"ten", 20: b"twenty"}[int(numbers[0][0])]
                assert b"hunt " + count + b" " + target in english, key
        lines = textwrap.wrap(texts[key], width=29, break_long_words=False)
        assert len(lines) <= 8 and max(map(len, lines)) <= 29
        if key == "HaQuest/Quest_100State_3.msg":
            assert numbers[0] == [b"50"] and b"100" in numbers[1]
            assert "100 monsters in the Valley of Gallubia" in texts[key]
        else:
            assert re.findall(rb'\d+', texts[key].encode()) == numbers[0], key
        stage(Path("client") / BOARD / key, "\r\n".join(lines).encode("ascii"))
    assert found == texts.keys() and len(found) == 74
    report("quest-keys.csv", ["key", "zero", "bear", "zero_numbers", "bear_numbers"], audit)
    print(f"{len(keys)} unique keys, {len(found)} staged. Missing: {sorted(keys - found)}")


def inventory():
    names = translations("npc-names.txt")
    used = set()
    audit = []
    for folder, pattern in [(NPC, "*.npc"), (NPC / "name", "*.zhoon"), (Path("image/Sinimage/Quest"), "*.sin")]:
        base = Path("client" if pattern == "*.sin" else "server")
        local, bear = ({f.name.casefold(): f for f in (root / folder).glob(pattern)}
                       for root in (ROOT / base, BEAR))
        assert local and bear
        print(pattern, len(local), "ZeroPT,", len(bear), "BearPT,", len(local.keys() & bear.keys()), "shared")
        for key, f in sorted(local.items()):
            ref = bear.get(key)
            data = f.read_bytes()
            other = ref.read_bytes() if ref else b""
            proposed = reference = ""
            if pattern == "*.zhoon":
                m = re.search(NAME, data)
                english = re.search(rb'(?im)^\*E_NAME[ \t]+"([^"]+)"', other)
                if english:
                    reference = english[1].decode("cp1252", "replace")
                if m:
                    proposed = names[f.stem]
                    assert len(proposed) < 32 and len(re.findall(NAME, data)) == 1
                    used.add(f.stem)
                    stage(base / folder / f.name, data[:m.start(1)] + proposed.encode() + data[m.end(1):])
            audit.append([folder / f.name, bool(ref), data == other if ref else "", proposed, reference])
    assert used == names.keys() and len(used) == 116
    report("quest-npc.csv", ["path", "bear_present", "identical", "preview_name", "bear_name"], audit)
    print(len(used), "NPC names staged")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    game = tables("Game")
    assert game == tables("Server")
    print("49 paired rows, 98 original keys,", sum(CHAT.values()), "chat lines and quest formats checked")
    journals(*game)
    inventory()
