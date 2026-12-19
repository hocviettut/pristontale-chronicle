#!/usr/bin/env bash
# Run check_strings.py for Database.dll and Clan.dll in normal and --per-func modes,
# with the exemption lists (D009, D014) and original DLL copies in re/work/ (read VA in memory, never printed).
# Run from Git Bash: bash tools/re/run_check_strings.sh
# Exits non-zero if any run reports missing strings or leaked exempt strings.
set -u
cd "$(dirname "$0")/../.." || exit 1
rc=0
for name in Database Clan; do
  for mode in "" "--per-func"; do
    echo "== $name ${mode:-(default)}"
    python -I -X utf8 tools/re/check_strings.py "re/dump/$name/index.json" "source/SrcDll/$name" \
      --exemptions "re/dump/$name/exemptions.txt" --binary "re/work/$name/$name.dll" $mode
    e=$?
    [ $e -ne 0 ] && rc=$e
  done
done
exit $rc
