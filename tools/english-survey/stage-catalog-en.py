"""Stage all English catalog .zhoon files and cleaned NPC files into build/phase012/catalog-en/GameServer/."""
import csv
import hashlib
from pathlib import Path
import re
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
GS = ROOT / "server/GameServer"
BACKUP_GS = ROOT / "build/phase012/backup/server/GameServer"
BEAR_GS = ROOT / "refBinaries/BearPT/GameServer"
CATALOGS = ROOT / "build/phase012/catalogs"
LABEL_PREVIEW = CATALOGS / "label-preview"
OUT = ROOT / "build/phase012/catalog-en/GameServer"

EXCEPTION_NAMES = {
    # 4 review-bom files (leading UTF-8 BOM stripped, clean ASCII *J_NAME).
    "monster/name/0_ma_hauntingplant.zhoon": "Haunting Plant",
    "monster/name/28_cp_omega.zhoon": "Omega",
    "monster/name/boss_dvm_kelvezu.zhoon": "Kelvezu",
    "openitem/name/ec105.zhoon": "Union Core",
    # 5 shared-conflict files resolved to canonical local English display names.
    "monster/name/12_tb_stonegiant.zhoon": "Stone Giant",
    "openitem/name/bi246.zhoon": "Hairtint Potion (T)",
    "openitem/name/gp119.zhoon": "Imperial Crystal",
    "openitem/name/gp120.zhoon": "Hell Crystal",
    "openitem/name/pr307.zhoon": "Red Rune (A)",
}

# 012-19 / 012-20: Remaining Portuguese/Shift-JIS/non-standard catalog display names.
EXTRA_NAMES = {
    "openitem/name/pr407.zhoon": "Red Rune(B)",
    "openitem/name/sp101.zhoon": "Small Songpyeon",
    "openitem/name/sp102.zhoon": "Medium Songpyeon",
    "openitem/name/ws135.zhoon": "Overwhelming Sword",
    "monster/name/boss_58_nf_scoron.zhoon": "Fire Colossus",
    "npc/name/tn-009.zhoon": "Research Buma",
    "npc/name/cl\xe9riga.zhoon": "Priestess",
    "npc/name/pillai-guard2.zhoon": "Pillai Guard",
    # 012-20: 5 Shift-JIS OpenItem .zhoon files + 1 Portuguese NPC name.
    "openitem/name/_uws205_astral sword.zhoon": "Astral Sword",
    "openitem/name/dam104.zhoon": "Apprentice Robe",
    "openitem/name/dam105.zhoon": "Arch Robe",
    "openitem/name/dam106.zhoon": "Mystic Robe",
    "openitem/name/of101.zhoon": "Lucidy Force",
    "npc/name/bcn05.zhoon": "Albus P.W.B Dumbledore",
}

UNLINKED_OPENITEMS = {
    "OpenItem/Uwa120_Minotaur Axe.txt": "Minotaur Axe",
    "OpenItem/UWC120_Extreme Talon.txt": "Extreme Talon",
    "OpenItem/UWH121_Dragon Bone Hammer.txt": "Dragon Bone Hammer",
    "OpenItem/UWM121_Gothic Staff.txt": "Gothic Staff",
    "OpenItem/UWP121_Hellfire Scythe.txt": "Hellfire Scythe",
    "OpenItem/UWS122_Revenge Bow.txt": "Revenge Bow",
    "OpenItem/UWS223_Immortal sword.txt": "Immortal Sword",
    "OpenItem/UWT121_Salamander Javelin.txt": "Salamander Javelin",
}


def orig_gs_file(actual_rel: str) -> Path:
    bak = BACKUP_GS / actual_rel
    return bak if bak.is_file() else GS / actual_rel


def build_case_map(root: Path):
    mapping = {}
    for sub in ("OpenItem", "Monster", "NPC"):
        d = root / sub / "name"
        if d.is_dir():
            for p in d.glob("*.zhoon"):
                rel = p.relative_to(root).as_posix()
                mapping[rel.lower()] = rel
    return mapping


def replace_jname(raw: bytes, new_name: str) -> bytes:
    assert 1 <= len(new_name.encode("ascii")) <= 31, f"Name length invalid: {new_name}"
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    text = raw.decode("latin1")
    lines = text.splitlines(keepends=True)
    replaced = False
    for i, line in enumerate(lines):
        m = re.match(r'^(\s*\*(?:J_NAME|E_NAME)\s+)"([^"]*)"(.*)$', line, re.I | re.S)
        if m:
            lines[i] = f'*J_Name\t\t"{new_name}"\r\n'
            replaced = True
            break
    assert replaced, f"Missing *J_NAME line in {text!r}"
    return "".join(lines).encode("latin1")


