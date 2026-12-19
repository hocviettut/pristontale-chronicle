#!/usr/bin/env python3
"""Stage Phase 019 artifacts into build/phase019/stage/ and write build/phase019/manifest.json.

Stages:
- Compiled client/Game.exe from build/game/Game.exe
- Updated EN beginner guide/pet/help files under client/
- Changed VI localized files synced from build/phase014/stage/vi/
- Server tutorial Quest D NPCs (ricarden-guard1.npc & ricarden-guard2.npc) with *계급 1019 (D048/D049)
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
BUILD_GAME = ROOT / "build" / "game" / "Game.exe"
CLIENT = ROOT / "client"
STAGE_VI = ROOT / "build" / "phase014" / "stage" / "vi"
NPC_DIR = ROOT / "server" / "GameServer" / "NPC"

STAGE_ROOT = ROOT / "build" / "phase019" / "stage"
MANIFEST_PATH = ROOT / "build" / "phase019" / "manifest.json"

CP949_RANK_1019 = "*계급 1019\r\n".encode("cp949")
CP949_LEVEL_100_LINE = "*레벨\t\t100\r\n".encode("cp949")


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def write_stage_bytes(rel: str, data: bytes) -> pathlib.Path:
    dst = STAGE_ROOT / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(data)
    return dst


def write_stage_ascii(rel: str, text: str) -> pathlib.Path:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not normalized.endswith("\n"):
        normalized += "\n"
    crlf = normalized.replace("\n", "\r\n")
    return write_stage_bytes(rel, crlf.encode("ascii"))


def stage_levelup_content_ini() -> bytes:
    src = CLIENT / "image" / "clanImage" / "Help" / "AutoHelp" / "LevelUp_Content.ini"
    raw = src.read_bytes()
    needle = b"[Level_9]\r\nKey25=image\\\\clanImage\\\\Help\\\\AutoHelp\\\\26.msg\r\nGuide26=image\\\\Sinimage\\\\help\\\\GHI-C07.tga\r\n"
    if b"Guide27=" in raw.split(b"[Level_9]", 1)[1].split(b"[", 1)[0]:
        return raw
    replacement = needle + b"Guide27=None\r\n"
    assert raw.count(needle) == 1, "Expected [Level_9] block once in LevelUp_Content.ini"
    return raw.replace(needle, replacement, 1)


def stage_en_pet_message() -> bytes:
    src = CLIENT / "image" / "Sinimage" / "PetData" / "PetMessage.txt"
    txt = src.read_bytes().decode("ascii")
    replacements = [
        ('"Yap~ It\'s my ATK" or "HP~"', '"Yap~ It\'s my ATK or HP~"'),
        ('"Oh!  When would I become a real Dragon?\'', '"Oh!  When would I become a real Dragon?"'),
        ('"It is a good day to get great item, isn\'t it?\'', '"It is a good day to get great item, isn\'t it?"'),
        ('"You can associate with other players enjoying the hunting.', '"You can associate with other players enjoying the hunting."'),
        ('"and you can do Mixture of your equipments to be strengthened.', '"and you can do Mixture of your equipments to be strengthened."'),
        ('"Fie defense and ATK POW, use one- handed weapon."', '"For defense and ATK POW, use a one-handed weapon."'),
        (
            '"When your level is over 20, the Skill Master in Phillai will help you to Rank up to higher class."',
            '"When your level is over 20, the Skill Master in Ricarten will help you to Rank up to higher class."',
        ),
        ('"This is Phillai town, it\'s located North of Priston Land."', '"This is Pillai town, it\'s located North of Priston Land."'),
        ('"The Knight manily uses Sword"', '"The Knight mainly uses Sword."'),
        ('in Phillai will help you', 'in Pillai will help you'),
    ]
    for old, new in replacements:
        assert old in txt, f"Expected pattern not found in PetMessage.txt: {old}"
        txt = txt.replace(old, new)
    lines = txt.replace("\r\n", "\n").splitlines()
    return ("\r\n".join(lines) + "\r\n").encode("ascii")


def stage_npc_rank_1019(npc_name: str) -> bytes:
    goc_path = NPC_DIR / f"{npc_name}.goc"
    live_path = NPC_DIR / npc_name
    src_path = goc_path if goc_path.is_file() else live_path
    raw = src_path.read_bytes()

    # Decode check ensures source file is clean CP949 CRLF
    raw.decode("cp949")
    assert b"\n" not in raw.replace(b"\r\n", b""), f"{npc_name} contains bare LF"

    if CP949_RANK_1019 in raw:
        return raw

    assert raw.count(CP949_LEVEL_100_LINE) == 1, f"{npc_name}: expected exact *레벨\\t\\t100 line"
    return raw.replace(CP949_LEVEL_100_LINE, CP949_LEVEL_100_LINE + CP949_RANK_1019, 1)


def main() -> int:
    if not BUILD_GAME.is_file():
        raise FileNotFoundError(f"Compiled binary missing: {BUILD_GAME}")
    if not STAGE_VI.is_dir():
        raise FileNotFoundError(f"Phase 014 VI stage missing: {STAGE_VI}")

    if STAGE_ROOT.exists():
        shutil.rmtree(STAGE_ROOT)
    STAGE_ROOT.mkdir(parents=True, exist_ok=True)

    staged_entries: list[dict[str, str]] = []

    def record(rel: str, dst: pathlib.Path, source_desc: str) -> None:
        staged_entries.append(
            {
                "rel": rel.replace("\\", "/"),
                "sha256": sha256_file(dst),
                "size": str(dst.stat().st_size),
                "source": source_desc,
            }
        )

    # 1. Compiled Game.exe
    dst_exe = write_stage_bytes("client/Game.exe", BUILD_GAME.read_bytes())
    record("client/Game.exe", dst_exe, "build/game/Game.exe")

    # 2. English AutoHelp / GuideHelp / HelpPet / Help.sin
    dst_ini = write_stage_bytes("client/image/clanImage/Help/AutoHelp/LevelUp_Content.ini", stage_levelup_content_ini())
    record("client/image/clanImage/Help/AutoHelp/LevelUp_Content.ini", dst_ini, "LevelUp_Content.ini (+Guide27=None)")

    msg_0_1 = (
        "We have provided you with a basic weapon.\n"
        "It is not a very fancy or strong weapon, but it is very useful.\n"
        "You will obtain stronger weapons gradually by hunting monsters.\n"
        "Why don't we have a look around town first?\n"
    )
    record("client/image/clanImage/Help/AutoHelp/0_1.msg", write_stage_ascii("client/image/clanImage/Help/AutoHelp/0_1.msg", msg_0_1), "EN AutoHelp 0_1.msg")

    msg_0_2 = (
        "We have provided you with basic armor.\n"
        "This armor will help improve your defense.\n"
        "Now let's go hunting!\n"
        "If you are in Ricarten Town, go to the north-east exit\n"
        "of town, or if you are in Pillai, go to the warp gate\n"
        "located in the southern part of town to reach the\n"
        "beginner hunting fields.\n"
    )
    record("client/image/clanImage/Help/AutoHelp/0_2.msg", write_stage_ascii("client/image/clanImage/Help/AutoHelp/0_2.msg", msg_0_2), "EN AutoHelp 0_2.msg")

    msg_1 = (
        "Welcome to the world of 'PristonTale'.\n"
        "You are currently in Pillai, a town located in the\n"
        "northern part of the Priston land. In Pillai, you can\n"
        "find blacksmiths and shops where you can purchase\n"
        "hunting equipment and other necessary items.\n"
        "This is a good place for novice players.\n"
        "Please take time to look around and talk\n"
        "to other folks here.\n"
    )
    record("client/image/clanImage/Help/AutoHelp/1.msg", write_stage_ascii("client/image/clanImage/Help/AutoHelp/1.msg", msg_1), "EN AutoHelp 1.msg")

    dst_pet = write_stage_bytes("client/image/Sinimage/PetData/PetMessage.txt", stage_en_pet_message())
    record("client/image/Sinimage/PetData/PetMessage.txt", dst_pet, "EN PetMessage.txt")

    help_sin_en = (
        "\n"
        "*Keyboard\n"
        "1, 2, 3 : Use items placed in the short-cut inventory.\n"
        "   W    : Toggle between weapon sets.\n"
        "   E    : Toggle between inventory tabs.\n"
        "   R    : Toggle between Run/Walk modes.\n"
        "   S    : Open or close Skill window.\n"
        "   C    : Open or close Character Information window.\n"
        "   V    : Open or close Inventory window.\n"
        "   D    : Open or close Party window.\n"
        "   Q    : Open or close Quest window.\n"
        "   M    : Open or close World Map window.\n"
        "   X    : Open or close System window.\n"
        "   Z    : Switch between camera modes.\n"
        "  Tab   : Show/hide mini-map.\n"
        " F1~F8  : Select Skills (Ctrl+Click to bind shortcut).\n"
        "  F10   : Open Game Settings window.\n"
        "[Left] [Right] [Down] [Up] : Zoom in/out, rotate camera.\n"
        "Ctrl+[Down] [Up] : Tilt camera up/down.\n"
        " Enter  : Enter chatting mode. Press again to send/close.\n"
        "Space bar: Close current window.\n"
        "Ctrl+Home: Capture the current screen (.jpg).\n"
        "Ctrl+End : Capture the current screen (.bmp).\n"
        "Page Up  : Switch camera angle to top view.\n"
        "Page Down: Switch camera angle to bottom view.\n"
        "  ESC    : Cancel action or open exit dialog.\n"
        "\n"
        "*Mouse\n"
        "Left-click     : Move, pick up items, talk to NPCs,\n"
        "                 move items, click menus, left skill.\n"
        "Right-click    : Select and use right-button skill.\n"
        "Wheel up/down  : Zoom camera in/out.\n"
        "Drag wheel     : Up/Down tilt, Left/Right camera rotation.\n"
        "\n"
        "* Commands\n"
        "/:character_name         : Search character location.\n"
        "/:character_name message : Send private whisper.\n"
        "Up/Down arrow keys       : Recall previous whisper target.\n"
        "//character_name         : Invite player to party.\n"
        "/pet [on|off]            : Show or hide Beginner Pet.\n"
        "\n"
        "* Trade\n"
        "1: Click the character you wish to trade with.\n"
        "2: Press the Trade button to ask for trade.\n"
        "3: Once accepted, place items or gold into the window.\n"
        "4: After confirmation, press the Trade button to finish.\n"
        "\n"
        "* Party\n"
        "1: Click the character you wish to party with.\n"
        "2: Press the top-right Party button to send an invite.\n"
        "\n"
        "* Add to friend list\n"
        "1: Click the character you wish to be friends with.\n"
        "2: Press the top-right Friend button to register.\n"
        "3: Double-click a registered friend name to whisper.\n"
    )
    record("client/image/Sinimage/help/Help.sin", write_stage_ascii("client/image/Sinimage/help/Help.sin", help_sin_en), "EN Help.sin")

    # 3. Sync updated VI files from regenerated build/phase014/stage/vi/
    vi_synced = 0
    for src_vi in sorted(STAGE_VI.rglob("*")):
        if not src_vi.is_file():
            continue
        rel_sub = src_vi.relative_to(STAGE_VI)
        live_vi = CLIENT / "vi" / rel_sub
        if not live_vi.is_file() or sha256_file(src_vi) != sha256_file(live_vi):
            rel = (pathlib.Path("client/vi") / rel_sub).as_posix()
            dst_vi = write_stage_bytes(rel, src_vi.read_bytes())
            record(rel, dst_vi, f"build/phase014/stage/vi/{rel_sub.as_posix()}")
            vi_synced += 1

    # 4. Server tutorial Quest D NPCs (*계급 1019 on ricarden-guard1.npc & ricarden-guard2.npc)
    for npc_name in ("ricarden-guard1.npc", "ricarden-guard2.npc"):
        rel = f"server/GameServer/NPC/{npc_name}"
        dst_npc = write_stage_bytes(rel, stage_npc_rank_1019(npc_name))
        record(rel, dst_npc, f"{npc_name} (+rank 1019 CP949)")

    manifest = {
        "phase": "019",
        "files": staged_entries,
    }
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Staged {len(staged_entries)} files into {STAGE_ROOT} ({vi_synced} VI updates, 2 NPC files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
