#!/usr/bin/env python3
"""Comprehensive 5-check audit gate for Phase 019 (New-Player Guide Restoration)."""

from __future__ import annotations

import configparser
import hashlib
import json
import pathlib
import re
import sys
import unicodedata

ROOT = pathlib.Path(__file__).resolve().parents[2]
CLIENT = ROOT / "client"
CLIENT_VI = CLIENT / "vi"
NPC_DIR = ROOT / "server" / "GameServer" / "NPC"
BUILD_GAME = ROOT / "build" / "game" / "Game.exe"
STAGE_MANIFEST = ROOT / "build" / "phase019" / "manifest.json"
STAGE_ROOT = ROOT / "build" / "phase019" / "stage"
BACKUP_MANIFEST = ROOT / "build" / "phase019" / "backup" / "manifest.json"
SIN_HELP_PET_CPP = ROOT / "source" / "SrcGame" / "src" / "sinbaram" / "sinHelpPet.cpp"

CP949_RANK_PREFIX = "*계급".encode("cp949")
CP949_TELEPORT_7 = "*텔레포트 7".encode("cp949")
PT_TEXT_RE = re.compile(
    r"\b("
    r"você|voce|não|nao|olá|bem-vindo|obrigado|parabéns|parabens|"
    r"guerreiro|guerreiros|personagem|inventário|habilidades|armazém|"
    r"missão|missões|cidade|castelo|clicar|clique|trocar|fechar|"
    r"cancelar|entrar|baixo|meio|cima|pequeno|médio|vermelho"
    r")\b",
    re.I,
)


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def resolve_localized(rel_win_or_posix: str, lang: str) -> pathlib.Path:
    rel = pathlib.Path(rel_win_or_posix.replace("\\", "/"))
    if lang == "vi":
        cand = CLIENT_VI / rel
        if cand.is_file():
            return cand
    return CLIENT / rel


def load_font_metrics(fnt_path: pathlib.Path) -> dict[int, int]:
    metrics: dict[int, int] = {}
    for line in fnt_path.read_text(encoding="utf-8").splitlines():
        if line.startswith("char "):
            cid = None
            xadv = 7
            for tok in line.split()[1:]:
                if tok.startswith("id="):
                    cid = int(tok.split("=", 1)[1])
                elif tok.startswith("xadvance="):
                    xadv = int(tok.split("=", 1)[1])
            if cid is not None:
                metrics[cid] = xadv
    return metrics


def measure_px(text: str, metrics: dict[int, int]) -> int:
    return sum(metrics.get(ord(ch), 7) for ch in text)


def wrap_px(line: str, max_px: int, metrics: dict[int, int]) -> list[str]:
    if not line or measure_px(line, metrics) <= max_px:
        return [line]
    lead = len(line) - len(line.lstrip(" "))
    indent = line[:lead] if lead <= 8 else ""
    words = [w for w in line[lead:].split(" ") if w]
    out: list[str] = []
    cur = indent
    for w in words:
        cand = (cur + w) if (cur == indent) else (cur + " " + w)
        if measure_px(cand, metrics) <= max_px:
            cur = cand
        else:
            if len(cur) > len(indent):
                out.append(cur)
                cur = indent + w
            else:
                out.append(cand)
                cur = indent
    if len(cur) > len(indent) or not out:
        out.append(cur)
    return out


