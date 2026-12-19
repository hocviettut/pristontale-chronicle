"""Phase 023 event parity survey (read-only).

Usage: python -I tools/parity/020-023/survey-023.py
Writes TSV reports to build/parity/020-023/ and prints a summary:
  023-event-directives.tsv  *EVENT_* directives parsed by World.exe, config value, use sites
  023-event-dispatch.tsv    OPCODE_WING_NPC WParam cases (client) vs NPC *퀘스트이벤트 values
  023-event-npcs.tsv        event-related NPC records and placements (ZeroPT, BearPT)
  023-dialog-paths.tsv      literal .sin/.msg paths in SrcGame and where they resolve
Never prints server/database.conf or any credential: only *EVENT_* lines of Config.ini are read.
"""
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import npcsurvey as S  # noqa: E402

SRV = S.ROOT / "source" / "SrcServer" / "src"
GAME = S.ROOT / "source" / "SrcGame" / "src"
CONFIG = S.ROOT / "server" / "Server" / "Config.ini"
BEAR_INI = S.ROOT / "refBinaries" / "BearPT" / "server.ini"


def cpp_files(base):
    return [p for p in base.rglob("*") if p.suffix.lower() in (".cpp", ".h") and p.is_file()]


def directives():
    """Map *EVENT_* directive -> rsServerConfig field(s) from fileread.cpp."""
    text = (SRV / "fileread.cpp").read_bytes().decode("cp949", "replace")
    out = {}
    for m in re.finditer(r'"\*(EVENT_[A-Z0-9_]+)"', text):
        window = text[m.end():m.end() + 900]
        nxt = re.search(r'"\*[A-Z_]+"', window)
        if nxt:
            window = window[:nxt.start()]
        fields = sorted(set(re.findall(r"rsServerConfig\.(\w+)", window)))
        out.setdefault(m.group(1), fields)
    return out


def config_values(path):
    vals = {}
    if not path.is_file():
        return vals
    for line in path.read_bytes().decode("cp949", "replace").splitlines():
        m = re.match(r"\s*(//)?\s*\*(EVENT_[A-Z0-9_]+)\s*(.*)", line)
        if m:
            key = m.group(2)
            vals[key] = ("disabled:" if m.group(1) else "") + " ".join(m.group(3).split()) or "on"
    return vals


def use_sites(fields, files):
    sites = defaultdict(list)
    for p in files:
        try:
            lines = p.read_bytes().decode("cp949", "replace").splitlines()
        except OSError:
            continue
        for i, line in enumerate(lines, 1):
            for f in fields:
                if re.search(r"\b" + re.escape(f) + r"\b", line) and "fileread.cpp" not in p.name:
                    sites[f].append(f"{p.relative_to(S.ROOT).as_posix()}:{i}")
    return sites


def dispatch_cases():
    text = (GAME / "netplay.cpp").read_bytes().decode("cp949", "replace")
    start = text.index("case OpCode::OPCODE_WING_NPC:")
    block = text[start:start + 4000]
    lp, wp = block.split("switch(lpTransCommand->WParam)", 1)
    lcases = dict(re.findall(r"case (\d+):\s*\n\s*(\w+)\(", lp))
    wcases = {}
    for m in re.finditer(r"case (\d+):((?:\s*case \d+:)*)\s*\n\s*([\w.]+)\(", wp.split("break;\n\t\t}", 1)[0] + "break;"):
        for c in [m.group(1)] + re.findall(r"\d+", m.group(2)):
            wcases[c] = m.group(3)
    line = text[:start].count("\n") + 1
    return lcases, wcases, line


