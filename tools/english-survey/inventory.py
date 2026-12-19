"""Read-only localization triage. Reports contain locations and counts, no source text."""
from collections import Counter, defaultdict
import csv
import hashlib
from pathlib import Path
import re
import struct

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build/phase012"
PT = re.compile(r"\b(?:voc[eê]s?|n[aã]o|est[aá]|para|(?<!\.)com|uma?|seu|sua|foi|tem|jogador|senha|conta|personagem|n[ií]vel|pontos|habilidades?|itens|cl[aã]|miss[aã]o|dano|ataque|defesa|vida|tempo|erro|sucesso|comprar|vender|recebeu|precisa|deseja|servidor|aguarde|clique|aperte|inv[aá]lid[oa]|digite|tentar|aumenta|por|sem|ativ[oa]|moedas|favor|morte|alvo)\b|[a-z]{2}(?:ç[ãa]o|ções|ão|ões|ça|ço)\b", re.I)
TOKEN = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', re.S)
FORM = re.compile(r'%(?!%)[-+0 #]*\d*(?:\.\d+)?(?:ll|l|h|I64)?[sdifuoxXc]')


def report(name, columns, rows):
    with (OUT / (name + ".csv")).open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(columns.split())
        writer.writerows(rows)


def strings(data):
    return [m[0] for m in TOKEN.finditer(data) if m[0].startswith('"')]


def headers():
    rows = []
    messages = []
    for side in ("SrcGame", "SrcServer"):
        root = ROOT / "source" / side / "src/Language"
        def read(folder):
            return {p.stem[2:].lower(): p.read_bytes() for p in (root / folder).glob("*.h")}
        br, en = read("Brazil"), read("English")
        def signatures(data):
            clean = re.sub(r'//[^\n]*|/\*.*?\*/', '', data.decode("latin1"), flags=re.S)
            return {key: " ".join(FORM.findall(value)) or "plain"
                    for key, value in re.findall(r'\b(srMsg_\w+)\s*=\s*"([^"\n]*)"', clean)}
        before, after = signatures(br["servermsg"]), signatures(en["servermsg"])
        for key in sorted(before.keys() | after.keys()):
            messages.append([side, key, before.get(key, "missing"), after.get(key, "missing")])
        for name in sorted(br.keys() | en.keys()):
            a, b = [strings(d.get(name, b"").decode("latin1")) for d in (br, en)]
            fmt = lambda items: [FORM.findall(s) for s in items if FORM.search(s)]
            rows.append([side, name, len(a) if name in br else "-", len(b) if name in en else "-",
                         sum("??" in s for s in b), fmt(a) == fmt(b), br.get(name) == en.get(name)])
    report("headers", "tree family brazil_literals english_literals english_double_question same_format_sequence identical", rows)
    report("messages", "tree symbol brazil english", messages)


def sources():
    rows, guards = [], []
    calls = defaultdict(list)
    for p in (ROOT / "source").rglob("*"):
        if p.suffix.lower() not in {".h", ".cpp", ".c", ".hpp", ".inl", ".rc"}:
            continue
        path = p.relative_to(ROOT / "source").as_posix()
        if any(x.lower() in {"library", "mysql", "boost", "luasrc"} for x in p.parts):
            continue
        raw = p.read_bytes()
        try:
            data = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            data = raw.decode("latin1")
        for n, line in enumerate(data.split("\n"), 1):
            if re.match(r"^\s*#\s*(?:if|elif|define)", line):
                for macro in re.findall(r"_LANGUAGE_(?:BRAZIL|ENGLISH|VEITNAM)\w*", line):
                    guards.append([path, n, macro])
        if "/language/" in path.lower():
            continue
        line, start = 1, 0
        for m in TOKEN.finditer(data):
            line += data.count("\n", start, m.start())
            start = m.start()
            if path.startswith("SrcGame/") and m[0][0] == '"':
                value = re.sub(r"[\\/]+", "/", m[0][1:-1].lower()).removeprefix("./")
                if value.startswith(("game/", "image/", "startimage/", "cselect/")):
                    calls[value].append(f"{path}:{line}")
            if PT.search(m[0]):
                rows.append([path, line, "literal" if m[0][0] == '"' else "comment"])
    report("candidates", "file line type", rows)
    report("guards", "file line macro", guards)
    for kind in ("literal", "comment"):
        counts = Counter(p for p, _, k in rows if k == kind)
        print(kind, sum(counts.values()), len(counts), counts.most_common(6))
        print(Counter(p.split("/")[0] for p, _, k in rows if k == kind))
    print(Counter(m for _, _, m in guards))
    return calls


