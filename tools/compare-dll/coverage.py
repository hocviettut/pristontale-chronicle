"""Coverage of the DLL comparison (phase 006-02, item 9): every export of the original Database.dll
and Clan.dll against the cases files and their latest original-vs-rebuilt report.

Run: python -I -X utf8 tools/compare-dll/coverage.py [--cases-dir DIR] [--runs-dir DIR]
     defaults: tools/compare-dll/cases, build/compare-dll

- The export list comes from the PE export tables of server/Database.dll.goc and
  server/Clan.dll.goc (pe_tables.py), not from headers. It must hold 101 and 11 names; any other
  count is a tool error.
- For every cases file <name>.json the latest run folder <name>-pilot[-nodb]-<time>/report.json
  is read (mode "pilot" = original vs rebuilt; "-nostub" demonstration runs are skipped). A
  report whose case list differs from the cases file is ignored (stale) and reported.
- Per export: number of cases, MATCH / DIFF, the distinct return values seen, SQL events and SQL
  errors (side A), HTTP requests the stub received (side A), and whether a main-path case passed
  (compare.py: "main_path": true, expect_return, no SQL error outside expect_errors,
  expect_rows; counted only when the case is a MATCH).
- Lists every ignore / low32 / now_offsets / expect_errors / wide expect_range / mask / no_sql /
  return_only use with its reason, and every export a cases file declares in "main_path_exempt".
- An export declared in a file's "main_path_exempt" (kind unreachable, unobservable or
  undefined_behaviour, with a reason) counts as covered without a main-path case only if all its
  cases are in current reports, at least one is a MATCH and none is a DIFF; it is listed under its
  kind with the reason, and the final line counts each kind separately. Declaring it while some case
  of the export (in any file) has "main_path": true is a contradiction (exit 1).
- A report counts only if it is current (review fix 3): A/ and B/cases.json byte-equal to the cases
  file, and the SHA-256 of every DLL the runner loaded equal to the current server/<Dll>.dll.goc
  (side A) and build/dll/<Dll>/<Dll>.dll (side B); a report with any run-level DIFF counts for no case.
- Phase 009: a report that records its sides ("sides" in report.json, from run.sh side.json) counts
  only with side A labelled "original" and side B "rebuilt"; a baseline-006 side (today byte-equal to
  build/dll, so the SHA-256 check alone would accept it) makes the report stale. Reports made before
  phase 009 have no "sides" and are taken as original vs rebuilt by their folder name and SHA-256.
  Review of b2fffb9: a report of the phase 009 compare.py ("pair" or "report_format" key present) counts
  only with pair "original-rebuilt", both sides labelled and no side_path_override (negative-test paths);
  an unlabelled run of the new compare.py (pair null) is stale.
- Phase 009: an EXPECTED-DIFF case (intended difference, expect_diff) is neither a MATCH nor a DIFF:
  it is counted in column "XD", never as the MATCH an export needs, and its main path never counts
  (only a MATCH case's main path does). Any status other than MATCH / EXPECTED-DIFF counts as a DIFF.
  Every expect_diff is listed with its fix id, pairs, fields and reason.
Exit code: 0 every export has cases all run in a current report, no DIFF, at least one MATCH and a
passed main-path case; 1 otherwise; 2 tool error.
"""
import glob
import json
import os
import re
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)
import instance    # noqa: E402
import pe_tables   # noqa: E402

EXPECTED = {'Database': 101, 'Clan': 11}
STAMP_RX = re.compile(r'-(\d{8}-\d{6})$')


class ToolError(Exception):
    pass


def export_lists():
    out = {}
    for dll, n in EXPECTED.items():
        path = os.path.join(ROOT, 'server', dll + '.dll.goc')
        names = pe_tables.PE(path).export_names()
        if len(names) != n or len(set(names)) != n:
            raise ToolError('%s: %d export names (%d distinct), expected %d' % (path, len(names), len(set(names)), n))
        out[dll] = names
    return out