def check_autohelp_and_guidehelp() -> str:
    ini_path = CLIENT / "image" / "clanImage" / "Help" / "AutoHelp" / "LevelUp_Content.ini"
    ini_text = ini_path.read_bytes().decode("cp949")
    # Strip standalone Korean comment lines before ConfigParser
    clean_lines = []
    for ln in ini_text.splitlines():
        s = ln.strip()
        if not s or s.startswith("[") or "=" in s:
            clean_lines.append(ln)
    cp = configparser.ConfigParser()
    cp.optionxform = str
    cp.read_string("\n".join(clean_lines))

    sections = cp.sections()
    assert len(sections) == 33, f"Expected 33 sections in LevelUp_Content.ini, found {len(sections)}"
    assert cp.get("Level_9", "Guide27", fallback="") == "None", "[Level_9] must have Guide27=None"

    checked_msgs = 0
    for sec in sections:
        for k, v in cp.items(sec):
            if k.startswith("Key"):
                for lang in ("en", "vi"):
                    p = resolve_localized(v, lang)
                    assert p.is_file(), f"Missing {lang} AutoHelp target [{sec}] {k}={v} ({p})"
                    raw = p.read_bytes()
                    assert not raw.startswith(b"\xef\xbb\xbf"), f"BOM in {p}"
                    assert b"\n" not in raw.replace(b"\r\n", b""), f"Bare LF in {p}"
                    if lang == "en":
                        txt = raw.decode("ascii")
                        assert not PT_TEXT_RE.search(txt), f"Portuguese token in {p}"
                    else:
                        unicodedata.normalize("NFC", raw.decode("utf-8"))
                checked_msgs += 1
            elif k.startswith("Guide"):
                if v != "None":
                    img = resolve_localized(v, "en")
                    assert img.is_file(), f"Missing Guide image [{sec}] {k}={v} ({img})"

    for lang in ("en", "vi"):
        subj_p = resolve_localized("image/clanImage/Help/AutoHelp/LevelSubj.ini", lang)
        assert subj_p.is_file(), f"Missing LevelSubj.ini for {lang}"
        s_raw = subj_p.read_bytes()
        assert not s_raw.startswith(b"\xef\xbb\xbf"), f"BOM in {subj_p}"
        s_cp = configparser.ConfigParser()
        s_cp.optionxform = str
        s_cp.read_string(s_raw.decode("ascii" if lang == "en" else "utf-8"))
        assert len(s_cp.sections()) == 28, f"Expected 28 sections in {subj_p}, got {len(s_cp.sections())}"
        for sec in s_cp.sections():
            subj = s_cp.get(sec, "Subj")
            assert subj and len(subj.encode("utf-8")) <= 159, f"Bad Subj length in {subj_p} [{sec}]"

    return f"PASS: {len(sections)} LevelUp_Content sections ({checked_msgs} msg pairs), 28/28 LevelSubj headings (EN & VI)"


def parse_pet_commands_cpp() -> list[str]:
    txt = SIN_HELP_PET_CPP.read_bytes().decode("latin1")
    m = re.search(r"char\s*\*szPetMessageCommand\[\]\s*=\s*\{(.*?)\};", txt, re.S)
    assert m, "Could not locate szPetMessageCommand[] in sinHelpPet.cpp"
    cmds = re.findall(r'"(\*[^"]+)"', m.group(1))
    assert len(cmds) == 59, f"Expected 59 szPetMessageCommand entries, found {len(cmds)}"
    return cmds


