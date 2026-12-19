#!/usr/bin/env bash
# Build rebuilt DLLs (Database and Clan) and compare their export tables against original binaries.
# Run from Git Bash: bash tools/build-dll.sh [Release|Debug]
# Outputs: build/dll/<Name>/, intermediates build/obj/dll/<Name>/, logs build/logs/dll-<Name>.log
# Never touches server/*.dll. Missing exports from unbuilt groups are reported without failing the command.
set -u
cd "$(dirname "$0")/.." || exit 1
CFG="${1:-Release}"
MSB="/c/Program Files/Microsoft Visual Studio/18/Community/MSBuild/Current/Bin/MSBuild.exe"
DUMPBIN="/c/Program Files/Microsoft Visual Studio/18/Community/VC/Tools/MSVC/14.29.30133/bin/Hostx86/x86/dumpbin.exe"
mkdir -p build/logs
rc=0
for name in Database Clan; do
  proj="source/SrcDll/$name/$name.vcxproj"
  if [ ! -f "$proj" ]; then
    echo "$name: $proj not found, skipped"
    continue
  fi
  out="$PWD/build/dll/$name/"
  obj="$PWD/build/obj/dll/$name/"
  mkdir -p "$out" "$obj"
  "$MSB" "$proj" -t:Build "-p:Configuration=$CFG" -p:Platform=Win32 -m:1 -nologo -v:minimal \
    "-p:OutDir=$out" "-p:IntDir=$obj" \
    "-flp:LogFile=build/logs/dll-${name}.log;Verbosity=normal" > /dev/null
  e=$?
  errs=$(grep -c ": error " "build/logs/dll-${name}.log")
  warns=$(grep -c ": warning " "build/logs/dll-${name}.log")
  echo "$name: MSBuild exit=$e, errors=$errs, warnings=$warns (build/logs/dll-${name}.log)"
  if [ $e -ne 0 ]; then
    rc=$e
    grep ": error " "build/logs/dll-${name}.log" | sort -u | head -40
    continue
  fi
  dll="build/dll/$name/$name.dll"
  "$DUMPBIN" -nologo -exports "$dll" > "build/logs/dll-${name}-exports.txt"
  python tools/re/compare_exports.py "build/logs/dll-${name}-exports.txt" "re/dump/$name/exports.json"
done
exit $rc