def latest_report(runs_dir, name):
    best = None
    for d in glob.glob(os.path.join(runs_dir, name + '-pilot-*')) + glob.glob(os.path.join(runs_dir, name + '-pilot')):
        base = os.path.basename(d)
        rest = base[len(name) + len('-pilot'):]
        if not re.fullmatch(r'(-nodb)?-\d{8}-\d{6}', rest):
            continue   # other mode, or a -nostub demonstration run
        rep = os.path.join(d, 'report.json')
        if not os.path.exists(rep):
            continue
        stamp = STAMP_RX.search(base).group(1)
        if best is None or stamp > best[0]:
            best = (stamp, d, rep)
    return best


def sha256_file(path):
    import hashlib
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def stale_reason(run_dir, cases_path, report):
    """None if the report belongs to the current cases file and the current DLLs, else why not
    (review fix 3): both sides' cases.json byte for byte equal to the cases file; the SHA-256 of
    every loaded DLL (runner output) equal to the current server/<Dll>.dll.goc (side A, original)
    and build/dll/<Dll>/<Dll>.dll (side B, rebuilt)."""
    with open(cases_path, 'rb') as f:
        cur = f.read()
    for side in ('A', 'B'):
        p = os.path.join(run_dir, side, 'cases.json')
        if not os.path.exists(p):
            return 'no %s/cases.json' % side
        with open(p, 'rb') as f:
            if f.read() != cur:
                return '%s/cases.json differs from the cases file' % side
    shas = report.get('dll_sha256')
    if not shas:
        return 'report has no DLL SHA-256 (older tooling)'
    # Review of b2fffb9, finding 6: a report written by the phase 009 compare.py always holds "pair" (null
    # without side.json) and "report_format" from the review on; such a report counts only with pair
    # original-rebuilt, both sides labelled, and real side.json paths. Only reports made before phase 009 (no
    # "pair" key at all) fall back to the SHA-256 check below.
    if 'pair' in report or 'report_format' in report or 'sides' in report:
        if report.get('pair') != 'original-rebuilt':
            return ('pair %r is not original-rebuilt (a report of the phase 009 compare.py without side labels or of '
                    'another pair never counts)' % report.get('pair'))
        if report.get('side_path_override'):
            return 'side.json paths accepted by the negative-test override (side_path_override): a test report'
        for side, want in (('A', 'original'), ('B', 'rebuilt')):
            if not isinstance((report.get('sides') or {}).get(side), dict):
                return 'side %s has no label in the report' % side
    sides = report.get('sides') or {}
    for side, want in (('A', 'original'), ('B', 'rebuilt')):
        got = (sides.get(side) or {}).get('label') if isinstance(sides.get(side), dict) else None
        if sides.get(side) is not None and got != want:
            return 'side %s is %r, not %r: only original-vs-rebuilt reports count for coverage' % (side, got, want)
    if report.get('pair') not in (None, 'original-rebuilt'):
        return 'pair %r is not original-rebuilt' % report.get('pair')
    for side, tmpl in (('A', os.path.join(ROOT, 'server', '%s.dll.goc')),
                       ('B', os.path.join(ROOT, 'build', 'dll', '%s', '%s.dll'))):
        for dll, sha in sorted((shas.get(side) or {}).items()):
            cur_path = tmpl % ((dll,) if side == 'A' else (dll, dll))
            if not os.path.exists(cur_path) or sha256_file(cur_path) != sha:
                return 'side %s %s.dll is not the current %s' % (side, dll, os.path.relpath(cur_path, ROOT))
    return None