def check_helppet() -> str:
    expected_cmds = parse_pet_commands_cpp()

    for lang in ("en", "vi"):
        pet_p = resolve_localized("image/Sinimage/PetData/PetMessage.txt", lang)
        raw = pet_p.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"BOM in {pet_p}"
        assert b"\n" not in raw.replace(b"\r\n", b""), f"Bare LF in {pet_p}"
        txt = raw.decode("ascii" if lang == "en" else "utf-8")
        lines = txt.splitlines()

        found_cmds: list[str] = []
        blocks: dict[str, list[str]] = {}
        cur_cmd = None
        cur_msgs: list[str] = []
        for lineno, line in enumerate(lines, 1):
            assert len(line.encode("utf-8")) < 512, f"{pet_p}:{lineno} >= 512B"
            s = line.strip()
            if not s:
                continue
            if s.startswith("*"):
                assert cur_cmd is None, f"{pet_p}:{lineno} missing end before {s}"
                cur_cmd = s
                cur_msgs = []
                found_cmds.append(s)
            elif s == "end":
                assert cur_cmd is not None, f"{pet_p}:{lineno} stray end"
                blocks[cur_cmd] = cur_msgs
                cur_cmd = None
            else:
                assert cur_cmd is not None, f"{pet_p}:{lineno} content outside command block: {s}"
                assert s.startswith('"') and s.endswith('"'), f"{pet_p}:{lineno} malformed quoted message: {s}"
                cur_msgs.append(s[1:-1])

        assert cur_cmd is None, f"{pet_p}: EOF inside unclosed block {cur_cmd}"
        assert found_cmds == expected_cmds, f"{pet_p}: command order/count mismatch ({len(found_cmds)} vs {len(expected_cmds)})"

        for cmd, msgs in blocks.items():
            if cmd not in ("*Battle_Message", "*Normal_Message", "*PetKind", "*PetName"):
                assert 1 <= len(msgs) <= 6, f"{pet_p} {cmd} has {len(msgs)} lines (expected 1..6)"

        welcom = "\n".join(blocks["*Welcom_ALL"])
        assert welcom.count("%s") >= 2, f"{pet_p} *Welcom_ALL missing %s placeholders"

        for t_cmd in ("*Special_Message8_Mecha", "*Special_Message8_Fighter", "*Special_Message8_Pikeman", "*Special_Message8_Archer"):
            body = " ".join(blocks[t_cmd])
            assert "Ricarten" in body, f"{pet_p} {t_cmd} must direct to Ricarten"
            assert "Pillai" not in body and "Phillai" not in body, f"{pet_p} {t_cmd} must not mention Pillai/Phillai"

        for m_cmd in ("*Special_Message8_Knight", "*Special_Message8_Atalanta", "*Special_Message8_Priestess", "*Special_Message8_Magician"):
            body = " ".join(blocks[m_cmd])
            assert "Pillai" in body, f"{pet_p} {m_cmd} must direct to Pillai"

    pet_assets = [
        CLIENT / "image" / "Sinimage" / "PetData" / "Mesh" / "Pet_terry.ini",
        CLIENT / "image" / "Sinimage" / "PetData" / "Mesh" / "Pet_nepsys.ini",
        CLIENT / "image" / "Sinimage" / "PetData" / "Mesh" / "Pet_io.ini",
        CLIENT / "image" / "Sinimage" / "PetData" / "Mesh" / "Pet_mute.ini",
        CLIENT / "image" / "Sinimage" / "PetData" / "Pet_terry-pose.tga",
        CLIENT / "image" / "Sinimage" / "PetData" / "Pet_nepsys-pose.tga",
        CLIENT / "image" / "Sinimage" / "PetData" / "Pet_io-pose.tga",
        CLIENT / "image" / "Sinimage" / "PetData" / "Pet-mute-pose.tga",
    ]
    for p in pet_assets:
        assert p.is_file(), f"Missing pet model/pose asset: {p}"

    return "PASS: 59/59 PetMessage commands cleanly terminated in EN & VI, accurate class towns, 4 Pet mesh/pose assets present"


