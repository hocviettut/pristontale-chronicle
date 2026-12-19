#!/usr/bin/env python3
"""Read-only EN/VI localization coverage audit (Phase 028).

Measures how much player-visible text and art has a Vietnamese (`Language=vi`) counterpart,
and checks hard invariants of the deployed `client/vi/` overlay. It never modifies any file;
it only writes report files when `--out DIR` is given (use a folder under `build/`).

Usage:
    python -I tools/l10n-audit/audit-l10n.py
    python -I tools/l10n-audit/audit-l10n.py --out build/survey/l10n
    python -I tools/l10n-audit/audit-l10n.py --strict      # also fail on any coverage gap

Exit codes:
    0  all invariants PASS (and, with --strict, every gap count is 0)
    1  at least one invariant FAIL (or a gap with --strict)
    2  a required input is missing

Invariants (gate the exit code):
    I1  client/vi/*.tsv parse: UTF-8, no BOM, tab-separated, {} slot parity in patterns.tsv
    I2  client/vi text files (.msg .sin .txt .ini) are UTF-8 without BOM
    I3  every character of VI tsv values and VI text files has a glyph in both VI fonts

Gaps (reported as counts; fail only with --strict):
    G1  client Language/Brazil header strings without a VI translation
    G2  hardcoded client display literals (heuristic) without a VI translation
    G3  server-sent literals (b_ServerMsg.h + Server/ + News/) without a VI translation,
        split into player-visible and GM/debug (heuristic)
    G4  server data text (NPC/monster/item names, NPC chat, Config.ini/Welcome.ini text)
        without a VI translation
    G5  English client text files (.msg .sin .ini .txt) without a client/vi counterpart
    G6  English baked-text sprites without a client/vi counterpart
    G7  non-ASCII (legacy Korean/Portuguese) bytes in English client text files and
        hardcoded client display literals

The translation simulator mirrors source/SrcGame/src/Localization/Localization.cpp
(exact, trimmed, trailing ':' and {} pattern rules, then per-line). Static results are an
approximation: text composed from several draw calls is only caught by a runtime miss log.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys
import unicodedata

ROOT = pathlib.Path(__file__).resolve().parents[2]
CLIENT = ROOT / "client"
VI = CLIENT / "vi"
SERVER = ROOT / "server"
SRC_GAME = ROOT / "source" / "SrcGame" / "src"
SRC_SERVER = ROOT / "source" / "SrcServer" / "src"
HERE = pathlib.Path(__file__).resolve().parent

TEXT_EXT = {".msg", ".sin", ".txt", ".ini"}
IMG_EXT = {".bmp", ".tga", ".png", ".jpg"}
FMT_RE = re.compile(r"%(?:\d+\$)?[-+ 0#]*(?:\d+|\*)?(?:\.(?:\d+|\*))?(?:I64|ll|l|h)?([sdiufoxXcp%])")
SAMPLE = {"s": "Abc", "d": "7", "i": "7", "u": "7", "f": "1.5", "o": "7", "x": "7", "X": "7", "c": "A", "p": "7", "%": "%"}
PATHLIKE_RE = re.compile(r"\.(bmp|tga|png|jpg|wav|smd|smb|inx|ase|txt|ini|dat|sin|msg|dll|exe|fnt|lua|spr|zhoon|npc|inf|cam|sod|chr|war|log|tsv)\b", re.I)
SKIP_CONTEXT_RE = re.compile(
    r"fprintf|OutputDebugString|MAKELOG|LogFile|_RPT|\bprintf\(|sscanf|GetPrivateProfile|WritePrivateProfile|"
    r"lstrcmp|strcmp|stricmp|strstr|strncmp|_strnicmp|rsCompString|fopen|LoadLibrary|GetProcAddress|"
    r"#include|#pragma|CreateFont|RegisterClass|CreateWindow|ShellExecute|RegOpen|RegQuery|sqlcmd|SELECT |INSERT |UPDATE |DELETE "
)
CLIENT_SINK_RE = re.compile(
    r"Draw\w*\(|TextOut|TextLineOut|AddChatBuff|AddTimer|ShowMessage|MessageBox|SetWindowText|printf|lstrcpy|strcpy|"
    r"lstrcat|strcat|Msg|Message|Chat|Notice|Title|Caption|szText|Tooltip|Info"
)
CLIENT_SKIP_RE = re.compile(r"\.read\w*\(|\.write\w*\(|\bfile\.|\bINI\b|\bBip|SetDisconnectFlag|Failed|failed|success")
# Client tree folders that are not client UI: Server/ is server code compiled into both projects (counted
# in G3 from SrcServer), isaocheck is the Clan web transport, Items/items.h names are covered by items.tsv codes.
CLIENT_SKIP_PATHS = ("server/", "tjboy/isaocheck/", "items/items.h")
SERVER_SINK_RE = re.compile(r"szMessage|szChatMessage|szMsg|Notice|TransChatMessage|szText|SendChat|szSodText")
GM_CONTEXT_RE = re.compile(r'rsCompString\("/|AdminMode|getSecurity\(\)|SEC_GAMEMASTER|SEC_ADMINISTRATOR')


# --------------------------------------------------------------------------- translation model
class Translator:
    def __init__(self) -> None:
        self.exact: dict[str, str] = {}
        self.patterns: list[tuple[list[str], list[str], int]] = []

    @staticmethod
    def unescape(raw: str) -> str:
        out, i = [], 0
        while i < len(raw):
            if raw[i] == "\\" and i + 1 < len(raw) and raw[i + 1] in "tnr\\":
                out.append({"t": "\t", "n": "\n", "r": "\r", "\\": "\\"}[raw[i + 1]])
                i += 2
                continue
            out.append(raw[i])
            i += 1
        return "".join(out)

    def load_exact(self, rows: list[list[str]], overwrite: bool) -> None:
        for r in rows:
            if len(r) < 2:
                continue
            k, v = self.unescape(r[0]), self.unescape(r[1])
            if k and v and (overwrite or k not in self.exact):
                self.exact[k] = v

    def load_items(self, rows: list[list[str]]) -> None:
        for r in rows:
            if len(r) < 3:
                continue
            en, vi = self.unescape(r[1]), self.unescape(r[2])
            if en and vi and en not in self.exact:
                self.exact[en] = vi

    def load_patterns(self, rows: list[list[str]]) -> None:
        for r in rows:
            if len(r) < 2:
                continue
            en, vi = self.unescape(r[0]), self.unescape(r[1])
            ep, vp = en.split("{}"), vi.split("{}")
            if len(ep) < 2 or len(ep) != len(vp):
                continue
            lit = sum(len(p) for p in ep)
            if lit < 2:
                continue
            self.patterns.append((ep, vp, lit * 100 - (len(ep) - 1)))
        self.patterns.sort(key=lambda t: -t[2])

    def _exact(self, text: str) -> bool:
        if text in self.exact:
            return True
        core = text.strip(" \t")
        if core != text and core in self.exact:
            return True
        if len(core) > 1 and core.endswith(":") and core[:-1] in self.exact:
            return True
        return False

    def _pattern(self, text: str) -> bool:
        for ep, _vp, _s in self.patterns:
            if not text.startswith(ep[0]) or len(text) < len(ep[0]) + len(ep[-1]):
                continue
            if ep[-1] and not text.endswith(ep[-1]):
                continue
            pos, limit, ok = len(ep[0]), len(text) - len(ep[-1]), True
            for sep in ep[1:-1]:
                found = limit if not sep else text.find(sep, pos)
                if found < 0 or found > limit:
                    ok = False
                    break
                pos = found + len(sep)
            if ok:
                return True
        return False

    def covers(self, text: str) -> bool:
        if not text:
            return True
        if self._exact(text) or self._pattern(text):
            return True
        if "\n" not in text and "\r" not in text:
            return False
        lines = [ln for ln in re.split(r"\r\n|\r|\n", text) if ln.strip()]
        # Runtime translates line by line; count the literal covered only if every non-empty line is.
        return bool(lines) and all(self._exact(ln) or self._pattern(ln) for ln in lines)


# --------------------------------------------------------------------------- helpers
def read_tsv(path: pathlib.Path, problems: list[str]) -> list[list[str]]:
    raw = path.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        problems.append(f"{rel(path)}: UTF-8 BOM")
        raw = raw[3:]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        problems.append(f"{rel(path)}: not UTF-8 ({e})")
        return []
    rows = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line or line.startswith("#"):
            continue
        if "\t" not in line:
            problems.append(f"{rel(path)}:{n}: no tab")
            continue
        rows.append(line.split("\t"))
    return rows


def rel(p: pathlib.Path) -> str:
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return p.as_posix()


def font_codepoints(path: pathlib.Path) -> set[int]:
    return {int(x) for x in re.findall(r"^char id=(\d+)", path.read_text(encoding="utf-8", errors="replace"), re.M)}


def c_literals(data: bytes) -> list[tuple[int, str, str]]:
    """Return (line, decoded literal, source line) for every C string literal outside comments.

    Adjacent literals ("a" "b") are joined. Bytes are decoded as latin-1 so non-ASCII stays visible.
    """
    text = data.decode("latin-1")
    out: list[tuple[int, str, str]] = []
    lines = text.split("\n")
    i, n, line = 0, len(text), 1
    pending: list[str] = []
    pending_line = 0

    def flush() -> None:
        nonlocal pending
        if pending:
            src = lines[pending_line - 1] if 0 < pending_line <= len(lines) else ""
            out.append((pending_line, "".join(pending), src))
            pending = []

    while i < n:
        c = text[i]
        if c == "\n":
            line += 1
            i += 1
            continue
        if text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
            continue
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            seg = text[i : (n if j < 0 else j + 2)]
            line += seg.count("\n")
            i = n if j < 0 else j + 2
            continue
        if c == "'":
            j = i + 1
            while j < n and text[j] != "'" and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            i = j + 1
            continue
        if c == '"':
            j, buf = i + 1, []
            while j < n and text[j] != '"':
                if text[j] == "\\" and j + 1 < n:
                    nx = text[j + 1]
                    if nx == "\n":
                        line += 1
                    elif nx == "\r" and j + 2 < n and text[j + 2] == "\n":
                        line += 1
                        j += 1
                    else:
                        buf.append({"n": "\n", "r": "\r", "t": "\t", '"': '"', "\\": "\\", "'": "'"}.get(nx, "\\" + nx))
                    j += 2
                    continue
                if text[j] == "\n":
                    break
                buf.append(text[j])
                j += 1
            if not pending:
                pending_line = line
            pending.append("".join(buf))
            i = j + 1
            # join with the next literal if only whitespace separates them
            k = i
            while k < n and text[k] in " \t\r\n":
                k += 1
            if k < n and text[k] == '"':
                line += text[i:k].count("\n")
                i = k
                continue
            flush()
            continue
        if pending:
            flush()
        i += 1
    flush()
    return out


def sample_format(s: str) -> str:
    return FMT_RE.sub(lambda m: SAMPLE.get(m.group(1), "7"), s)


def is_display_candidate(s: str) -> bool:
    core = FMT_RE.sub(" ", s).strip()
    if not re.search(r"[A-Za-z]{3,}", core):
        return False
    if core[:1] in "*/#\\" or "\\" in s or "http" in s.lower() or PATHLIKE_RE.search(s):
        return False
    if re.fullmatch(r"[A-Za-z0-9_]+", core) and not re.match(r"[A-Z][a-z]{2,}$", core):
        return False  # identifiers such as OPCODE_X, sinWA1, szName
    return " " in core or bool(re.match(r"[A-Z][a-z]{2,}", core))


def has_high(s: str) -> bool:
    return any(ord(ch) >= 0x80 for ch in s)


def compiled_sources(vcxproj: pathlib.Path) -> set[str]:
    raw = vcxproj.read_bytes().decode("utf-8", errors="replace")
    return {m.replace("\\", "/").lower() for m in re.findall(r'ClCompile Include="([^"]+)"', raw)}


# --------------------------------------------------------------------------- checks
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", help="write summary.json and gap lists into this folder (under build/)")
    ap.add_argument("--strict", action="store_true", help="fail when any gap count is non-zero")
    args = ap.parse_args()

    required = [VI / "strings.tsv", VI / "patterns.tsv", VI / "names.tsv", VI / "npc_chats.tsv", VI / "items.tsv",
                VI / "game" / "Font" / "normal.fnt", VI / "game" / "Font" / "bold.fnt",
                SRC_GAME / "Language" / "Brazil", SRC_SERVER / "Language" / "Brazil", SERVER / "GameServer"]
    missing = [rel(p) for p in required if not p.exists()]
    if missing:
        print("MISSING INPUTS: " + ", ".join(missing))
        return 2

    out_dir = pathlib.Path(args.out).resolve() if args.out else None
    if out_dir and ROOT / "build" not in out_dir.parents and out_dir != ROOT / "build":
        print("--out must be a folder under build/")
        return 2

    results: dict[str, dict] = {}
    gaps: dict[str, list[str]] = {}

    # ---- I1 TSV integrity + translator
    tsv_problems: list[str] = []
    tr = Translator()
    rows = {name: read_tsv(VI / name, tsv_problems) for name in ("strings.tsv", "names.tsv", "npc_chats.tsv", "items.tsv", "patterns.tsv")}
    tr.load_exact(rows["strings.tsv"], True)
    tr.load_exact(rows["names.tsv"], False)
    tr.load_exact(rows["npc_chats.tsv"], False)
    tr.load_items(rows["items.tsv"])
    for n, r in enumerate(rows["patterns.tsv"], 1):
        if r[0].count("{}") != r[1].count("{}") or r[0].count("{}") == 0:
            tsv_problems.append(f"client/vi/patterns.tsv row {n}: {{}} slot mismatch")
    tr.load_patterns(rows["patterns.tsv"])
    results["I1_tsv_integrity"] = {"pass": not tsv_problems, "problems": len(tsv_problems),
                                   "rows": {k: len(v) for k, v in rows.items()}, "exact_keys": len(tr.exact),
                                   "pattern_rules": len(tr.patterns)}
    gaps["I1_tsv_problems"] = tsv_problems

    # ---- I2 VI text encoding, I3 glyphs
    cps = font_codepoints(VI / "game" / "Font" / "normal.fnt") & font_codepoints(VI / "game" / "Font" / "bold.fnt")
    enc_problems: list[str] = []
    glyph_missing: dict[str, int] = {}
    vi_text_files = [p for p in VI.rglob("*") if p.is_file() and p.suffix.lower() in TEXT_EXT]

    def glyph_check(label: str, s: str) -> None:
        for ch in unicodedata.normalize("NFC", s):
            if ch in "\r\n\t" or ord(ch) in cps:
                continue
            key = f"U+{ord(ch):04X}"
            glyph_missing[key] = glyph_missing.get(key, 0) + 1
            if glyph_missing[key] == 1:
                gaps.setdefault("I3_glyph_examples", []).append(f"{key}\t{label}")

    for p in vi_text_files:
        raw = p.read_bytes()
        if raw.startswith(b"\xef\xbb\xbf"):
            enc_problems.append(f"{rel(p)}: BOM")
        try:
            glyph_check(rel(p), raw.decode("utf-8-sig"))
        except UnicodeDecodeError:
            enc_problems.append(f"{rel(p)}: not UTF-8")
    for name in ("strings.tsv", "names.tsv", "npc_chats.tsv", "items.tsv", "patterns.tsv"):
        for r in rows[name]:
            glyph_check(f"client/vi/{name}", Translator.unescape(r[-1]))
    results["I2_vi_text_encoding"] = {"pass": not enc_problems, "files": len(vi_text_files), "problems": len(enc_problems)}
    results["I3_vi_glyphs"] = {"pass": not glyph_missing, "font_glyphs": len(cps), "missing_codepoints": len(glyph_missing)}
    gaps["I2_encoding_problems"] = enc_problems

    # ---- G1 client Language headers
    # Only headers that some file actually #includes (case-insensitive) are compiled; b_ServerMsg.h is
    # server code (counted in G3), so it is left out here.
    include_blob = "\n".join(
        p.read_bytes().decode("latin-1").lower()
        for p in SRC_GAME.rglob("*") if p.suffix.lower() in (".cpp", ".h") and p.is_file()
        and "language/brazil" not in p.relative_to(SRC_GAME).as_posix().lower())
    g1_total, g1_missing, g1_skipped = 0, [], []
    for h in sorted((SRC_GAME / "Language" / "Brazil").glob("*.h")):
        name = h.name.lower()
        if name in ("b_font.h", "b_set_eventspawn.h", "b_servermsg.h") or not re.search(
                r"brazil[\\/]+" + re.escape(name), include_blob):
            g1_skipped.append(h.name)
            continue
        for ln, lit, _src in c_literals(h.read_bytes()):
            if not is_display_candidate(lit):
                continue
            g1_total += 1
            if not tr.covers(sample_format(lit)):
                g1_missing.append(f"{rel(h)}:{ln}\t{lit!r}")
    results["G1_client_language_headers"] = {"candidates": g1_total, "untranslated": len(g1_missing),
                                             "headers_not_compiled_or_server": g1_skipped}
    gaps["G1_client_language_headers"] = g1_missing

    # ---- G2 + G7 hardcoded client literals
    compiled = compiled_sources(SRC_GAME / "priston.vcxproj")
    g2_total, g2_missing, g7_lits = 0, [], []
    per_file: dict[str, int] = {}
    for p in sorted(SRC_GAME.rglob("*")):
        if p.suffix.lower() not in (".cpp", ".h") or not p.is_file():
            continue
        relp = p.relative_to(SRC_GAME).as_posix()
        top = relp.split("/")[0].lower()
        if top in ("language", "library", "localization", "release", "debug"):
            continue
        if p.suffix.lower() == ".cpp" and relp.lower() not in compiled:
            continue
        if relp.lower().startswith(CLIENT_SKIP_PATHS):
            continue
        for ln, lit, src in c_literals(p.read_bytes()):
            if SKIP_CONTEXT_RE.search(src) or not is_display_candidate(lit):
                continue
            if not CLIENT_SINK_RE.search(src) or CLIENT_SKIP_RE.search(src) or lit.endswith("\n"):
                continue
            if has_high(lit):
                g7_lits.append(f"source/SrcGame/src/{relp}:{ln}\t{lit!r}")
                continue
            g2_total += 1
            if not tr.covers(sample_format(lit)):
                g2_missing.append(f"source/SrcGame/src/{relp}:{ln}\t{lit!r}")
                per_file[relp] = per_file.get(relp, 0) + 1
    results["G2_client_hardcoded_literals"] = {"candidates": g2_total, "untranslated": len(g2_missing),
                                               "top_files": dict(sorted(per_file.items(), key=lambda kv: -kv[1])[:15])}
    gaps["G2_client_hardcoded_literals"] = g2_missing

    # ---- G3 server-sent literals
    g3 = {"player_total": 0, "player_untranslated": [], "gm_total": 0, "gm_untranslated": [], "header_total": 0, "header_untranslated": []}
    smsg = SRC_SERVER / "Language" / "Brazil" / "b_ServerMsg.h"
    for ln, lit, _src in c_literals(smsg.read_bytes()):
        if not is_display_candidate(lit):
            continue
        g3["header_total"] += 1
        if not tr.covers(sample_format(lit)):
            g3["header_untranslated"].append(f"{rel(smsg)}:{ln}\t{lit!r}")
    for sub in ("Server", "News"):
        for p in sorted((SRC_SERVER / sub).rglob("*.cpp")):
            data = p.read_bytes()
            src_lines = data.decode("latin-1").split("\n")
            for ln, lit, src in c_literals(data):
                if not SERVER_SINK_RE.search(src) or SKIP_CONTEXT_RE.search(src) or not is_display_candidate(lit):
                    continue
                window = "\n".join(src_lines[max(0, ln - 40) : ln])
                kind = "gm" if GM_CONTEXT_RE.search(window) or lit.lstrip().startswith(">") else "player"
                g3[f"{kind}_total"] += 1
                if not tr.covers(sample_format(lit)):
                    g3[f"{kind}_untranslated"].append(f"{rel(p)}:{ln}\t{lit!r}")
    results["G3_server_sent_literals"] = {
        "b_ServerMsg_candidates": g3["header_total"], "b_ServerMsg_untranslated": len(g3["header_untranslated"]),
        "player_candidates": g3["player_total"], "player_untranslated": len(g3["player_untranslated"]),
        "gm_candidates": g3["gm_total"], "gm_untranslated": len(g3["gm_untranslated"])}
    gaps["G3_server_header"] = g3["header_untranslated"]
    gaps["G3_server_player"] = g3["player_untranslated"]
    gaps["G3_server_gm"] = g3["gm_untranslated"]

    # ---- G4 server data text
    jname = re.compile(r'^\s*\*J_NAME\s+"([^"]+)"', re.I | re.M)
    jchat = re.compile(r'^\s*\*J_CHAT\s+"([^"]+)"', re.I | re.M)
    g4: dict[str, list] = {}
    for label, sub, pat in (("npc_names", "NPC/name", jname), ("monster_names", "Monster/name", jname),
                            ("item_names", "OpenItem/name", jname), ("npc_chats", "NPC/name", jchat)):
        vals = set()
        for z in (SERVER / "GameServer" / sub).glob("*.zhoon"):
            for m in pat.finditer(z.read_bytes().decode("utf-8", errors="replace")):
                v = m.group(1).strip()
                if v and v.lower() not in ("no chat found",):
                    vals.add(v)
        miss = sorted(v for v in vals if not tr.covers(v))
        g4[label] = [len(vals), miss]
    # *BELATRA_TEXT is parsed only by Open_SODConfig("Bellatra\\bellatra.ini") (fileread.cpp, OnSever.cpp
    # rsOpen_SODConfig), so the copy in server/Server/Config.ini is a dead key: reported as info only.
    dead_cfg: list[str] = []
    cfg = SERVER / "Server" / "Config.ini"
    if cfg.is_file():
        for m in re.finditer(rb'^\*(BELATRA_TEXT|BELATRA_TEXT_ERROR)\s+"([^"]*)"', cfg.read_bytes(), re.M):
            dead_cfg.append(f"server/Server/Config.ini *{m.group(1).decode()}\tnon-ASCII={has_high(m.group(2).decode('latin-1'))}")
    gaps["G4_info_dead_config_keys"] = dead_cfg
    cfg_vals: dict[str, str] = {}
    wel = SERVER / "Server" / "Welcome.ini"
    if wel.is_file():
        for n, m in enumerate(re.finditer(rb"^message=(.*?)\r?$", wel.read_bytes(), re.M), 1):
            cfg_vals[f"Welcome.ini message #{n}"] = m.group(1).decode("latin-1")
    cfg_miss = [f"{k}\t(non-ASCII={has_high(v)})" for k, v in cfg_vals.items() if has_high(v) or not tr.covers(v)]
    g4["config_text"] = [len(cfg_vals), cfg_miss]
    results["G4_server_data_text"] = {k: {"total": v[0], "untranslated": len(v[1])} for k, v in g4.items()}
    for k, v in g4.items():
        gaps[f"G4_{k}"] = v[1]

    # ---- G5 text files, G6 sprites, G7 EN text bytes
    vi_index = {p.relative_to(VI).as_posix().lower() for p in VI.rglob("*") if p.is_file()}
    en_text = [p for p in CLIENT.joinpath("image").rglob("*") if p.is_file() and p.suffix.lower() in (".msg", ".sin")]
    for extra in ("image/Sinimage/PetData/PetMessage.txt", "image/clanImage/Help/AutoHelp/LevelUp_Content.ini",
                  "image/clanImage/Help/AutoHelp/LevelSubj.ini"):
        if (CLIENT / extra).is_file():
            en_text.append(CLIENT / extra)
    g5_cat: dict[str, list[int]] = {}
    g5_missing: list[str] = []
    en_glyph_bytes = font_codepoints(CLIENT / "game" / "Font" / "normal.fnt") if (CLIENT / "game" / "Font" / "normal.fnt").is_file() else set()
    g7_files: list[str] = []
    for p in sorted(en_text):
        r = p.relative_to(CLIENT).as_posix()
        cat = "/".join(r.split("/")[:3])
        c = g5_cat.setdefault(cat, [0, 0])
        c[0] += 1
        if r.lower() in vi_index:
            c[1] += 1
        else:
            g5_missing.append(r)
        raw = p.read_bytes()
        bad = sorted({b for b in raw if b >= 0x80})
        if bad:
            no_glyph = [b for b in bad if b not in en_glyph_bytes]
            g7_files.append(f"{r}\thigh_bytes={len(bad)}\tno_en_glyph={len(no_glyph)}")
    results["G5_text_files"] = {"en_files": len(en_text), "missing_vi": len(g5_missing),
                                "by_category": {k: {"en": v[0], "vi": v[1]} for k, v in sorted(g5_cat.items())}}
    gaps["G5_text_files_missing_vi"] = g5_missing

    sprite_set: dict[str, str] = {}
    pui = ROOT / "tools" / "english-survey" / "portuguese-ui.txt"
    if pui.is_file():
        for line in pui.read_text(encoding="utf-8").splitlines():
            if line.strip():
                sprite_set.setdefault(line.strip().replace("\\", "/").lower(), "portuguese-ui")
    for manifest, side_col in ((ROOT / "build" / "phase012" / "deploy-manifest.tsv", True),
                               (ROOT / "build" / "phase024" / "deploy-manifest.tsv", False)):
        if not manifest.is_file():
            continue
        for line in manifest.read_text(encoding="utf-8").splitlines()[1:]:
            cols = line.split("\t")
            if side_col:
                if len(cols) < 2 or cols[0] != "client":
                    continue
                r = cols[1]
            else:
                r = cols[0]
            if pathlib.PurePosixPath(r).suffix.lower() in IMG_EXT:
                sprite_set.setdefault(r.replace("\\", "/").lower(), manifest.parent.name)
    exempt: dict[str, str] = {}
    ex_file = HERE / "sprite-exempt.tsv"
    if ex_file.is_file():
        for line in ex_file.read_text(encoding="utf-8").splitlines():
            if line and not line.startswith("#") and "\t" in line:
                pat, why = line.split("\t", 1)
                exempt[pat.strip().lower()] = why.strip()

    def is_exempt(r: str) -> bool:
        return any(pathlib.PurePosixPath(r).match(pat) for pat in exempt)

    g6_missing, g6_exempt = [], 0
    g6_cat: dict[str, list[int]] = {}
    for r, origin in sorted(sprite_set.items()):
        if is_exempt(r):
            g6_exempt += 1
            continue
        cat = "/".join(r.split("/")[:2])
        c = g6_cat.setdefault(cat, [0, 0])
        c[0] += 1
        if r in vi_index:
            c[1] += 1
        else:
            g6_missing.append(f"{r}\t{origin}")
    results["G6_baked_text_sprites"] = {"en_sprites": len(sprite_set), "exempt_text_free": g6_exempt,
                                        "missing_vi": len(g6_missing),
                                        "by_category": {k: {"en": v[0], "vi": v[1]} for k, v in sorted(g6_cat.items())},
                                        "phase012_manifest_present": (ROOT / "build" / "phase012" / "deploy-manifest.tsv").is_file()}
    gaps["G6_sprites_missing_vi"] = g6_missing

    results["G7_non_ascii"] = {"en_text_files_with_high_bytes": len(g7_files), "client_display_literals_non_ascii": len(g7_lits)}
    gaps["G7_en_text_files"] = g7_files
    gaps["G7_client_literals"] = g7_lits

    # ---- verdict
    inv_pass = all(results[k]["pass"] for k in ("I1_tsv_integrity", "I2_vi_text_encoding", "I3_vi_glyphs"))
    gap_count = (len(g1_missing) + len(g2_missing) + len(g3["header_untranslated"]) + len(g3["player_untranslated"])
                 + sum(len(v[1]) for v in g4.values()) + len(g5_missing) + len(g6_missing))
    verdict = inv_pass and (not args.strict or gap_count == 0)
    results["verdict"] = {"invariants_pass": inv_pass, "gap_total_candidates": gap_count, "strict": args.strict,
                          "result": "PASS" if verdict else "FAIL"}

    for k, v in results.items():
        print(f"{k}: {json.dumps(v, ensure_ascii=False)}")
    print(f"L10N AUDIT {'PASS' if verdict else 'FAIL'} (invariants {'PASS' if inv_pass else 'FAIL'}, "
          f"candidate gaps {gap_count}{', strict' if args.strict else ''})")

    if out_dir:
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "summary.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        for name, items in gaps.items():
            (out_dir / f"{name}.tsv").write_text("\n".join(items) + ("\n" if items else ""), encoding="utf-8")
        print(f"reports written to {rel(out_dir)}")
    return 0 if verdict else 1


if __name__ == "__main__":
    sys.exit(main())
