"""Deploy, verify, or roll back Phase 012 English binaries and assets."""
import argparse
import csv
import hashlib
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CLIENT = ROOT / "client"
SERVER = ROOT / "server"
BUILD = ROOT / "build"
PHASE = BUILD / "phase012"
BACKUP = PHASE / "backup"
MANIFEST = PHASE / "deploy-manifest.tsv"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def collect_targets():
    entries = []
    seen = set()

    def add(side: str, rel: str, src: Path):
        key = (side, rel.lower())
        assert key not in seen, f"Duplicate target path: {side}/{rel}"
        seen.add(key)
        assert src.is_file(), f"Missing staged source: {src}"
        entries.append((side, rel, src))

    add("client", "Game.exe", BUILD / "game/Game.exe")
    add("server", "World.exe", BUILD / "server/World.exe")

    ui_root = PHASE / "ui-en"
    for p in sorted(ui_root.rglob("*")):
        if p.is_file() and p.name != "manifest.tsv" and not p.name.startswith("contact-"):
            add("client", p.relative_to(ui_root).as_posix(), p)

    text_root = PHASE / "client-text-en"
    for p in sorted(text_root.rglob("*")):
        if p.is_file() and p.name != "manifest.tsv":
            add("client", p.relative_to(text_root).as_posix(), p)

    cat_root = PHASE / "catalog-en/GameServer"
    for p in sorted(cat_root.rglob("*")):
        if p.is_file():
            add("server", "GameServer/" + p.relative_to(cat_root).as_posix(), p)

    srv_cfg_root = PHASE / "catalog-en/Server"
    if srv_cfg_root.is_dir():
        for p in sorted(srv_cfg_root.rglob("*")):
            if p.is_file():
                add("server", "Server/" + p.relative_to(srv_cfg_root).as_posix(), p)

    return entries


def check_no_running_processes():
    # Avoid tasklist (can block inside sandbox); test write lock on target binaries.
    for path in (CLIENT / "Game.exe", SERVER / "World.exe"):
        if path.exists():
            try:
                with path.open("r+b"):
                    pass
            except OSError as exc:
                raise SystemExit(f"Stop running {path.name} before deploying or rolling back: {exc}")


def deploy():
    check_no_running_processes()
    entries = collect_targets()
    rows = []
    backed_up = 0
    for side, rel, src in entries:
        base = CLIENT if side == "client" else SERVER
        dest = base / rel
        bak = BACKUP / side / rel
        assert dest.name.lower() not in ("database.conf", "sdl2.dll") and not dest.name.lower().endswith(".goc")
        had_backup = "0"
        if dest.exists():
            if not bak.exists():
                bak.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest, bak)
                backed_up += 1
            had_backup = "1"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        rows.append([side, rel, src.relative_to(ROOT).as_posix(), sha256_file(src), had_backup])

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with MANIFEST.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(["side", "rel", "source", "sha256", "had_backup"])
        writer.writerows(rows)
    print(f"Deployed {len(rows)} files (new backups created: {backed_up}).")
    verify()


def verify():
    assert MANIFEST.is_file(), f"Missing manifest: {MANIFEST}"
    with MANIFEST.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    for r in rows:
        base = CLIENT if r["side"] == "client" else SERVER
        dest = base / r["rel"]
        src = ROOT / r["source"]
        assert dest.is_file(), f"Missing deployed file: {dest}"
        actual = sha256_file(dest)
        assert actual == r["sha256"], f"SHA-256 mismatch at {dest}: {actual} != {r['sha256']}"
        if src.is_file():
            assert actual == sha256_file(src), f"Deployed differs from staged source: {dest}"
    print(f"Verified {len(rows)} deployed files match SHA-256.")
    print(f"  client/Game.exe  sha256={sha256_file(CLIENT / 'Game.exe')}")
    print(f"  server/World.exe sha256={sha256_file(SERVER / 'World.exe')}")


def rollback():
    check_no_running_processes()
    assert MANIFEST.is_file(), f"Missing manifest: {MANIFEST}"
    with MANIFEST.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    restored = 0
    for r in rows:
        base = CLIENT if r["side"] == "client" else SERVER
        dest = base / r["rel"]
        bak = BACKUP / r["side"] / r["rel"]
        if r["had_backup"] == "1":
            assert bak.is_file(), f"Missing backup file: {bak}"
            shutil.copy2(bak, dest)
            assert sha256_file(dest) == sha256_file(bak)
            restored += 1
    print(f"Rolled back {restored} files from {BACKUP}.")


def main():
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--deploy", action="store_true")
    group.add_argument("--verify", action="store_true")
    group.add_argument("--rollback", action="store_true")
    args = parser.parse_args()
    if args.deploy:
        deploy()
    elif args.verify:
        verify()
    elif args.rollback:
        rollback()


if __name__ == "__main__":
    main()
