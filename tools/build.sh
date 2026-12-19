#!/usr/bin/env bash
# Build Game.exe and World.exe (Release, 32-bit) into build/ without modifying original source.
# Run from Git Bash: bash tools/build.sh
# - CL=/I tools/shim : provides legacy <typeinfo.h> removed in MSVC v142.
# - CL=/DWINVER=0x0601 : some source files set _WIN32_WINNT 0x0403, hiding GetThreadLocale needed by atlstr.h.
# - Server.sln uses platform "x86" (mapped to Win32); Game.sln uses "Win32".
set -u
cd "$(dirname "$0")/.." || exit 1
ROOT_WIN="$(cygpath -w "$PWD")"
MSB="/c/Program Files/Microsoft Visual Studio/18/Community/MSBuild/Current/Bin/MSBuild.exe"
mkdir -p build/logs
export CL="/MP6 /I${ROOT_WIN}\\tools\\shim /DWINVER=0x0601"
rc=0
for n in game server; do
  if [ "$n" = game ]; then s=source/SrcGame/Game.sln; pf=Win32; else s=source/SrcServer/Server.sln; pf=x86; fi
  "$MSB" "$s" -t:Build -p:Configuration=Release -p:Platform=$pf -m:1 -nologo -v:minimal \
    "-p:OutDir=$PWD/build/${n}/" "-p:IntDir=$PWD/build/obj/${n}/" \
    "-flp:LogFile=build/logs/${n}.log;Verbosity=normal" \
    "-flp1:LogFile=build/logs/${n}-errors.log;errorsonly" \
    "-flp2:LogFile=build/logs/${n}-warnings.log;warningsonly" > /dev/null
  e=$?; echo "$n exit=$e"; [ $e -ne 0 ] && rc=$e
done
# Client build writes game.pdb into source/SrcGame/src/Release/ (overwriting the 2018 file).
# Move it to build/game/ and restore the original PDB from archives/ZeroPT-Source.rar if needed.
if [ source/SrcGame/src/Release/game.pdb -nt archives/ZeroPT-Source.rar ]; then
  mv source/SrcGame/src/Release/game.pdb build/game/game.pdb
  "/c/Program Files/7-Zip/7z.exe" e -y -bso0 archives/ZeroPT-Source.rar \
    'Source ZeroPT\SrcGame\src\Release\game.pdb' -osource/SrcGame/src/Release
fi
exit $rc
