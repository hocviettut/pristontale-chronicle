"""Check paired skill text by code and item tooltip labels by slot."""
from pathlib import Path
import re

SOURCE = Path(__file__).resolve().parents[2] / "source"


def check(condition, detail):
    if not condition:
        raise SystemExit(detail)


def skills(root):
    data = (root / "b_sinSkill_Info.h").read_bytes()
    data = re.sub(rb"//[^\n]*|/\*.*?\*/", b"", data, flags=re.S)
    entries = {}
    for name, doc, fields in re.findall(
            rb'\{\s*"([^"]*)"\s*,\s*"([^"]*)"(.*?)(?=\{\s*"|\Z)', data, re.S):
        match = re.search(rb"\b(SKILL_\w+)\b|\bNULL\s*,\s*(\w+)", fields)
        check(match, f"Missing code for {name}")
        key = match[1] or match[2]
        check(key not in entries, f"Duplicate skill {key}")
        check(name and name.isascii() and len(name) < 64 and b"%" not in name,
              f"Invalid skill name for {key}")
        check(doc and doc.isascii() and len(doc) < 150, f"Invalid description for {key}")
        # The active sinSkill.cpp path inserts a line break after byte 31.
        for start in range(31, len(doc), 31):
            check(doc[start - 1] == 32 or doc[start] == 32, f"Word split in {key}")
        check(len(doc) // 31 + 2 < 6, f"Too many lines for SkillDocLineCnt in {key}")
        entries[key] = (name, doc)
    return entries


def labels(root):
    data = (root / "b_sinMsg.h").read_bytes()
    result = {}
    for key, count in ((b"sinAbilityName", 34), (b"sinSpecialName", 33), (b"SkillUseInfoText", 5)):
        body = re.search(key + rb"\[\d+\]\s*=\s*\{(.*?)\};", data, re.S)
        check(body, f"Missing label array {key}")
        values = re.findall(rb'"([^"]*)"', body[1])
        check(len(values) == count, f"Unexpected label count for {key}")
        for text in values:
            check(text and text.isascii() and b"%" not in text, f"Invalid label in {key}")
            if key != b"SkillUseInfoText":
                check(text.endswith(rb"\r"), f"Lost line break in {key}")
        result[key] = values
    scalar = dict(re.findall(rb'(?m)^char\s*\*\s*(\w+)\s*=\s*"([^"]*)"', data))
    for key, fmt in ((b"RequirLevel", b"sd"), (b"RequirLevel3", b"d"),
                     (b"sinMsgSkillPoint", b"d"), (b"sinMsgEliteSkillPoint", b"d")):
        value = scalar[key]
        check(b"".join(re.findall(rb"%([sd])", value)) == fmt and value.count(b"%") == len(fmt),
              f"Format mismatch for {key}")
        result[key] = value
    return result


if __name__ == "__main__":
    client, server = [SOURCE / side / "src/Language/Brazil" for side in ("SrcGame", "SrcServer")]
    game, world = skills(client), skills(server)
    check(len(world) == 157 and game.keys() - world.keys() == {b"REIPVP"},
          "Review the skill inventory")
    for code, text in world.items():
        check(game.get(code) == text, f"Different skill text for {code}")
    check(labels(client) == labels(server), "Client/server tooltip labels differ")
    print(f"Checked {len(game)} client skills, {len(world)} server skills and paired labels.")