def dialog_paths():
    pat = re.compile(r'"((?:image|Image)\\\\[^"]+?\.(?:sin|msg))"', re.I)
    refs = defaultdict(set)
    for p in cpp_files(GAME):
        try:
            text = p.read_bytes().decode("cp949", "replace")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            for m in pat.finditer(line):
                refs[m.group(1).replace("\\\\", "/")].add(f"{p.relative_to(S.ROOT).as_posix()}:{i}")
    return refs


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    S.OUT.mkdir(parents=True, exist_ok=True)

    # 1. Directives.
    d = directives()
    cfg, bcfg = config_values(CONFIG), config_values(BEAR_INI)
    files = cpp_files(SRV)
    sites = use_sites(sorted({f for fs in d.values() for f in fs}), files)
    rows = []
    for k, fs in sorted(d.items()):
        uses = sorted({s for f in fs for s in sites.get(f, [])})
        rows.append([k, ",".join(fs), cfg.get(k, "-"), bcfg.get(k, "-"), len(uses), " ".join(uses[:12])])
    S.write_tsv(S.OUT / "023-event-directives.tsv",
                ["directive", "fields", "zero_config", "bear_server_ini", "n_use_sites", "use_sites(first 12)"], rows)

    # 2. Dispatch.
    zero, bear = S.load_npcs(S.ZERO), S.load_npcs(S.BEAR)
    zplace, bplace = defaultdict(list), defaultdict(list)
    for side, rows_spc, tgt in (("zero", S.load_spc(S.ZERO), zplace), ("bear", S.load_spc(S.BEAR), bplace)):
        for mp, slot, key, raw, name, x, y, z in rows_spc:
            tgt[key].append(f"{mp.split('.')[0]}#{slot}")
    lcases, wcases, line = dispatch_cases()

    def npcs_with(cat, prefix):
        out = defaultdict(list)
        for r in cat.values():
            for s in r["services"]:
                if s.startswith(prefix):
                    out[s.split("=", 1)[1] if "=" in s else "default"].append(r["file"])
        return out
    zq, bq = npcs_with(zero, "quest-event"), npcs_with(bear, "quest-event")
    zw, bw = npcs_with(zero, "wing-quest"), npcs_with(bear, "wing-quest")
    drows = []
    for c in sorted(set(wcases) | set(zq) | set(bq) | {"1"}, key=lambda x: (not x.isdigit(), int(x) if x.isdigit() else 0)):
        drows.append(["WParam", c, wcases.get(c, "-"), ",".join(zq.get(c, []) + zw.get(c, [])) or "-",
                      ",".join(bq.get(c, []) + bw.get(c, [])) or "-"])
    zt, bt = npcs_with(zero, "teleport"), npcs_with(bear, "teleport")
    for c in sorted(set(lcases) | set(zt) | set(bt)):
        drows.append(["LParam(teleport)", c, lcases.get(c, "-"), ",".join(zt.get(c, [])) or "-", ",".join(bt.get(c, [])) or "-"])
    S.write_tsv(S.OUT / "023-event-dispatch.tsv",
                ["packet_field", "value", f"client_handler(netplay.cpp:{line})", "zero_npcs", "bear_npcs"], drows)

    # 3. Event NPCs.
    erows = []
    keys = ("quest-event", "event-npc", "event-code", "event-info", "star-point", "event-gift", "polling", "wing-quest")
    for side, cat, place in (("zero", zero, zplace), ("bear", bear, bplace)):
        for k, r in cat.items():
            ev = [s for s in r["services"] if s.startswith(keys)]
            if ev:
                erows.append([side, r["file"], r.get("label_name", ""), ";".join(ev), ";".join(place.get(k, [])) or "UNPLACED"])
    S.write_tsv(S.OUT / "023-event-npcs.tsv", ["side", "file", "label", "event_services", "placements"], erows)

    # 4. Dialog paths.
    refs = dialog_paths()
    prow = []
    for path, where in sorted(refs.items()):
        hit = lambda base: int(S.find_ci(base, path) is not None)
        prow.append([path, hit(S.CLIENT), hit(S.CLIENT / "vi"), hit(S.BEAR_CLIENT), hit(S.PT2026), " ".join(sorted(where)[:4])])
    S.write_tsv(S.OUT / "023-dialog-paths.tsv", ["path", "client", "client_vi", "bear", "pt2026", "referenced_at"], prow)

    print("event directives:", len(d), "set in Config.ini:", {k: v for k, v in cfg.items()})
    print("directives with no use site outside fileread.cpp:", [r[0] for r in rows if r[4] == 0])
    print("client WParam cases:", wcases)
    print("client LParam (teleport) cases:", lcases)
    print("zero quest-event:", dict(zq), "bear quest-event:", dict(bq))
    print("zero teleport:", dict(zt), "bear teleport:", dict(bt))
    miss = [r for r in prow if not r[1]]
    print("literal dialog paths:", len(prow), "missing in client:", len(miss))
    for r in miss:
        print("  ", r[0], "client_vi", r[2], "bear", r[3], "2026", r[4])
    print("outputs in", S.OUT)


if __name__ == "__main__":
    main()
