"""Deploy Phase 014 bilingual Game.exe, World.exe, and client/vi overlay with rollback support.

Usage:
    python -I tools/vi-phase014/deploy-phase014.py
    python -I tools/vi-phase014/deploy-phase014.py --rollback
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
STAGE_VI = ROOT / "build" / "phase014" / "stage" / "vi"
BACKUP_DIR = ROOT / "build" / "phase014" / "backup"
MANIFEST_PATH = BACKUP_DIR / "manifest.json"

SRC_GAME = ROOT / "build" / "game" / "Game.exe"
SRC_SERVER = ROOT / "build" / "server" / "World.exe"
DST_GAME = ROOT / "client" / "Game.exe"
DST_SERVER = ROOT / "server" / "World.exe"
DST_SETTINGS = ROOT / "client" / "Settings.ini"
DST_VI = ROOT / "client" / "vi"


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_processes_stopped(check_game: bool = True, check_server: bool = True) -> None:
    if sys.platform != "win32":
        return
    targets: set[str] = set()
    if check_game:
        targets.add(str(DST_GAME.resolve()).lower())
    if check_server:
        targets.add(str(DST_SERVER.resolve()).lower())
    if not targets:
        return
    ps_cmd = (
        "Get-CimInstance Win32_Process -Filter "
        "\"Name='Game.exe' OR Name='World.exe'\" "
        "| Select-Object ProcessId,Name,ExecutablePath | ConvertTo-Json -Compress"
    )
    res = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_cmd],
        capture_output=True,
        text=True,
        check=False,
    )
    raw = res.stdout.strip()
    if not raw:
        return
    try:
        items = json.loads(raw)
    except json.JSONDecodeError:
        return
    if isinstance(items, dict):
        items = [items]
    for proc in items:
        exe_path = (proc.get("ExecutablePath") or "").strip().lower()
        if exe_path and exe_path in targets:
            raise RuntimeError(
                f"Cannot deploy or rollback while workspace {proc.get('Name')} "
                f"(PID {proc.get('ProcessId')}, {proc.get('ExecutablePath')}) is running; close it first."
            )


def ensure_settings_language_default(settings_path: pathlib.Path) -> str:
    raw = settings_path.read_bytes().decode("latin1")
    newline = "\r\n" if "\r\n" in raw else "\n"
    m_sec = re.search(r"(?im)^\[Game\]\r?$", raw)
    if not m_sec:
        raise RuntimeError(f"[Game] section missing in {settings_path}")

    # Find boundaries of [Game] section
    sec_start = m_sec.end()
    m_next = re.search(r"(?m)^\[[^\]]+\]", raw[sec_start:])
    sec_end = sec_start + m_next.start() if m_next else len(raw)
    sec_body = raw[sec_start:sec_end]

    m_lang = re.search(r"(?im)^\s*Language\s*=\s*([^\r\n]*)", sec_body)
    if m_lang:
        val = m_lang.group(1).strip() or "en"
        return val

    # Insert '; en | vi' + 'Language=en' at the end of [Game] before trailing blank lines
    body_stripped = sec_body.rstrip("\r\n")
    trailing = sec_body[len(body_stripped):]
    addition = f"{newline}; en | vi{newline}Language=en"
    updated = raw[:sec_start] + body_stripped + addition + (trailing or newline) + raw[sec_end:]
    settings_path.write_bytes(updated.encode("latin1"))
    return "en"


def sync_tree(src: pathlib.Path, dst: pathlib.Path) -> tuple[int, int]:
    if not src.is_dir():
        raise RuntimeError(f"Staging directory missing: {src}")
    dst.mkdir(parents=True, exist_ok=True)

    src_rels = {p.relative_to(src): p for p in src.rglob("*") if p.is_file()}
    removed = 0
    for existing in list(dst.rglob("*")):
        if existing.is_file() and existing.relative_to(dst) not in src_rels:
            existing.unlink()
            removed += 1
    for existing in sorted(dst.rglob("*"), reverse=True):
        if existing.is_dir() and not any(existing.iterdir()):
            existing.rmdir()

    copied = 0
    for rel, src_file in sorted(src_rels.items()):
        dst_file = dst / rel
        dst_file.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dst_file)
        copied += 1
    return copied, removed


def create_initial_backup() -> None:
    if MANIFEST_PATH.is_file():
        return
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, object] = {}

    for key, path in (
        ("Game.exe", DST_GAME),
        ("World.exe", DST_SERVER),
        ("Settings.ini", DST_SETTINGS),
    ):
        if path.is_file():
            dst = BACKUP_DIR / key
            shutil.copy2(path, dst)
            manifest[key] = {"existed": True, "sha256": sha256_file(dst)}
        else:
            manifest[key] = {"existed": False}

    if DST_VI.is_dir():
        vi_bk = BACKUP_DIR / "vi"
        sync_tree(DST_VI, vi_bk)
        manifest["vi"] = {"existed": True}
    else:
        manifest["vi"] = {"existed": False}

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def rollback() -> int:
    ensure_processes_stopped()
    if not MANIFEST_PATH.is_file():
        raise RuntimeError(f"No Phase 014 backup manifest found at {MANIFEST_PATH}")
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    for key, dst in (
        ("Game.exe", DST_GAME),
        ("World.exe", DST_SERVER),
        ("Settings.ini", DST_SETTINGS),
    ):
        info = manifest.get(key, {})
        if info.get("existed"):
            shutil.copy2(BACKUP_DIR / key, dst)

    if manifest.get("vi", {}).get("existed"):
        sync_tree(BACKUP_DIR / "vi", DST_VI)
    elif DST_VI.exists():
        shutil.rmtree(DST_VI)

    print("Rolled back Phase 014 deployment from backup successfully.")
    return 0


def deploy() -> int:
    for req in (SRC_GAME, SRC_SERVER, STAGE_VI, DST_SETTINGS):
        if not req.exists():
            raise RuntimeError(f"Required artifact missing: {req}")

    need_game = (not DST_GAME.is_file()) or (sha256_file(SRC_GAME) != sha256_file(DST_GAME))
    need_server = (not DST_SERVER.is_file()) or (sha256_file(SRC_SERVER) != sha256_file(DST_SERVER))
    ensure_processes_stopped(check_game=True, check_server=need_server)

    create_initial_backup()
    copied, removed = sync_tree(STAGE_VI, DST_VI)
    if need_game:
        shutil.copy2(SRC_GAME, DST_GAME)
    if need_server:
        shutil.copy2(SRC_SERVER, DST_SERVER)
    lang = ensure_settings_language_default(DST_SETTINGS)

    print(
        f"Deployed Phase 014: client/vi={copied} files (removed stale={removed}), "
        f"Game.exe sha256={sha256_file(DST_GAME)[:12]}, "
        f"World.exe sha256={sha256_file(DST_SERVER)[:12]}, "
        f"Settings.ini [Game] Language={lang}"
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Deploy or roll back Phase 014 artifacts.")
    parser.add_argument("--rollback", action="store_true", help="Restore pre-Phase 014 backup")
    args = parser.parse_args()
    return rollback() if args.rollback else deploy()


if __name__ == "__main__":
    raise SystemExit(main())