def main(argv):
    cases_dir = argv[argv.index('--cases-dir') + 1] if '--cases-dir' in argv else os.path.join(HERE, 'cases')
    runs_dir = argv[argv.index('--runs-dir') + 1] if '--runs-dir' in argv else os.path.join(ROOT, 'build', 'compare-dll')
    exports = export_lists()
    print('exports (PE export tables): Database.dll.goc %d, Clan.dll.goc %d' % (len(exports['Database']),
                                                                               len(exports['Clan'])))
    per = {(dll, e): [] for dll, names in exports.items() for e in names}
    uses, problems, run_level_bad = [], [], set()
    masks, no_sql, exempt, diffs = [], [], {}, []
    contradictions = 0
    for path in sorted(glob.glob(os.path.join(cases_dir, '*.json'))):
        name = os.path.splitext(os.path.basename(path))[0]
        try:
            spec = json.load(open(path, encoding='utf-8'))
            instance.validate_cases(spec)
            for key, (kind, why) in instance.validate_exempt(spec).items():
                exempt.setdefault(key, []).append((name, kind, why))
        except (ValueError, instance.CaseError) as e:
            raise ToolError('%s: %s' % (path, e))
        rep = latest_report(runs_dir, name)
        report = None
        if rep:
            report = json.load(open(rep[2], encoding='utf-8'))
            why = stale_reason(rep[1], path, report)
            if why:
                problems.append('%s: latest report %s is stale (%s): ignored' % (name, rep[1], why))
                report = None
            elif report.get('run_level'):
                run_level_bad.add(name)
                problems.append('%s: latest report %s has %d run-level DIFF(s): none of its cases counts'
                                % (name, rep[1], len(report['run_level'])))
        else:
            problems.append('%s: no original-vs-rebuilt report under %s' % (name, runs_dir))
        byid = {r['id']: r for r in report['cases']} if report and name not in run_level_bad else {}
        for c in spec['cases']:
            key = (c['dll'], c.get('export'))
            if key not in per:
                problems.append('%s: case %s: %s has no export %r' % (name, c['id'], c['dll'], c.get('export')))
                continue
            per[key].append((name, c, byid.get(c['id'])))
            for k in instance.REASON_KEYS:
                if c.get(k):
                    why = (c.get('reasons') or {}).get(k) or c.get('reason')
                    uses.append('%s/%s %s %s: %s' % (name, c['id'], k, json.dumps(c[k]), why))
            if isinstance(c.get('expect_range'), list) and instance.wide_range(c['expect_range']):
                uses.append('%s/%s expect_range %s (wide): %s' % (name, c['id'], json.dumps(c['expect_range']),
                                                                  (c.get('reasons') or {}).get('expect_range')))
            for m in c.get('mask', []):
                masks.append('%s/%s mask %s %s: %s' % (name, c['id'], m['field'], json.dumps(m['regex']), m['reason']))
            if c.get('expect_diff'):
                ed = c['expect_diff']
                diffs.append('%s/%s %s.%s fix %s pairs %s fields %s: %s' % (
                    name, c['id'], c['dll'], c.get('export'), ed['fix'], ','.join(ed['pairs']), ','.join(ed['fields']),
                    ed['reason']))
            if c.get('no_sql'):
                ev = [k for k in ('expect_buffers', 'expect_http', 'expect_stdout', 'expect_log', 'return_only')
                      if k in c] + ['ptr view' for a in c.get('args') or [] if isinstance(a, dict) and a.get('view') == 'ptr']
                no_sql.append('%s/%s %s.%s evidence %s: %s%s' % (
                    name, c['id'], c['dll'], c['export'], '+'.join(ev), c['no_sql'],
                    ' | return_only: %s' % c['return_only'] if c.get('return_only') else ''))
    lines = ['%-9s %-26s %5s %5s %4s %3s %-18s %6s %6s %5s %5s' % ('dll', 'export', 'cases', 'MATCH', 'DIFF', 'XD',
                                                                 'returns', 'sql', 'errors', 'http', 'main')]
    missing = 0
    proven = 0
    by_kind = {k: 0 for k in instance.EXEMPT_KINDS}
    short_kind = {'unreachable': 'unr', 'unobservable': 'unobs', 'undefined_behaviour': 'ub'}
    for (dll, e), lst in sorted(per.items()):
        reps = [r for _, _, r in lst if r]
        n_match = sum(1 for r in reps if r['status'] == 'MATCH')
        # Phase 009: EXPECTED-DIFF is neither; any other status (unknown) counts as a DIFF.
        n_xd = sum(1 for r in reps if r['status'] == 'EXPECTED-DIFF')
        n_diff = sum(1 for r in reps if r['status'] not in ('MATCH', 'EXPECTED-DIFF'))
        rets = sorted({str(x) for r in reps for x in (r.get('ret_a'), r.get('ret_b'))})
        sql = sum(r.get('sql_a') or 0 for r in reps)
        errs = sum(len(r.get('sql_errors_a') or []) for r in reps)
        http = sum(r.get('http_wire_a') or 0 for r in reps)
        main = sum(1 for r in reps if r.get('main_path_ok') and r['status'] == 'MATCH')
        unrun = sum(1 for _, _, r in lst if not r)
        ex = exempt.get((dll, e))
        kinds = sorted({k for _, k, _ in ex or []})
        contradiction = bool(ex) and (any(c.get('main_path') for _, c, _ in lst) or len(kinds) > 1)
        if contradiction:
            contradictions += 1
            problems.append('%s.%s: declared in main_path_exempt (%s) but a case declares "main_path": true, or the '
                            'files disagree on the kind %s' % (dll, e, ', '.join(n for n, _, _ in ex), kinds))
        # Review fix 3: covered only with every case run in a current report, no DIFF, a passed main path
        # (or a declared main-path exemption, review of c40cd18 findings 1 and 2).
        ok = (bool(lst) and not unrun and n_diff == 0 and n_match > 0 and (main > 0 or bool(ex))
              and not contradiction)
        missing += not ok
        if ok and main > 0:
            proven += 1
        elif ok:
            by_kind[kinds[0]] += 1
        ret_txt = ','.join(rets)
        why = ('no case' if not lst else '%d case(s) without a current report' % unrun if unrun else
               '%d DIFF' % n_diff if n_diff else
               ('no MATCH (only %d EXPECTED-DIFF)' % n_xd if n_xd else 'no MATCH') if not n_match else
               'exemption declared and main_path set (or kinds differ)' if contradiction else
               'no main path (an EXPECTED-DIFF main path does not count)' if n_xd else 'no main path')
        lines.append('%-9s %-26s %5d %5d %4d %3d %-18s %6d %6d %5d %5s%s' % (
            dll, e, len(lst), n_match, n_diff, n_xd, ret_txt if len(ret_txt) <= 18 else ret_txt[:15] + '...', sql, errs,
            http, short_kind[kinds[0]] if ex and not main else main, '' if ok else '  <- ' + why))
    print('\n'.join(lines))
    print()
    for kind in instance.EXEMPT_KINDS:
        mine = sorted((k, v) for k, v in exempt.items() if any(x[1] == kind for x in v))
        print('main path exempt, kind %s (%d):' % (kind, len(mine)))
        for (dll, e), lst in mine:
            for n, k, why in lst:
                if k == kind:
                    print('  %s.%s (%s): %s' % (dll, e, n, why))
    print('no_sql main paths (%d):' % len(no_sql))
    for u in no_sql:
        print('  ' + u)
    print('masks (%d):' % len(masks))
    for u in masks:
        print('  ' + u)
    print('expect_diff (intended differences, phase 009) (%d):' % len(diffs))
    for u in diffs:
        print('  ' + u)
    print('ignore / low32 / now_offsets / expect_errors uses (%d):' % len(uses))
    for u in uses:
        print('  ' + u)
    for p in problems:
        print('NOTE: ' + p)
    print('coverage: %d exports: %d main path proven, %d unreachable, %d unobservable, %d undefined behaviour; '
          '%d not covered (no case, a case without a current report, a DIFF, no MATCH, or no passed main path '
          'and no exemption)' % (len(per), proven, by_kind['unreachable'], by_kind['unobservable'],
                                 by_kind['undefined_behaviour'], missing))
    bad = contradictions or any('has no export' in p for p in problems)
    return 1 if missing or bad else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    try:
        sys.exit(main(sys.argv[1:]))
    except (ToolError, pe_tables.PEError, OSError) as e:
        print('coverage: TOOL ERROR: %s' % e)
        sys.exit(2)
    except Exception as e:
        print('coverage: TOOL ERROR: %s: %s' % (type(e).__name__, e))
        sys.exit(2)
