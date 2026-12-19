#!/usr/bin/env bash
# One command for a comparison run of phase 006 (original vs rebuilt Database.dll / Clan.dll).
#
#   bash tools/compare-dll/run.sh <cases.json> <mode> [--no-db] [--no-stub]
#   bash tools/compare-dll/run.sh <cases.json> --a <side> --b <side> [--no-db] [--no-stub]
#   bash tools/compare-dll/run.sh --schema-dump
#
# mode:
#   pilot           A = original DLLs (server/*.dll.goc), B = rebuilt DLLs (build/dll/*)
#   self-original   A and B = original   (noise filter check: must give 0 DIFF)
#   self-rebuilt    A and B = rebuilt    (noise filter check: must give 0 DIFF)
# --a / --b (phase 009, instead of a mode): the DLL build on each side, one of
#   original        server/<Dll>.dll.goc (+ msvcr70 / mfc70 from server/); config written in the image
#   baseline-006    build/dll-006/<Dll>/<Dll>.dll, the 006 rebuild (read-only); gets database.conf, its
#                   config is measured through its own PDB build/dll-006/<Dll>/<Dll>.pdb (the runner
#                   looks for the PDB in the DLL's folder; no exactly matching PDB = runner refusal)
#   rebuilt         build/dll/<Dll>/<Dll>.dll (+ its PDB), as in pilot
#   The run folder's mode part is "pilot" / "self-original" / "self-rebuilt" for those pairs (so
#   coverage.py still finds original-vs-rebuilt runs as <cases>-pilot-*), else "<a>-vs-<b>"
#   (e.g. "baseline-006-vs-rebuilt"; "self-baseline-006" for the same build on both sides).
#   Each side dir gets side.json: label, runner side type and the repo path and SHA-256 of each DLL;
#   compare.py checks it against what the runner loaded and prints both sides with their SHA-256.
# --no-db: do not start the comparison instance; no restore / capture / row counts. Only cases
#          that need no database, or whose connection attempt is expected to fail, make sense.
#          Refused unless MSSQL$SQLEXPRESS2019 is STOPPED (otherwise "connection fails" cases
#          would connect). The service start type is not changed.
# --no-stub: do not start the loopback HTTP stub even if the cases file has "http" cases: every
#          network call then fails closed in the runner (fail-closed demonstration).
# --schema-dump: start the instance, restore the 9 databases, write build/compare-dll/schema.txt
#          (instance.py schema-dump), stop the instance.
#
# Order (006-02): the cases file is checked first (instance.py check-cases: IP allow-list,
# setup_sql deny-list and templates), then the exclusive run lock build/compare-dll/run.lock is
# taken (a second caller waits; a stale lock of a dead pid is cleared). Only then is the cleanup
# trap armed, so an interrupted waiter never stops an instance another cycle is using.
#
# Database mode, per side: restore the 9 databases on localhost\SQLEXPRESS2019, grant the
# comparison login, run setup_sql, row-count snapshot, start the Extended Events capture, run
# dll-runner on Database.dll and Clan.dll, stop the capture (markers checked against the cases
# file), snapshot again. Then compare.
# The service MSSQL$SQLEXPRESS2019 is started at the beginning and ALWAYS stopped at the end
# (trap on EXIT / INT / TERM), also on failure.
#
# Output: build/compare-dll/<cases>-<mode>[-nodb][-nostub]-<time>/{A,B}/ and report.txt / report.json.
# Before / after: read-only record of the default instance (database list, KGameUser row count).
# Exit code: 0 all MATCH or EXPECTED-DIFF, 1 DIFF (compare.py), 2 tool error (here or in compare.py).
# A dll-runner process that ends early with any exit other than 0, 3 (refusal / runner failure) or the
# outer time limit (e.g. a crash inside the DLL under test) is recorded as <side dir>/<Dll>.died; the
# run goes on (other DLL, capture, snapshot) and compare.py reports the running case and every later
# case of that DLL as DIFF "runner process ended". The cases file may live anywhere (absolute path).
set -u
CALLER_PWD="$PWD"
cd "$(dirname "$0")/../.." || exit 2
ROOT="$PWD"
PY="python -I -X utf8"
INST="$PY tools/compare-dll/instance.py"
RUNNER="build/compare-dll/bin/dll-runner.exe"
LOCK="build/compare-dll/run.lock"
MYPID=$(cat /proc/$$/winpid)