def normalize_npc_chat(raw_chat: bytes) -> str:
    txt = raw_chat.decode("ascii", "ignore").replace('"', "'")
    txt = txt.replace("Academia de Witchcraft", "Academy of Witchcraft")
    s = " ".join(txt.split())
    if len(s) > 115:
        cut = s[:115]
        # Prefer complete sentence if long enough.
        for sep in (". ", "! ", "? "):
            idx = cut.rfind(sep)
            if idx >= 45:
                return cut[: idx + 1]
        sp = cut.rfind(" ")
        if sp >= 45:
            return cut[:sp].rstrip(".,;: ") + "..."
        return cut[:112] + "..."
    return s


def extract_bear_npc_chats(bear_npc_map: dict, rel_lower: str) -> list[str]:
    bear_rel = bear_npc_map.get(rel_lower)
    if not bear_rel:
        return []
    raw = (BEAR_GS / bear_rel).read_bytes()
    chats = []
    for m in re.finditer(rb'(?im)^\s*\*[EJ]_CHAT\s+"([^"\r\n]+)"', raw):
        norm = normalize_npc_chat(m.group(1))
        if norm and norm not in chats:
            chats.append(norm)
        if len(chats) >= 8:
            break
    return chats


def clean_npc_zhoon(raw: bytes, bear_npc_map: dict, rel_lower: str) -> bytes:
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    text = raw.decode("latin1")
    m = re.search(r'^\s*\*(?:J_NAME|E_NAME)\s+"([^"]*)"', text, re.M | re.I)
    assert m, f"Missing *J_NAME in {rel_lower}"
    disp_name = m.group(1).encode("ascii").decode("ascii")
    assert 1 <= len(disp_name.encode("ascii")) <= 31, f"Invalid NPC *J_NAME length: {disp_name}"

    out_lines = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("//") and s.isascii():
            out_lines.append(s)
            break
    out_lines.append(f'*J_Name\t\t"{disp_name}"')
    for chat in extract_bear_npc_chats(bear_npc_map, rel_lower):
        out_lines.append(f'*J_Chat\t\t"{chat}"')
    return ("\r\n".join(out_lines) + "\r\n").encode("ascii")


def stage_milter_npc(manifest: list):
    rel = "NPC/milter.npc"
    raw = orig_gs_file(rel).read_bytes()
    lines = raw.splitlines(keepends=True)
    commented = 0
    for i, line in enumerate(lines):
        stripped = line.lstrip()
        # Comment out raw active Korean dialogue lines while keeping raw bytes elsewhere intact.
        if stripped.startswith(b"*\xb4\xeb\xc8\xad"):
            lines[i] = b"//" + line
            commented += 1
    assert commented == 2, f"Expected 2 active Korean lines in milter.npc, got {commented}"
    data = b"".join(lines)
    dest = OUT / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    manifest.append([rel, "(milter.npc)", "cleaned-npc", hashlib.sha256(data).hexdigest()])


def stage_unlinked_openitems(manifest: list):
    for rel, en_name in sorted(UNLINKED_OPENITEMS.items()):
        assert 1 <= len(en_name.encode("ascii")) <= 31, en_name
        raw = orig_gs_file(rel).read_bytes()
        if not re.search(rb"(?im)^\s*\*J_NAME\b", raw):
            lines = raw.splitlines(keepends=True)
            inserted = False
            for i, ln in enumerate(lines):
                if re.match(rb'^\s*\*Name\s+"[^"]*"', ln, re.I):
                    lines.insert(i + 1, f'*J_NAME\t"{en_name}"\r\n'.encode("ascii"))
                    inserted = True
                    break
            assert inserted, f"Missing *Name line in {rel}"
            raw = b"".join(lines)
        dest = OUT / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
        manifest.append([rel, en_name, "unlinked-openitem-012-20", hashlib.sha256(raw).hexdigest()])


def stage_broken_npcs(manifest: list):
    # 1. Fix corrupted *연결파일 path in NPC/Clériga.NPC.
    cleriga_rel = "NPC/Cl\xe9riga.NPC"
    raw = orig_gs_file(cleriga_rel).read_bytes()
    old_link = b'name\\Cl?iga.zhoon'
    new_link = b'name\\Cl\xe9riga.Zhoon'
    if old_link in raw:
        assert raw.count(old_link) == 1, f"Expected 1 corrupted link in {cleriga_rel}"
        raw = raw.replace(old_link, new_link, 1)
    assert new_link in raw, f"Missing repaired link in {cleriga_rel}"
    dest = OUT / cleriga_rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(raw)
    manifest.append([cleriga_rel, "(Cl\xe9riga.NPC)", "fixed-npc-link", hashlib.sha256(raw).hexdigest()])

    # 2. Create missing .zhoon targets for enquete.npc, lake-guard.npc, J_Kadomatsu.npc, J_Zinjya.npc.
    for rel, en_name in (
        ("NPC/name/TN-017.zhoon", "Survey Helper"),
        ("NPC/name/lake-guard.zhoon", "Lake Guard"),
        ("NPC/name/Kadomatsu.zhoon", "Kadomatsu"),
        ("NPC/name/Zinjya.zhoon", "Zinjya"),
    ):
        data = f'*J_Name\t\t"{en_name}"\r\n'.encode("ascii")
        dest = OUT / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        manifest.append([rel, en_name, "new-npc-zhoon-012-20", hashlib.sha256(data).hexdigest()])