def dimensions(path):
    """Read dimensions only, including legacy headers (smTexture.cpp:1899)."""
    with path.open("rb") as stream:
        header = stream.read(26)
    if len(header) < 26:
        return ""
    if path.suffix.lower() == ".tga":
        if header[:2] == b"G8":
            header = bytes((v - i*i) % 256 for i, v in enumerate(header))
        width, height = struct.unpack_from("<HH", header, 12)
    elif header[:2] in (b"BM", b"A8") and header[14:18] == (40).to_bytes(4, "little"):
        width, height = struct.unpack_from("<ii", header, 18)
    elif header.startswith(b"\x89PNG"):
        width, height = struct.unpack_from(">II", header, 16)
    else:
        return ""
    return f"{width}x{abs(height)}"


def ui(calls):
    reviewed = Path(__file__).with_name("portuguese-ui.txt").read_text(encoding="utf-8")
    portuguese = set(reviewed.lower().splitlines())
    def paths(root):
        for folder in ("game/GUI", "game/Font", "image", "StartImage", "cSelect"):
            for p in (root / folder).rglob("*"):
                if p.is_file() and (folder.startswith("game/") or p.suffix.lower() in
                                    {".bmp", ".tga", ".png", ".jpg", ".dds", ".fnt"}):
                    yield p.relative_to(root).as_posix().lower(), p
    def index(root):
        files = dict(paths(root))
        names = defaultdict(list)
        for path in files:
            names[path.split("/")[-1]].append(path)
        return files, names
    refs = [index(ROOT / "refBinaries" / folder) for folder in ("Priston_Tale", "BearPT")]
    def match(path, p, files, names):
        if path in files:
            q = files[path]
            return ("same" if p.stat().st_size == q.stat().st_size and
                    hashlib.sha256(p.read_bytes()).digest() == hashlib.sha256(q.read_bytes()).digest()
                    else "changed"), path
        choices = names.get(p.name.lower(), [])
        if len(choices) == 1:
            return "name-only", choices[0]
        return ("ambiguous" if choices else "absent"), ""
    rows = []
    for path, p in sorted(paths(ROOT / "client")):
        group = "/".join(path.split("/")[:3]) if path.startswith("game/gui/") else path.split("/")[0]
        if group == "game":
            group = "game/font"
        matches = [match(path, p, *ref) for ref in refs]
        sizes = []
        if group.startswith("game/gui/") or path in portuguese:
            sizes = [dimensions(p)] + [dimensions(files[key]) if key else ""
                                       for (_, key), (files, _) in zip(matches, refs)]
        rows.append([group, path, *(v for pair in matches for v in pair),
                     " | ".join(calls.get(path, [])), "pt" if path in portuguese else "",
                     *(sizes or ["", "", ""])])
    report("ui", "group path priston_status priston_path bear_status bear_path "
           "literal_locations survey_label zero_size priston_size bear_size", rows)
    if missing := portuguese - {row[1] for row in rows}:
        print("Reviewed paths missing from current client", sorted(missing))
    for group in sorted({r[0] for r in rows}):
        subset = [r for r in rows if r[0] == group]
        print(group, len(subset), *[dict(Counter(r[i] for r in subset)) for i in (2, 4)])


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True, parents=True)
    headers()
    ui(sources())