cases=""
mode=""
nodb=0
nostub=0
schema=0
optA=""
optB=""
while [ $# -gt 0 ]; do
  a=$1
  shift
  case "$a" in
    --no-db) nodb=1 ;;
    --no-stub) nostub=1 ;;
    --schema-dump) schema=1 ;;
    --a|--b)
      [ $# -gt 0 ] || { echo "$a needs a value (original, baseline-006 or rebuilt)"; exit 2; }
      [ "$a" = --a ] && optA=$1 || optB=$1
      shift ;;
    -*) echo "unknown option $a"; exit 2 ;;
    *) if [ -z "$cases" ]; then cases="$a"; elif [ -z "$mode" ]; then mode="$a"; else echo "unexpected argument $a"; exit 2; fi ;;
  esac
done
usage="usage: bash tools/compare-dll/run.sh <cases.json> <pilot|self-original|self-rebuilt> [--no-db] [--no-stub]
       bash tools/compare-dll/run.sh <cases.json> --a <side> --b <side> [--no-db] [--no-stub]
         side: original | baseline-006 | rebuilt
       bash tools/compare-dll/run.sh --schema-dump"
if [ $schema -eq 0 ]; then
  if [ -n "$optA" ] || [ -n "$optB" ]; then
    # Phase 009: explicit sides. A mode on top would be ambiguous.
    [ -z "$mode" ] || { echo "give either a mode or --a / --b, not both"; echo "$usage"; exit 2; }
    [ -n "$optA" ] && [ -n "$optB" ] || { echo "--a and --b go together"; echo "$usage"; exit 2; }
    for s in "$optA" "$optB"; do
      case "$s" in original|baseline-006|rebuilt) ;; *) echo "unknown side '$s'"; echo "$usage"; exit 2 ;; esac
    done
    sideA=$optA; sideB=$optB
    if [ "$sideA" = original ] && [ "$sideB" = rebuilt ]; then mode=pilot
    elif [ "$sideA" = "$sideB" ]; then mode="self-$sideA"
    else mode="$sideA-vs-$sideB"; fi
  else
    case "$mode" in
      pilot) sideA=original; sideB=rebuilt ;;
      self-original) sideA=original; sideB=original ;;
      self-rebuilt) sideA=rebuilt; sideB=rebuilt ;;
      *) echo "$usage"; exit 2 ;;
    esac
  fi
  # 006-02 1d: the cases path is resolved against the caller's folder, as an absolute path (a path
  # outside the repo, or a Windows path such as C:/..., used to be glued to $ROOT).
  cases=$(cd "$CALLER_PWD" && cygpath -au -- "$cases") || { echo "bad cases path"; exit 2; }
  [ -f "$cases" ] || { echo "missing cases file $cases"; exit 2; }
  cases_w=$(cygpath -aw "$cases")   # Windows form for python and dll-runner
  # Item 3 / 6: the whole cases file is checked before anything else, in both modes.
  $INST check-cases "$cases_w" || exit 2
fi

mkdir -p build/compare-dll
# Item 8: one cycle at a time. Waits here; nothing has been started yet.
CMPDLL_LOCK_TOKEN=$($INST lock "$LOCK" --pid "$MYPID") || { echo "could not take $LOCK"; exit 2; }
[ -n "$CMPDLL_LOCK_TOKEN" ] || { echo "no lock token"; exit 2; }
locked=1
# instance.py start / stop / restore / grant / fixture / schema-dump / capture-start check that they run
# inside this cycle (the lock file holds this token and its holder runs); by hand they take the lock.
export CMPDLL_LOCK_TOKEN
stub_pid=""
out=""

