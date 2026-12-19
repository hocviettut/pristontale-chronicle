"""Phase 031: scan client/server text data for town-invasion traces.

Read-only. Scans text-like files (msg, ini, lua, txt, inf, spm, cht) under the
given roots, decodes each with CP949, UTF-8, UTF-16 and CP1258, and reports
lines that match town-invasion keywords (English, Korean, Vietnamese).
Also reports `.spm` spawn lists of the town maps and `*이벤트코드` monsters.

Usage:
    python -I tools/parity/031/scan_town_event_traces.py [root ...]
Default roots: refBinaries/Priston_Tale, refBinaries/BearPT, server/GameServer.
Output: build/parity/031/town-event-traces.tsv and summary.json.
"""

import json
import os
import re
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
OUT_DIR = os.path.join(REPO, "build", "parity", "031")
TEXT_EXT = {".sin", ".msg", ".ini", ".lua", ".txt", ".inf", ".spm", ".cht", ".spc", ".csv", ".xml"}
DEFAULT_ROOTS = ["refBinaries/Priston_Tale", "refBinaries/BearPT", "server/GameServer"]

KEYWORDS = [
    r"invasion", r"invade", r"\braid\b", r"\bhorde\b", r"town\s*(attack|defen[cs]e|raid)",
    r"monsters?\s+(appear|attack|invad)", r"nightmare",
    "침공", "습격", "침략", "마을\\s*방어", "마을을\\s*공격",
    "xâm lược", "xâm chiếm", "tấn công làng", "tấn công thành", "quái vật xuất hiện",
]
PATTERN = re.compile("|".join(KEYWORDS), re.IGNORECASE)
TOWN_SPM = re.compile(r"^(village-1|village-2|pilai)\.ase\.spm$", re.IGNORECASE)
EVENT_CODE = "*이벤트코드".encode("cp949")
EVENT_INFO = "*이벤트정보".encode("cp949")
NAME_KEY = "*이름".encode("cp949")


def decode(data):
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    for enc in ("utf-8", "cp949", "cp1258"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def scan(root, rows, stats):
    base = os.path.join(REPO, root)
    for dirpath, _dirs, files in os.walk(base):
        for name in files:
            ext = os.path.splitext(name)[1].lower()
            if ext not in TEXT_EXT:
                continue
            path = os.path.join(dirpath, name)
            rel = os.path.relpath(path, REPO).replace("\\", "/")
            with open(path, "rb") as fh:
                data = fh.read()
            stats["files"] += 1
            text = decode(data)
            for lineno, line in enumerate(text.splitlines(), 1):
                if PATTERN.search(line):
                    rows.append(("keyword", rel, lineno, line.strip()[:200]))
            if TOWN_SPM.match(name):
                for lineno, line in enumerate(text.splitlines(), 1):
                    if line.strip().startswith(("*출연자", "*최대동시출현수", "*출현간격", "*출현수")):
                        rows.append(("town-spm", rel, lineno, line.strip()))
            if ext == ".inf" and EVENT_CODE in data:
                lines = data.split(b"\n")
                nm = [x for x in lines if x.strip().startswith(NAME_KEY)][:1]
                info = [x for x in lines if x.strip().startswith(EVENT_INFO)]
                code = [x for x in lines if x.strip().startswith(EVENT_CODE)]
                summary = " | ".join(decode(x).strip() for x in nm + code + info)
                rows.append(("event-code", rel, 0, summary))


def main(argv):
    roots = argv[1:] or DEFAULT_ROOTS
    rows, stats = [], {"files": 0}
    for root in roots:
        scan(root, rows, stats)
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "town-event-traces.tsv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("kind\tfile\tline\ttext\n")
        for kind, rel, lineno, text in rows:
            fh.write(f"{kind}\t{rel}\t{lineno}\t{text.replace(chr(9), ' ')}\n")
    counts = {}
    for kind, rel, _l, _t in rows:
        top = "/".join(rel.split("/")[:2])
        counts.setdefault(kind, {}).setdefault(top, 0)
        counts[kind][top] += 1
    summary = {"roots": roots, "text_files_scanned": stats["files"], "hits": counts}
    with open(os.path.join(OUT_DIR, "summary.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(summary, fh, indent=2, ensure_ascii=False)
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
