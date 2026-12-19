"""Run a windowed client build against client/ with a selectable graphics backend."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import time
import urllib.request
import zipfile


ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "build/game/Game.exe"
RUNS = ROOT / "build/phase015"
SDL_ZIP = "SDL2-devel-2.32.10-VC.zip"
SDL_SHA256 = "af347939395a58b365846aaea27391e69f9ec9d4dd650d6ac40802159b418a6e"


def install_sdl():
    target = GAME.with_name("SDL2.dll")
    if target.exists():
        return
    archive = RUNS / SDL_ZIP
    with tempfile.TemporaryDirectory(dir=RUNS) as work:
        if not archive.exists():
            download = Path(work) / SDL_ZIP
            urllib.request.urlretrieve("https://www.libsdl.org/release/" + SDL_ZIP, download)
        else:
            download = archive
        if hashlib.sha256(download.read_bytes()).hexdigest() != SDL_SHA256:
            raise SystemExit("SDL2 SDK checksum mismatch")
        if download != archive:
            download.replace(archive)
        with zipfile.ZipFile(archive) as package:
            dll = Path(work) / target.name
            dll.write_bytes(package.read("SDL2-2.32.10/lib/x86/SDL2.dll"))
            dll.replace(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("renderer", nargs="?", default="auto", choices=["auto", "legacy", "gl", "d3d11"])
    parser.add_argument("--trace", action="store_true", help="record frame times under build/phase015")
    args = parser.parse_args()
    if not GAME.is_file():
        raise SystemExit("Build Game.exe with tools/build.sh first")
    RUNS.mkdir(parents=True, exist_ok=True)
    if args.renderer == "gl":
        install_sdl()
    env = os.environ.copy()
    if args.renderer == "auto":
        env.pop("ZEROPT_RENDERER", None)
    else:
        env["ZEROPT_RENDERER"] = args.renderer
    if args.trace:
        trace = RUNS / f"{args.renderer}-{time.time_ns()}.csv"
        env["ZEROPT_FRAME_TRACE"] = str(trace)
        print(f"Frame trace: {trace}", flush=True)
    return subprocess.call([str(GAME)], cwd=ROOT / "client", env=env)


if __name__ == "__main__":
    raise SystemExit(main())