def stage_welcome_ini():
    bak = ROOT / "build/phase012/backup/server/Server/Welcome.ini"
    src = bak if bak.is_file() else ROOT / "server/Server/Welcome.ini"
    lines = src.read_bytes().splitlines(keepends=True)
    replaced = False
    for i, ln in enumerate(lines):
        if ln.lstrip().startswith(b"; Configura"):
            lines[i] = b"; Welcome Messages Configuration\r\n"
            replaced = True
            break
    assert replaced, "Expected Portuguese header comment in Welcome.ini"
    data = b"".join(lines)
    dest = OUT.parent / "Server/Welcome.ini"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True, exist_ok=True)

    gs_map = build_case_map(GS)
    bear_map = build_case_map(BEAR_GS)
    with (CATALOGS / "label-preview.csv").open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))

    manifest = []
    seen = set()
    sample_count = exc_count = extra_count = npc_chats_added = 0

    def finalize_entry(actual_rel: str, rel_lower: str, data: bytes, status: str):
        nonlocal npc_chats_added
        if rel_lower in EXTRA_NAMES:
            data = replace_jname(data, EXTRA_NAMES[rel_lower])
        if rel_lower.startswith("npc/name/"):
            data = clean_npc_zhoon(data, bear_map, rel_lower)
            npc_chats_added += len(re.findall(rb'(?im)^\s*\*J_Chat\s+"', data))

        assert not data.startswith(b"\xef\xbb\xbf"), f"BOM remained in {actual_rel}"
        txt = data.decode("latin1")
        m = re.search(r'^\s*\*J_NAME\s+"([^"]*)"', txt, re.M | re.I)
        assert m, f"Missing *J_NAME in {actual_rel}"
        name_bytes = m.group(1).encode("ascii")
        assert 1 <= len(name_bytes) <= 31, f"Invalid *J_NAME length ({len(name_bytes)}) in {actual_rel}: {m.group(1)}"
        for line in txt.splitlines():
            if "j_chat" in line.lower():
                assert "no chat found" not in line.lower(), f"Unquoted No chat found in {actual_rel}: {line}"
                cm = re.match(r'^\s*\*J_Chat\s+"([^"]*)"\s*$', line, re.I)
                assert cm and cm.group(1).isascii(), f"Invalid *J_Chat in {actual_rel}: {line}"

        dest = OUT / actual_rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        manifest.append([actual_rel, m.group(1), status, hashlib.sha256(data).hexdigest()])
        seen.add(rel_lower)

    for row in rows:
        rel_lower = f"{row['kind']}/{row['link']}".lower()
        actual_rel = gs_map[rel_lower]
        src_gs = orig_gs_file(actual_rel)

        if row["status"] == "sample":
            preview_file = LABEL_PREVIEW / actual_rel
            assert preview_file.is_file(), f"Missing sample file: {preview_file}"
            data = preview_file.read_bytes()
            if data.startswith(b"\xef\xbb\xbf"):
                data = data[3:]
            sample_count += 1
        elif rel_lower in EXCEPTION_NAMES:
            data = replace_jname(src_gs.read_bytes(), EXCEPTION_NAMES[rel_lower])
            exc_count += 1
        else:
            raise AssertionError(f"Unhandled status {row}")

        finalize_entry(actual_rel, rel_lower, data, row["status"])

    # Stage additional catalog fixes and any remaining NPC/name/*.zhoon files.
    extra_keys = sorted(set(EXTRA_NAMES) | {k for k in gs_map if k.startswith("npc/name/")})
    for rel_lower in extra_keys:
        if rel_lower in seen:
            continue
        actual_rel = gs_map[rel_lower]
        data = orig_gs_file(actual_rel).read_bytes()
        extra_count += 1
        finalize_entry(actual_rel, rel_lower, data, "extra-012-19")

    stage_milter_npc(manifest)
    stage_unlinked_openitems(manifest)
    stage_broken_npcs(manifest)
    stage_welcome_ini()

    with (OUT.parent / "manifest.tsv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(["path", "display_name", "status", "sha256"])
        writer.writerows(sorted(manifest))

    print(
        f"Staged {len(manifest)} catalog files into {OUT} "
        f"(sample={sample_count}, resolved={exc_count}, extra={extra_count}, "
        f"milter_npc=1, npc_chat_lines={npc_chats_added})"
    )


if __name__ == "__main__":
    main()