cleanup() {
  rc=$?
  if [ -n "$stub_pid" ]; then
    kill "$stub_pid" 2>/dev/null
    wait "$stub_pid" 2>/dev/null
  fi
  if [ -n "$out" ]; then
    # Temp folders of dll-runner (DLL copies; logs and database.conf are already deleted by the runner).
    for j in "$out"/A/*.json "$out"/B/*.json; do
      [ -f "$j" ] || continue
      t=$(grep -o '"tmp_dir": "[^"]*"' "$j" | head -1 | sed 's/"tmp_dir": "//; s/"$//; s/\\\\/\\/g')
      [ -n "$t" ] && [ -d "$(cygpath -u "$t")" ] && rm -rf "$(cygpath -u "$t")"
    done
    rm -f "$out/A/guid-map.txt" "$out/B/guid-map.txt"
  fi
  if [ $nodb -eq 0 ]; then
    echo "### stopping MSSQL\$SQLEXPRESS2019 (always)"
    $INST stop || echo "WARNING: stop failed: stop the service manually"
    sc.exe query 'MSSQL$SQLEXPRESS2019' | grep STATE
  fi
  if [ -n "$out" ]; then
    # Nit 15: a failing read-only record of the default instance is reported, not hidden.
    if $INST default-baseline "$out/default-after.txt" > /dev/null 2>&1; then
      if cmp -s "$out/default-before.txt" "$out/default-after.txt"; then
        echo "default instance: database list and KGameUser row count unchanged"
      else
        echo "WARNING: default instance record changed:"; diff "$out/default-before.txt" "$out/default-after.txt"
      fi
    else
      echo "WARNING: default-baseline failed during cleanup: the default instance was NOT re-checked"
    fi
  fi
  [ "$locked" = 1 ] && $INST unlock "$LOCK" --token "$CMPDLL_LOCK_TOKEN"
  exit $rc
}
trap cleanup EXIT
trap 'exit 130' INT TERM

if [ $schema -eq 1 ]; then
  echo "### schema dump: start, restore, schema-dump, stop"
  out="build/compare-dll/schema-dump-$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$out"
  $INST default-baseline "$out/default-before.txt" || exit 2
  $INST start || exit 2
  $INST restore || exit 2
  $INST schema-dump || exit 2
  exit 0
fi

if [ $nodb -eq 1 ]; then
  # Review finding 5: without a database the instance must be down (checked under the lock).
  state=$(sc.exe query 'MSSQL$SQLEXPRESS2019' | sed -n 's/^ *STATE *: *[0-9]* *\([A-Z_]*\).*/\1/p')
  if [ "$state" != "STOPPED" ]; then
    echo "REFUSED: --no-db needs MSSQL\$SQLEXPRESS2019 STOPPED (state: ${state:-unknown}). Stop it first:"
    echo "  python -I -X utf8 tools/compare-dll/instance.py stop"
    exit 2
  fi
fi

stamp=$(date +%Y%m%d-%H%M%S)
name=$(basename "$cases" .json)
out="build/compare-dll/${name}-${mode}$([ $nodb -eq 1 ] && echo -nodb)$([ $nostub -eq 1 ] && echo -nostub)-${stamp}"
mkdir -p "$out/A" "$out/B"

dll_path() {   # <label> <Dll>: repo-relative path of that build's DLL
  case "$1" in
    original) echo "server/$2.dll.goc" ;;
    baseline-006) echo "build/dll-006/$2/$2.dll" ;;
    rebuilt) echo "build/dll/$2/$2.dll" ;;
  esac
}

# Phase 009: record which build each side runs (label, runner side type, path and SHA-256 per DLL)
# before the instance or the stub starts, so a missing DLL or PDB stops the run early.
write_side_json() {   # <A|B> <label>
  local tag=$1 label=$2 type=rebuilt sep="" p sha
  [ "$label" = original ] && type=original
  {
    printf '{"label": "%s", "runner_side": "%s", "dlls": {' "$label" "$type"
    for dll in Database Clan; do
      p=$(dll_path "$label" "$dll")
      [ -f "$p" ] || { echo "missing $p" >&2; return 1; }
      if [ "$type" = rebuilt ]; then
        [ -f "${p%.dll}.pdb" ] || { echo "missing ${p%.dll}.pdb (the config of a rebuilt-type DLL is measured through its PDB)" >&2; return 1; }
      fi
      sha=$(sha256sum "$p" | cut -d' ' -f1)
      printf '%s"%s": {"path": "%s", "sha256": "%s"}' "$sep" "$dll" "$p" "$sha"
      sep=", "
    done
    printf '}}\n'
  } > "$out/$tag/side.json" || return 1
  echo "### side $tag: $label"
  sed 's/^/    /' "$out/$tag/side.json"
}
$INST default-baseline "$out/default-before.txt" || exit 2
write_side_json A "$sideA" || exit 2
write_side_json B "$sideB" || exit 2
[ -x "$RUNNER" ] || bash tools/compare-dll/runner/build.sh || exit 2
$INST secret || exit 2
secret_w=$(cygpath -w "$ROOT/build/secrets/sql-compare.txt")

