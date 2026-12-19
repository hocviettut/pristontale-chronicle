#!/usr/bin/env bash
# Build and run the 007-01 test harness (D014): database.conf reader and unconfigured DLL checks.
# Run from Git Bash: bash tools/test-conf/run.sh [--no-build-dll] [--no-control]
#   --no-build-dll  use existing build/dll/*.dll without calling tools/build-dll.sh
#   --no-control    skip control test case (DLL with .conf pointing to closed port tcp:127.0.0.1,1)
# Outputs: build/test-conf/ (exe, intermediates, run/ workdir, log build/logs/test-conf.log).
# Connects to no SQL Server. Exits non-zero if build fails or any check fails.
set -u
cd "$(dirname "$0")/../.." || exit 1
MSB="/c/Program Files/Microsoft Visual Studio/18/Community/MSBuild/Current/Bin/MSBuild.exe"
build_dll=1
no_control=""
for a in "$@"; do
  case "$a" in
    --no-build-dll) build_dll=0 ;;
    --no-control) no_control="--no-control" ;;
    *) echo "Unknown option: $a"; exit 2 ;;
  esac
done

if [ $build_dll -eq 1 ]; then
  bash tools/build-dll.sh || exit $?
fi
for t in Database Clan; do
  [ -f "build/dll/$t/$t.dll" ] || { echo "Missing build/dll/$t/$t.dll: run bash tools/build-dll.sh"; exit 1; }
done

out="$PWD/build/test-conf/"
obj="$PWD/build/obj/test-conf/"
mkdir -p "$out" "$obj" build/logs
"$MSB" tools/test-conf/test-conf.vcxproj -t:Build -p:Configuration=Release -p:Platform=Win32 -m:1 -nologo -v:minimal \
  "-p:OutDir=$out" "-p:IntDir=$obj" "-flp:LogFile=build/logs/test-conf.log;Verbosity=normal" > /dev/null
e=$?
errs=$(grep -c ": error " build/logs/test-conf.log)
warns=$(grep -c ": warning " build/logs/test-conf.log)
echo "test-conf: MSBuild exit=$e, errors=$errs, warnings=$warns (build/logs/test-conf.log)"
if [ $e -ne 0 ]; then
  grep ": error " build/logs/test-conf.log | sort -u | head -40
  exit $e
fi

run="build/test-conf/run"
rm -rf "$run"
mkdir -p "$run"
win_run=$(cygpath -w "$PWD/$run")
win_dll=$(cygpath -w "$PWD/build/dll")
win_ex=$(cygpath -w "$PWD/source/SrcDll/database.conf.example")

rc=0
echo "### test-conf read"
"$out/test-conf.exe" read "$win_run" "$win_ex" || rc=1
echo "### test-conf load"
"$out/test-conf.exe" load "$win_dll" "$win_run" $no_control || rc=1
echo "### Overall result: $([ $rc -eq 0 ] && echo PASS || echo FAIL)"
exit $rc
