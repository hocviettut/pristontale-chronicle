#!/usr/bin/env bash
# Builds tools/compare-dll/runner (dll-runner.exe, Win32) with MSBuild, one CPU (-m:1).
# Run from Git Bash: bash tools/compare-dll/runner/build.sh
# Output: build/compare-dll/bin/dll-runner.exe; intermediates build/obj/compare-dll/;
# log build/logs/compare-dll-runner.log. Exit code non-zero on build errors.
set -u
cd "$(dirname "$0")/../../.." || exit 1
MSB="/c/Program Files/Microsoft Visual Studio/18/Community/MSBuild/Current/Bin/MSBuild.exe"
out="$PWD/build/compare-dll/bin/"
obj="$PWD/build/obj/compare-dll/"
mkdir -p "$out" "$obj" build/logs
"$MSB" tools/compare-dll/runner/dll-runner.vcxproj -t:Build -p:Configuration=Release -p:Platform=Win32 -m:1 -nologo -v:minimal \
  "-p:OutDir=$out" "-p:IntDir=$obj" "-flp:LogFile=build/logs/compare-dll-runner.log;Verbosity=normal" > /dev/null
e=$?
errors=$(grep -c ": error " build/logs/compare-dll-runner.log)
warnings=$(grep -c ": warning " build/logs/compare-dll-runner.log)
echo "dll-runner: MSBuild exit=$e, errors=$errors, warnings=$warnings (build/logs/compare-dll-runner.log)"
if [ $e -ne 0 ]; then
  grep -E ": (error|warning) " build/logs/compare-dll-runner.log | sort -u | head -40
fi
exit $e
