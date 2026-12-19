"""Deploy, verify, or roll back Phase 024 Game.exe and BearPT splash/login/loading assets."""
import argparse
import csv
import hashlib
from pathlib import Path
import shutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CLIENT = ROOT / "client"
BUILD = ROOT / "build"
PHASE = BUILD / "phase024"
BACKUP = PHASE / "backup/client"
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

    def add(rel: str, src: Path):
        key = rel.lower()
        assert key not in seen, f"Duplicate target path: {rel}"
        seen.add(key)
        assert src.is_file(), f"Missing staged source: {src}"
        entries.append((rel, src))

    add("Game.exe", BUILD / "game/Game.exe")
    assets_root = PHASE / "assets"
    for p in sorted(assets_root.rglob("*")):
        if p.is_file() and p.name != "manifest.tsv":
            add(p.relative_to(assets_root).as_posix(), p)
    return entries


def check_no_running_client():
    path = CLIENT / "Game.exe"
    if path.exists():
        try:
            with path.open("r+b"):
                pass
        except OSError as exc:
            raise SystemExit(f"Stop running Game.exe before deploying or rolling back: {exc}")


def deploy():
    check_no_running_client()
    entries = collect_targets()
    rows = []
    backed_up = 0
    for rel, src in entries:
        dest = CLIENT / rel
        bak = BACKUP / rel
        assert dest.name.lower() not in ("database.conf", "sdl2.dll", "settings.ini") and not dest.name.lower().endswith(".goc")
        had_backup = "0"
        if dest.exists():
            if not bak.exists():
                bak.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dest, bak)
                backed_up += 1
            had_backup = "1"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        rows.append([rel, src.relative_to(ROOT).as_posix(), sha256_file(src), had_backup])

    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    with MANIFEST.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t", lineterminator="\n")
        writer.writerow(["rel", "source", "sha256", "had_backup"])
        writer.writerows(rows)
    print(f"Deployed {len(rows)} files to client/ (new backups created: {backed_up}).")
    verify()


def verify():
    assert MANIFEST.is_file(), f"Missing manifest: {MANIFEST}"
    with MANIFEST.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    for r in rows:
        dest = CLIENT / r["rel"]
        src = ROOT / r["source"]
        assert dest.is_file(), f"Missing deployed file: {dest}"
        actual = sha256_file(dest)
        assert actual == r["sha256"], f"SHA-256 mismatch at {dest}: {actual} != {r['sha256']}"
        if src.is_file():
            assert actual == sha256_file(src), f"Deployed differs from staged source: {dest}"
    print(f"Verified {len(rows)} deployed files match SHA-256.")
    print(f"  client/Game.exe sha256={sha256_file(CLIENT / 'Game.exe')}")


def rollback():
    check_no_running_client()
    assert MANIFEST.is_file(), f"Missing manifest: {MANIFEST}"
    with MANIFEST.open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream, delimiter="\t"))
    restored = removed = 0
    for r in rows:
        dest = CLIENT / r["rel"]
        bak = BACKUP / r["rel"]
        if r["had_backup"] == "1":
            assert bak.is_file(), f"Missing backup file: {bak}"
            shutil.copy2(bak, dest)
            assert sha256_file(dest) == sha256_file(bak)
            restored += 1
        elif dest.exists():
            dest.unlink()
            removed += 1
    print(f"Rolled back {restored} files and removed {removed} added files.")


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