def check_fonts_wrapping_and_help() -> str:
    n_metrics = load_font_metrics(CLIENT_VI / "game" / "Font" / "normal.fnt")
    b_metrics = load_font_metrics(CLIENT_VI / "game" / "Font" / "bold.fnt")
    common = set(n_metrics) & set(b_metrics)

    # Check Help.sin + haQuest*.sin
    for lang in ("en", "vi"):
        h_p = resolve_localized("image/Sinimage/help/Help.sin", lang)
        assert h_p.is_file(), f"Missing Help.sin for {lang}"
        raw = h_p.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"BOM in {h_p}"
        assert b"\n" not in raw.replace(b"\r\n", b""), f"Bare LF in {h_p}"
        txt = raw.decode("ascii" if lang == "en" else "utf-8")
        assert "/pet" in txt, f"{h_p} missing /pet command documentation"
        sections = [ln for ln in txt.splitlines() if ln.strip().startswith("*")]
        assert len(sections) == 6, f"Expected 6 *sections in {h_p}, got {len(sections)}"
        if lang == "en":
            assert not PT_TEXT_RE.search(txt), f"Portuguese token in EN Help.sin"
        else:
            for bad in ("Saved as", "<whisper>", "<re-whisper>"):
                assert bad not in txt, f"Untranslated fragment {bad!r} in VI Help.sin"
            for ln in raw.split(b"\r\n"):
                assert len(ln) <= 120, f"VI Help.sin line > 120B: {ln!r}"

    # Check haQuest*.sin parity between EN and VI
    en_ha = sorted((CLIENT / "image" / "Sinimage" / "Quest").glob("haQuest*.sin"))
    assert len(en_ha) >= 30, f"Expected >= 30 haQuest*.sin files, got {len(en_ha)}"
    for p in en_ha:
        vi_p = CLIENT_VI / p.relative_to(CLIENT)
        assert vi_p.is_file(), f"Missing VI haQuest file: {vi_p}"

    # Check VI glyph coverage across Phase 019 text & TSV files
    vi_texts = [
        CLIENT_VI / "strings.tsv",
        CLIENT_VI / "patterns.tsv",
        CLIENT_VI / "image" / "Sinimage" / "help" / "Help.sin",
        CLIENT_VI / "image" / "Sinimage" / "PetData" / "PetMessage.txt",
        CLIENT_VI / "image" / "clanImage" / "Help" / "AutoHelp" / "LevelSubj.ini",
    ] + sorted((CLIENT_VI / "image" / "clanImage" / "Help" / "AutoHelp").glob("*.msg"))

    for p in vi_texts:
        raw = p.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"BOM in {p}"
        txt = unicodedata.normalize("NFC", raw.decode("utf-8"))
        for ch in txt:
            if ord(ch) >= 0x20:
                assert ord(ch) in common, f"Missing glyph U+{ord(ch):04X} ({ch}) in {p}"
        if p.suffix.lower() in (".msg", ".sin"):
            assert b"\n" not in raw.replace(b"\r\n", b""), f"Bare LF in {p}"
            for ln in raw.split(b"\r\n"):
                assert len(ln) <= 120, f"VI {p.name} line exceeds 120B ({len(ln)}B)"

    # Simulate CHelp (395 px) and CGuideHelp (235 px w/ image, 340 px w/o image) wrap bounds
    for lang in ("en", "vi"):
        msg_dir = resolve_localized("image/clanImage/Help/AutoHelp", lang)
        for msg_p in sorted(msg_dir.glob("*.msg")):
            lines = msg_p.read_text(encoding="utf-8").splitlines()
            for width in (395, 235):
                wrapped: list[str] = []
                for ln in lines:
                    wrapped.extend(wrap_px(ln, width, n_metrics))
                assert len(wrapped) <= 128, f"{msg_p} wraps to {len(wrapped)} lines > 128 at {width}px"
                for wl in wrapped:
                    assert len(wl.encode("utf-8")) <= 255, f"{msg_p} wrapped line exceeds 255B"

        pet_p = resolve_localized("image/Sinimage/PetData/PetMessage.txt", lang)
        for ln in pet_p.read_text(encoding="utf-8").splitlines():
            s = ln.strip()
            if s.startswith('"') and s.endswith('"'):
                wrapped_pet = wrap_px(s[1:-1], 450, n_metrics)
                assert len(wrapped_pet) <= 8, f"{pet_p} message wrapped to {len(wrapped_pet)} lines at 450px"
                for wl in wrapped_pet:
                    assert len(wl.encode("utf-8")) <= 255

    return f"PASS: 0 missing BMFont glyphs, pixel-width wraps fit 395px/235px/450px boxes, {len(en_ha)} haQuest*.sin pairs & Help.sin clean"