# Item 1: loopback HTTP stub, only for a cases file with "http" cases (and not --no-stub).
stub_opt=()
# Review fix 4: decided from the parsed JSON (instance.py case-info), not by grep.
nhttp=$($INST case-info "$cases_w" http) || exit 2
if [ "$nhttp" -gt 0 ] && [ $nostub -eq 0 ]; then
  ports="$out/http-stub-ports.json"
  $PY tools/compare-dll/http_stub.py --ports-file "$ports" --log "$out/http-stub-requests.jsonl" \
      --parent-pid "$MYPID" > "$out/http-stub.log" 2>&1 &
  stub_pid=$!
  for _ in $(seq 1 50); do [ -f "$ports" ] && break; sleep 0.2; done
  [ -f "$ports" ] || { echo "http stub did not start (see $out/http-stub.log)"; exit 2; }
  cat "$out/http-stub.log"
  stub_opt=(--http-stub "$(cygpath -w "$ROOT/$ports")")
elif [ "$nhttp" -gt 0 ]; then
  echo "### --no-stub: every network call fails closed in the runner"
fi

if [ $nodb -eq 0 ]; then
  echo "### starting MSSQL\$SQLEXPRESS2019"
  $INST start || exit 2
fi

run_side() {   # <A|B> <original|baseline-006|rebuilt>
  local tag=$1 label=$2 dir="$out/$1"
  local side=rebuilt   # runner side type: the original is configured in its image, the others read database.conf
  [ "$label" = original ] && side=original
  cp "$cases" "$dir/cases.json"
  local map="$dir/guid-map.txt"
  rm -f "$map"
  local markers=""
  if [ $nodb -eq 0 ]; then
    echo "### [$tag $label] restore, grant, fixture"
    $INST restore || return 1
    $INST grant || return 1
    $INST fixture "$cases_w" || return 1
    $INST snapshot "$dir/rows-before.json" || return 1
    # Nit 13: leftover .xel files of a failed earlier run must not be read into this capture.
    rm -f build/compare-dll/xe/*.xel
    $INST capture-start "$tag" || return 1
  else
    markers="--no-markers"
  fi
  local died=""
  for dll in Database Clan; do
    p=$(dll_path "$label" "$dll")
    [ -f "$p" ] || { echo "missing $p"; return 1; }
    # The file must still be the one side.json recorded (compare.py checks the copy the runner loaded).
    [ "$(sha256sum "$p" | cut -d' ' -f1)" = "$(grep -o "\"$dll\": {[^}]*}" "$dir/side.json" | sed 's/.*"sha256": "\([0-9a-f]*\)".*/\1/')" ] \
      || { echo "$p changed since side.json was written"; return 1; }
    # Review fix 10: outer limit on the whole runner process (its own watchdog covers each call).
    budget=$($INST case-info "$cases_w" budget "$dll") || return 1
    rm -f "$dir/$dll.died"
    timeout --kill-after=15 "${budget}s" "$RUNNER" run "$side" "$(cygpath -w "$ROOT/$p")" "$cases_w" \
      "$(cygpath -w "$ROOT/$dir/$dll.json")" --secret "$secret_w" --tag "$tag" --guid-map "$(cygpath -w "$ROOT/$map")" \
      $markers "${stub_opt[@]}"
    rc=$?
    if [ $rc -eq 124 ] || [ $rc -eq 137 ]; then echo "dll-runner $side $dll: outer time limit ${budget} s hit"; return 1; fi
    # 3 = refusal or runner failure (Die): a tool error, never a result.
    [ $rc -eq 3 ] && return 1
    if [ $rc -ne 0 ]; then
      # 006-02 1e: the process ended during the run (e.g. a crash inside the DLL under test). Its
      # output holds the cases finished so far; compare.py reports the running case and every later
      # case of this DLL as DIFF "runner process ended". The other DLL, the capture and the snapshot go on.
      echo "dll-runner $side $dll: process ended with exit $rc during the run: recorded in $dir/$dll.died"
      echo "exit $rc" > "$dir/$dll.died"
      died="${died:+$died,}$dll"
    fi
  done
  if [ $nodb -eq 0 ]; then
    $INST capture-stop "$tag" "$dir/sql.json" --cases "$cases_w" --side "$tag-$side" --guid-map "$map" \
      ${died:+--died "$died"} || return 1
    $INST snapshot "$dir/rows-after.json" || return 1
  fi
  rm -f "$map"
}

run_side A "$sideA" || exit 2
run_side B "$sideB" || exit 2
echo "### compare ($mode: A = $sideA, B = $sideB)"
$PY tools/compare-dll/compare.py "$out/A" "$out/B" "$out"
