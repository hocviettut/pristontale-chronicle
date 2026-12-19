"""Static byte scan (never executes anything) of the client item tables (`sItem[]`) in game executables.

Reads `refBinaries/Priston_Tale/game.exe` (2026 official) and `refBinaries/BearPT/game.exe`
read-only. In both builds `sItem[]` is initialized data laid out as
`DWORD CODE; char ItemNameIndex[32]; char LastCategory[16]; int w; int h; char ItemFilePath[64]; ...`
(`source/SrcServer/src/sinbaram/sinItem.h:476`). The rebuilt ZeroPT `client/Game.exe` does not keep this
layout as static data (0 rows found), so ZeroPT uses `source/Shared/items.h` instead. The scan finds each NUL-terminated 5-character code
string, reads the DWORD 36 bytes before it and the name 32 bytes before it, and keeps the entry only
when the DWORD is a plausible item code and the category string after `w`/`h` is printable.

Output: `build/parity/021-022/exe-item-table.tsv` (code, per-exe hex, per-exe internal name as UTF-8
from CP949). Corroboration only (D037/D052): presence in `sItem[]` shows the client registers the code,
not that the server ever spawns or sells it.

Usage:
    python -I tools/parity/021-022/scan-exe-codes.py
"""
from __future__ import annotations

import re
import struct
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "build" / "parity" / "021-022"
EXES = {
    "pt2026": ROOT / "refBinaries" / "Priston_Tale" / "game.exe",
    "bear": ROOT / "refBinaries" / "BearPT" / "game.exe",
}
# Self-test reference: BearPT's own dump of sItem[] (server.exe -dumpitems).
BEAR_CODES = ROOT / "refBinaries" / "BearPT" / "server-dotnet" / "item_codes.txt"
PAT = re.compile(rb"(?<![A-Za-z0-9_])([A-Z]{2}[0-9]{3})\x00")
CATEGORY = re.compile(rb"[A-Za-z][A-Za-z ]{2,20}\x00")


def table(data: bytes) -> dict[str, tuple[int, str]]:
    found: dict[str, tuple[int, str]] = {}
    for m in PAT.finditer(data):
        s = m.start()
        if s < 36 or s + 24 + 16 > len(data):
            continue
        code = struct.unpack_from("<I", data, s - 36)[0]
        group = code >> 24
        if not (1 <= group <= 0x0F) or code & 0xFF:
            continue
        if not CATEGORY.match(data, s + 24):
            continue
        raw = data[s - 32:s].split(b"\x00", 1)[0]
        name = raw.decode("cp949", "replace")
        key = m.group(1).decode()
        found.setdefault(key, (code, name))
    return found


def main() -> int:
    tables = {}
    for tag, path in EXES.items():
        tables[tag] = table(path.read_bytes()) if path.exists() else {}
        if not path.exists():
            print(f"missing {path}", file=sys.stderr)
    codes = sorted(set().union(*[set(t) for t in tables.values()]))
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / "exe-item-table.tsv").open("w", encoding="utf-8", newline="") as f:
        f.write("code\t" + "\t".join(f"{t}_hex\t{t}_name" for t in EXES) + "\n")
        for c in codes:
            cells = []
            for t in EXES:
                if c in tables[t]:
                    hx, nm = tables[t][c]
                    cells += [f"0x{hx:08X}", nm.replace("\t", " ")]
                else:
                    cells += ["", ""]
            f.write(c + "\t" + "\t".join(cells) + "\n")
    sys.stdout.reconfigure(encoding="utf-8")
    for t in EXES:
        by = Counter(c[:2] for c in tables[t])
        print(t, len(tables[t]), " ".join(f"{p}:{n}" for p, n in sorted(by.items())))
    # Self-test: the BearPT game.exe extraction must equal BearPT's own sItem[] dump hex for hex.
    ref = {}
    for line in BEAR_CODES.read_text("latin1").splitlines():
        parts = line.split("\t")
        if not line.startswith("#") and len(parts) >= 3 and parts[2].strip():
            ref[parts[2].strip().upper()] = int(parts[1], 16)
    got = {c: h for c, (h, _) in tables["bear"].items()}
    missing = sorted(set(ref) - set(got))
    extra = sorted(set(got) - set(ref))
    wrong = sorted(c for c in set(ref) & set(got) if ref[c] != got[c])
    ok = not missing and not extra and not wrong
    print(f"SELFTEST bear exe vs item_codes.txt: ref={len(ref)} got={len(got)} missing={len(missing)} "
          f"extra={len(extra)} wrong_hex={len(wrong)} -> {'PASS' if ok else 'FAIL'}")
    if not ok:
        print("  missing:", " ".join(missing[:20]), " extra:", " ".join(extra[:20]), " wrong:", " ".join(wrong[:20]))
    groups = {}
    for c, (hx, _) in tables["pt2026"].items():
        groups.setdefault(c[:2] + "%d" % ((hx >> 16) & 0xFF), hx & 0xFFFF0000)
    print("2026 groups:", " ".join(f"{k}=0x{v:08X}" for k, v in sorted(groups.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
