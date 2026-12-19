"""Validate and stage English quest dialogs. Reference trees are read-only."""
import csv
import hashlib
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FOLDER = Path("image/Sinimage/Quest")
ZERO = ROOT / "client" / FOLDER
BEAR = ROOT / "refBinaries/BearPT" / FOLDER
VI = ROOT / "refBinaries/Priston_Tale" / FOLDER
OUT = ROOT / "build/phase012"
PREVIEW = OUT / "quest-preview/client" / FOLDER
KEYS = "dd2742a8a26b4f3348f655d940d7c17b8b1e7ab6e1236b2c3de1aa84345f3e40"
LOCAL = {"100LVQuest_7End traduzido.sin", "CanivalEvent.sin", "Clanchiefring.sin"}
# Numeric text differs deliberately from the installed Portuguese dialogs.
EXCEPTIONS = {
    "BaBelEvent.sin": ([], [2, 2, 30], "ZeroPT SendEventItem"),
    "NineTailFoxEvent.sin": ([10], [10, 3, 4, 100], "ZeroPT SendFoxEventItem"),
    "CristalEvent.sin": ([5, 7, 12], [5, 7, 12, 3, 4, 100], "ZeroPT SendCristalEventItem"),
    "Puzzle.sin": ([100], [120], "ZeroPT CheckSendPuzzle"),
    "StarDust.sin": ([3, 4, 120], [3, 4, 100], "ZeroPT SendChristmasEventItem"),
    "103LVQuest_6Start.sin": ([8, 14], [8, 2], "BearPT and 2026 activation window"),
    "SantaEvent.sin": ([7, 7], [7, 7, 30], "BearPT and 2026 event deadline"),
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def catalog():
    result = {}
    raw = (HERE / "quest-dialogs-en.txt").read_text("ascii")
    require(raw.startswith("@@ "), "Expected a filename header")
    for section in re.split(r"^@@ ", raw, flags=re.M)[1:]:
        key, _, body = section.partition("\n")
        require(key not in result and body.strip(), f"Duplicate or empty section {key}")
        result[key] = body.removesuffix("\n").split("\n")
    return result


def numbers(data):
    return [int(n) for n in re.findall(rb"\d+", data)]


def selections(data):
    return [(i, line.split(b".")[0]) for i, line in enumerate(data.splitlines()) if b"*" in line]


def render(name, lines, original):
    # The item illustration sits between the name and stats. Keep the original
    # space-only padding so sinShowHelp's four-row lookahead counts those rows.
    lines = lines.copy()
    card = name.startswith("haQuestFuryItem")
    if card:
        source = original.splitlines()
        require(len(lines) == 15 and not any(lines[1:8]), f"{name} illustration")
        require(lines[0].startswith("[") and lines[8] == "[Option]", f"{name} headings")
        for i in range(1, 8):
            if source[i]:
                lines[i] = " "
        for i in range(10, 15):
            pattern = rb"\d+(?:[-.]\d+)?%?"
            require(re.findall(pattern, lines[i].encode()) == re.findall(pattern, source[i]),
                    f"{name} stat row {i}")
        lines.extend([""] * (len(source) - len(lines)))

    data = "\r\n".join(lines).encode("ascii")
    if original.endswith(b"\r\n"):
        data += b"\r\n"
    require(len(data) < 80 * 128 and len(lines) <= 22, f"{name} size")
    require(not re.search(rb"[^\x20-\x7e\r\n]", data), f"{name} control byte")
    for line in lines:
        expanded = line.replace("$$%s", "D-Machine")
        require(len(expanded) <= 40 or line == "=" * 44, f"{name} line too long: {line}")
    for token in [b"[", b"]", b"*", b"$$%s", b"$", b"%", b"="]:
        require(data.count(token) == original.count(token), f"{name} token {token}")
    require(selections(data) == selections(original), f"{name} reward positions")
    if not card:
        require(b"%" not in data.replace(b"$$%s", b""), f"{name} format")
    expected = EXCEPTIONS.get(name, (numbers(original), numbers(original), ""))
    require((numbers(original), numbers(data)) == expected[:2], f"{name} numeric mismatch")
    return data


def main():
    texts = catalog()
    paths = sorted(ZERO.glob("*.sin"), key=lambda f: f.name.lower())
    names = [f.name for f in paths]
    digest = hashlib.sha256(b"\0".join(k.encode("ascii") for k in names)).hexdigest()
    require(digest == KEYS and set(names) == texts.keys(), "ZeroPT file keys changed")
    cards = [texts[f"haQuestFuryItem{i}.sin"][0][1:-1] for i in range(1, 9)]
    for suffix in ("", " traduzido"):
        menu = texts[f"100LVQuest_7End{suffix}.sin"]
        require(menu[-8:] == [f"*{i}. {title}" for i, title in enumerate(cards, 1)], "Reward order")

    # Literal paths alone cannot establish which quests are reachable.
    refs = {}
    for unit in ("HaQuest.cpp", "sinQuest.cpp"):
        source = (ROOT / "source/SrcGame/src/sinbaram" / unit).read_bytes()
        for match in re.finditer(rb'(?i)"image\\\\sinimage\\\\quest\\\\([^"]+\.sin)"', source):
            refs[match[1].decode("ascii").lower()] = unit
    missing = sorted(refs.keys() - {key.lower() for key in names})
    staged = {}
    audit = []
    for path in paths:
        key = path.name
        original = path.read_bytes()
        data = render(key, texts[key], original)
        bear, vi = BEAR / key, VI / key
        paired = key not in LOCAL
        require(bear.is_file() == paired and vi.is_file() == paired, f"{key} reference coverage")
        if paired:
            vietnamese = vi.read_text("utf-8-sig")
            require(re.search(r"[ĐđĂăƠơƯưẠ-ỹ]", vietnamese), f"{key} check Vietnamese text")
            reference = bear.read_bytes()
            if key.startswith("haQuestFuryItem"):
                title = b" ".join(reference.split(b"]", 1)[0].split()).lower()
                require(title == data.split(b"]", 1)[0].lower(), f"{key} BearPT name")
                require(numbers(reference) == numbers(data), f"{key} BearPT stats")
        else:
            reference = b""
        audit.append([key, refs.get(key.lower(), ""), "BearPT" if paired else "ZeroPT", "2026" if paired else "",
                      len(data.splitlines()), len(data), len(selections(reference)), len(selections(data)),
                      numbers(original), numbers(reference), numbers(data),
                      EXCEPTIONS[key][2] if key in EXCEPTIONS else ""])
        staged[key] = data

    PREVIEW.mkdir(parents=True, exist_ok=True)
    for key, data in staged.items():
        (PREVIEW / key).write_bytes(data)
        require((PREVIEW / key).read_bytes() == data, f"{key} preview write")
    with (OUT / "quest-dialogs.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["key", "literal_in", "english_base", "vi_reference", "lines", "bytes", "bear_choices",
                         "zero_choices", "zero_digits", "bear_digits", "english_digits", "number_note"])
        writer.writerows(audit)
    with (OUT / "quest-dialog-gaps.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["lowercase_key", "literal_in", "bear_present", "2026_present"])
        for key in missing:
            writer.writerow([key, refs[key], (BEAR / key).is_file(), (VI / key).is_file()])
    print(len(refs) - len(missing), "literal paths matched,", len(missing), "missing in ZeroPT")
    print(f"{len(staged)} English dialogs, {len(staged)-len(LOCAL)} matched in both references, "
          f"{len(LOCAL)} local. Verified reward slots, stat cards, placeholders and numbers.")


if __name__ == "__main__":
    main()
