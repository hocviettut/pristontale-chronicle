"""Run isolated Release builds. A failed English probe is a survey result."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "build/phase012"
MSBUILD = Path("C:/Program Files/Microsoft Visual Studio/18/Community/MSBuild/Current/Bin/MSBuild.exe")


def diagnostics(log):
    data = log.read_bytes()
    errors = re.findall(rb"\b(?:fatal )?error ([A-Z]+\d+):", data)
    warnings = re.findall(rb"\bwarning ([A-Z]+\d+):", data)
    return len(errors), len(warnings)


def probe(mode):
    work = Path(tempfile.mkdtemp(prefix=mode + "-", dir=OUT))
    print(work, flush=True)
    shutil.copytree(ROOT / "source", work / "source")
    failed = False
    for target, solution, platform in (("Game", "Game", "Win32"), ("Server", "Server", "x86")):
        if mode == "client" and target == "Server":
            continue
        project = work / "source" / ("Src" + target)
        if mode == "english":
            header = project / "src/Language/language.h"
            data, count = re.subn(rb"(?m)^(#define[ \t]+)_LANGUAGE_BRAZIL\b",
                                  rb"\1_LANGUAGE_ENGLISH", header.read_bytes())
            if count != 1:
                raise ValueError(f"Expected one Brazil selector in {header}, found {count}")
            header.write_bytes(data)
        log = work / (target + ".log")
        args = [MSBUILD, project / (solution + ".sln"), "-t:Rebuild",
                "-p:Configuration=Release", "-p:Platform=" + platform,
                "-p:PostBuildEventUseInBuild=false", "-m:1", "-nologo", "-v:minimal",
                f"-p:OutDir={work}/{target}/", f"-p:IntDir={work}/obj/{target}/"]
        env = dict(os.environ, CL=f"/MP6 /I{ROOT}\\tools\\shim /DWINVER=0x0601", _CL_="/Gm-")
        with log.open("wb") as stream:
            result = subprocess.run(args, cwd=work, env=env, stdin=subprocess.DEVNULL,
                                    stdout=stream, stderr=subprocess.STDOUT)
        errors, warnings = diagnostics(log)
        print(target, f"exit={result.returncode} errors={errors} warnings={warnings}", log, flush=True)
        failed |= result.returncode != 0
    return failed


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    failed = False
    for name in sys.argv[1:] or ["english", "baseline"]:
        if name not in {"english", "baseline", "client"}:
            raise ValueError(name)
        failed |= probe(name)
    sys.exit(int(failed))
