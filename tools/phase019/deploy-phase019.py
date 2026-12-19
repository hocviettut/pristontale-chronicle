#!/usr/bin/env python3
"""Deploy, verify, or rollback Phase 019 files cleanly with backup support.

Usage:
    python -I tools/phase019/deploy-phase019.py --deploy
    python -I tools/phase019/deploy-phase019.py --verify
    python -I tools/phase019/deploy-phase019.py --rollback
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
STAGE_ROOT = ROOT / "build" / "phase019" / "stage"
STAGE_MANIFEST = ROOT / "build" / "phase019" / "manifest.json"
BACKUP_DIR = ROOT / "build" / "phase019" / "backup"
BACKUP_MANIFEST = BACKUP_DIR / "manifest.json"
SETTINGS_PATH = ROOT / "client" / "Settings.ini"
NPC_DIR = ROOT / "server" / "GameServer" / "NPC"
CP949_RANK_1019 = b"*\xb0\xe8\xb1\xde 1019\r\n"


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_processes_stopped() -> None:
    if sys.platform != "win32":
        return
    targets = {
        str((ROOT / "client" / "Game.exe").resolve()).lower(),
        str((ROOT / "server" / "World.exe").resolve()).lower(),
        str((ROOT / "server" / "GameServer" / "World.exe").resolve()).lower(),
    }
    ps_cmd = (
        "Get-CimInstance Win32_Process -Filter "
        "\"Name='Game.exe' OR Name='World.exe'\" "
        "| Select-Object ProcessId,Name,ExecutablePath | ConvertTo-Json -Compress"
    )
    res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], capture_output=True, text=True, check=False)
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
                f"Cannot modify workspace while {proc.get('Name')} "
                f"(PID {proc.get('ProcessId')}, {proc.get('ExecutablePath')}) is running; close it first."
            )


def ensure_settings_beginner_guide(settings_path: pathlib.Path) -> str:
    raw = settings_path.read_bytes().decode("latin1")
    newline = "\r\n" if "\r\n" in raw else "\n"
    m_sec = re.search(r"(?im)^\[Game\]\r?$", raw)
    if not m_sec:
        raise RuntimeError(f"[Game] section missing in {settings_path}")

    sec_start = m_sec.end()
    m_next = re.search(r"(?m)^\[[^\]]+\]", raw[sec_start:])
    sec_end = sec_start + m_next.start() if m_next else len(raw)
    sec_body = raw[sec_start:sec_end]

    m_bg = re.search(r"(?im)^\s*BeginnerGuide\s*=\s*([^\r\n]*)", sec_body)
    if m_bg:
        return m_bg.group(1).strip() or "1"

    body_stripped = sec_body.rstrip("\r\n")
    trailing = sec_body[len(body_stripped):]
    addition = f"{newline}BeginnerGuide=1"
    updated = raw[:sec_start] + body_stripped + addition + (trailing or newline) + raw[sec_end:]
    settings_path.write_bytes(updated.encode("latin1"))
    return "1"


def load_stage_manifest() -> dict:
    if not STAGE_MANIFEST.is_file():
        raise FileNotFoundError(f"Stage manifest missing: {STAGE_MANIFEST}. Run stage-phase019.py first.")
    return json.loads(STAGE_MANIFEST.read_text(encoding="utf-8"))


def backup_file_once(rel: str, existed_list: list[str], created_list: list[str]) -> None:
    target = ROOT / rel
    bak = BACKUP_DIR / rel
    if bak.is_file() or rel in created_list:
        return
    if target.is_file():
        bak.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, bak)
        if rel not in existed_list:
            existed_list.append(rel)
    else:
        if rel not in created_list:
            created_list.append(rel)


def do_deploy() -> int:
    ensure_processes_stopped()
    manifest = load_stage_manifest()

    if BACKUP_MANIFEST.is_file():
        b_meta = json.loads(BACKUP_MANIFEST.read_text(encoding="utf-8"))
        existed = list(b_meta.get("backed_up", []))
        created = list(b_meta.get("created_new", []))
    else:
        existed = []
        created = []

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    # Create .goc backups for both Ricarten guards if not yet created
    for npc_name in ("ricarden-guard1.npc", "ricarden-guard2.npc"):
        npc_path = NPC_DIR / npc_name
        goc_path = NPC_DIR / f"{npc_name}.goc"
        if not goc_path.is_file():
            raw = npc_path.read_bytes()
            if CP949_RANK_1019 in raw:
                raise RuntimeError(f"Refusing to create .goc backup from already-patched {npc_path}")
            shutil.copy2(npc_path, goc_path)
            print(f"Created .goc backup: {goc_path.relative_to(ROOT)}")

    # Back up Settings.ini and every target in manifest
    backup_file_once("client/Settings.ini", existed, created)
    for entry in manifest["files"]:
        backup_file_once(entry["rel"], existed, created)

    BACKUP_MANIFEST.write_text(
        json.dumps({"phase": "019", "backed_up": existed, "created_new": created}, indent=2) + "\n",
        encoding="utf-8",
    )

    deployed = 0
    for entry in manifest["files"]:
        rel = entry["rel"]
        src = STAGE_ROOT / rel
        dst = ROOT / rel
        if not src.is_file():
            raise FileNotFoundError(f"Missing staged file: {src}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        deployed += 1

    bg_val = ensure_settings_beginner_guide(SETTINGS_PATH)
    print(f"Deployed {deployed} Phase 019 files cleanly; [Game] BeginnerGuide={bg_val} in client/Settings.ini")
    return 0


def do_verify() -> int:
    manifest = load_stage_manifest()
    mismatches = []
    for entry in manifest["files"]:
        rel = entry["rel"]
        src = STAGE_ROOT / rel
        dst = ROOT / rel
        if not dst.is_file():
            mismatches.append(f"missing deployed: {rel}")
        elif sha256_file(src) != sha256_file(dst) or sha256_file(dst) != entry["sha256"]:
            mismatches.append(f"sha256 mismatch: {rel}")

    if not SETTINGS_PATH.is_file():
        mismatches.append("missing client/Settings.ini")
    else:
        raw = SETTINGS_PATH.read_bytes().decode("latin1")
        if not re.search(r"(?im)^\s*BeginnerGuide\s*=\s*[01]", raw):
            mismatches.append("missing [Game] BeginnerGuide= in client/Settings.ini")

    for npc_name in ("ricarden-guard1.npc", "ricarden-guard2.npc"):
        goc = NPC_DIR / f"{npc_name}.goc"
        if not goc.is_file():
            mismatches.append(f"missing .goc backup: {goc.relative_to(ROOT)}")
        elif CP949_RANK_1019 in goc.read_bytes():
            mismatches.append(f".goc backup unexpectedly contains rank 1019: {goc.name}")

    if mismatches:
        raise AssertionError("Phase 019 deploy verify FAILED:\n  " + "\n  ".join(mismatches))

    print(f"Verified {len(manifest['files'])}/{len(manifest['files'])} deployed files (100% SHA-256 parity), Settings.ini, and .goc backups")
    return 0


def do_rollback() -> int:
    ensure_processes_stopped()
    if not BACKUP_MANIFEST.is_file():
        raise FileNotFoundError(f"Backup manifest missing: {BACKUP_MANIFEST}")
    b_meta = json.loads(BACKUP_MANIFEST.read_text(encoding="utf-8"))
    restored = 0
    for rel in b_meta.get("backed_up", []):
        bak = BACKUP_DIR / rel
        dst = ROOT / rel
        if bak.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(bak, dst)
            restored += 1
    removed = 0
    for rel in b_meta.get("created_new", []):
        dst = ROOT / rel
        if dst.is_file():
            dst.unlink()
            removed += 1
    print(f"Rollback complete: restored {restored} files, removed {removed} new files")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Deploy/verify/rollback Phase 019")
    grp = parser.add_mutually_exclusive_group(required=True)
    grp.add_argument("--deploy", action="store_true")
    grp.add_argument("--verify", action="store_true")
    grp.add_argument("--rollback", action="store_true")
    args = parser.parse_args()

    if args.deploy:
        return do_deploy()
    if args.verify:
        return do_verify()
    return do_rollback()


if __name__ == "__main__":
    sys.exit(main())