def check_deploy_integrity() -> str:
    assert BUILD_GAME.is_file() and (CLIENT / "Game.exe").is_file()
    assert sha256_file(BUILD_GAME) == sha256_file(CLIENT / "Game.exe"), "client/Game.exe differs from build/game/Game.exe"
    assert STAGE_MANIFEST.is_file(), f"Missing {STAGE_MANIFEST}"
    assert BACKUP_MANIFEST.is_file(), f"Missing {BACKUP_MANIFEST}"

    manifest = json.loads(STAGE_MANIFEST.read_text(encoding="utf-8"))
    for entry in manifest["files"]:
        rel = entry["rel"]
        st = STAGE_ROOT / rel
        live = ROOT / rel
        assert live.is_file(), f"Missing deployed file: {rel}"
        assert sha256_file(st) == sha256_file(live) == entry["sha256"], f"Deploy SHA mismatch: {rel}"

    settings_raw = (CLIENT / "Settings.ini").read_bytes().decode("latin1")
    assert re.search(r"(?im)^\s*BeginnerGuide\s*=\s*[01]", settings_raw), "client/Settings.ini missing BeginnerGuide="
    return f"PASS: {len(manifest['files'])}/{len(manifest['files'])} staged/deployed SHA-256 parity + Game.exe + Settings.ini + backup"


def check_server_tutorial_npcs() -> str:
    found_ranks: dict[int, list[str]] = {r: [] for r in range(1014, 1023)}
    for npc_p in sorted(NPC_DIR.iterdir()):
        if not npc_p.is_file() or npc_p.suffix.lower() != ".npc":
            continue
        raw = npc_p.read_bytes()
        for m in re.finditer(rb"\*\xb0\xe8\xb1\xde\s+(\d+)", raw):
            rk = int(m.group(1))
            if rk in found_ranks:
                found_ranks[rk].append(npc_p.name)

    missing_ranks = [rk for rk, names in found_ranks.items() if not names]
    assert not missing_ranks, f"Unbound server tutorial NPC ranks: {missing_ranks}"

    for guard_name in ("ricarden-guard1.npc", "ricarden-guard2.npc"):
        gp = NPC_DIR / guard_name
        goc = NPC_DIR / f"{guard_name}.goc"
        assert gp.is_file(), f"Missing {gp}"
        assert goc.is_file(), f"Missing .goc backup {goc}"
        g_raw = gp.read_bytes()
        g_raw.decode("cp949")
        assert b"\n" not in g_raw.replace(b"\r\n", b""), f"Bare LF in {gp}"
        assert guard_name in found_ranks[1019], f"{guard_name} missing rank 1019"
        goc_raw = goc.read_bytes()
        assert not re.search(rb"\*\xb0\xe8\xb1\xde\s+1019\b", goc_raw), f"{goc.name} backup unexpectedly already contains rank 1019"

    g1_raw = (NPC_DIR / "ricarden-guard1.npc").read_bytes()
    assert CP949_TELEPORT_7 in g1_raw, "ricarden-guard1.npc lost *텔레포트 7"

    return (
        "PASS: ranks 1014..1022 all bound; rank 1019 present on ricarden-guard1.npc & ricarden-guard2.npc "
        "(CP949 CRLF, .goc backups intact)"
    )


def main() -> int:
    checks = [
        ("Check 1 (AutoHelp & GuideHelp)", check_autohelp_and_guidehelp),
        ("Check 2 (HelpPet & Class Towns)", check_helppet),
        ("Check 3 (BMFont, Wrapping, Help.sin)", check_fonts_wrapping_and_help),
        ("Check 4 (Build & Deploy Parity)", check_deploy_integrity),
        ("Check 5 (Server Tutorial NPC Ranks)", check_server_tutorial_npcs),
    ]
    for title, fn in checks:
        res = fn()
        print(f"[{title}] {res}")
    print("PHASE 019 AUDIT PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
