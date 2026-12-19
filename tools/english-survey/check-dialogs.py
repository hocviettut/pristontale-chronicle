"""Validate indexed client text and legacy byte limits without launching the game."""
from pathlib import Path
import re

SRC = Path(__file__).resolve().parents[2] / "source/SrcGame/src"
TABLES = SRC / "Language/Brazil"


def check(condition, detail):
    if not condition:
        raise SystemExit(detail)


def entries(data, name):
    match = re.search(rb"\b" + name + rb"\[([^]]+)\]\s*=\s*\{(.*?)\};", data, re.S)
    check(match, f"Missing table {name}")
    return match.groups()


def literals(data):
    return re.findall(rb'"([^"\r\n]*)"', data)


def main():
    opening = (SRC / "HoBaram/HoOpening.cpp").read_bytes()
    declarations = (SRC / "HoBaram/HoTextFile.h").read_bytes()
    text = (TABLES / "b_HoTextFile.h").read_bytes()
    for name in (b"HoTextLoginMessage", b"HoTextSelectMessage"):
        extent, body = entries(text, name)
        values = literals(body)
        check(name + b"[" + extent + b"]" in declarations, f"Declaration mismatch for {name}")
        check(len(values) == int(extent) and all(values), f"Unfilled slots in {name}")
        callers = opening if name == b"HoTextLoginMessage" else (SRC / "HoBaram/HoLogin.cpp").read_bytes()
        indices = {int(n) for n in re.findall(name + rb"\[(\d+)\]", callers)}
        check(max(indices) < len(values), f"Invalid index in {name}")
        print(name.decode(), len(values), "messages, highest static index", max(indices))

    dialogs = (TABLES / "b_sinMsg.h").read_bytes()
    for name, count, fields, capacity in ((b"sMessageBox", 73, 1, 64),
                                          (b"sMessageBox2", 17, 2, 32),
                                          (b"sMessageBox3", 49, 2, 32)):
        _, body = entries(dialogs, name)
        rows = [literals(row) for row in re.findall(rb"\{([^{}]*)\}", body)]
        check(len(rows) == count, f"Review changed item count in {name}")
        for i, row in enumerate(rows):
            check(len(row) == fields, f"Wrong field count in {name}[{i}]")
            check(all(len(s) < capacity for s in row), f"Text too long in {name}[{i}]")
        print(name.decode(), len(rows), "rows, longest field", max(len(s) for row in rows for s in row))

    for source in (opening, (SRC / "sinbaram/sinSOD2.cpp").read_bytes()):
        for line in source.splitlines():
            if b"dsTextLineOut(" in line and b'strlen("' in line:
                check(len(set(literals(line))) == 1, "Text and strlen argument disagree")


if __name__ == "__main__":
    main()
