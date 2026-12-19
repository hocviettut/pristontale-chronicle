"""Negative tests of the comparison tooling (phase 006-01, review fixes). Each test must give the
expected verdict: DIFF (compare.py exit 1), tool error (compare.py exit 2) or a runner refusal
(dll-runner exit 3). A test that gets MATCH instead fails.

Run: python -I -X utf8 tools/compare-dll/negative_tests.py <saved database-mode run dir>
     e.g. build/compare-dll/pilot-self-rebuilt-<time>  (needs A/ and B/ with sql.json)

- runner tests load build/dll/Database/Database.dll (rebuilt) without markers and without a
  connection: nothing reaches SQL Server
- compare tests copy the saved run into a temp folder under build/compare-dll/negtest/ and
  change one thing on one side
- capture tests run instance.py split-test (offline)
- review of c40cd18 (review_c40cd18_tests): exemption kinds, mask bounds and cap, return_only allow-list,
  hex evidence, log-shaped expect_log, wide expect_range. `<run dir> --tools DIR` runs only that group
  against the compare.py / instance.py in DIR (e.g. the c40cd18 files) to show what the old code let pass
- 006-02 tests: HTTP section, <PTR> / <NULL>, SYSTEMTIME, timeout (edited and a real runner
  timeout: SQLLogon against the STOPPED instance with "timeout": 2), stdout, temp-folder prefix,
  failed cursor open (@p1=0), now_offsets, expectations and their reasons, IP allow-list (runner
  and cases file), config parity, the run lock (stale pid; a second run.sh waits)
- phase 009 (phase009_*): side.json labels and SHA-256, expect_diff in both directions and per pair,
  the run-level row accounting, expect_sql_contains / expect_sql_absent and their width rules, per_side
  by run letter and by label, coverage with EXPECTED-DIFF and labelled reports, run.sh --a / --b (a real
  --no-db baseline-006 vs rebuilt run), the baseline's config measured through the PDB in its own
  folder. `<run dir> --only-009` runs only this group.
- review of b2fffb9 (review_b2fffb9_tests, in the phase 009 group): expect_sql_absent on an empty capture or
  hidden by a mask, expect_diff only with the fixed side's absolute assertions (expect_exception,
  expect_sql_literal), declared row numbers, null expect_rows keys per run, per-side expect_errors,
  side.json paths per label (override CMPDLL_TEST_SIDE_PATHS=1), timeout / runner death with expect_diff.
  `<run dir> --tools DIR --group 009` runs the phase 009 compare / coverage groups and this group against
  the tooling in DIR (put it two levels below the repo root, e.g. build/tools-b2fffb9).
- 009 Step 2, tool gaps G1 / G2 (gaps_g1_g2_tests, in the phase 009 group and in `--group 009`): per_side
  expect_log_absent (no log line of the side matches, raw or normalised; each regex matches a log line of the
  other side of the active pair; only with expect_diff, on a side of its pairs; width rules) and
  expect_http_none (no call on the side, the other side's request reached the stub; needs an "http" mode);
  the log rule (fixed side's log = other side's minus the absent lines plus the expect_log lines, order kept)
  and expect_log as a list.
- review of d72db58 (review_d72db58_tests, in the phase 009 group and in `--group 009`): expect_log entries one
  added line each in list order and in their named file, never a line of the other side; expect_http exactly the
  fixed side's requests; GUID format of kept lines; expect_log_absent one removed line per entry in order, no
  export-name allowance; one empty line after an added line in the same file; the relative keys need their field.
- review of 4810bd3 (review_4810bd3_tests, same groups): added lines anchored where lines were removed / after an
  "after" anchor / at the end of the file; the fixed side's HTTP calls, send count, headers and body pinned;
  expect_http literal path; fixed-side expect_log without the export-name allowance; case window across midnight;
  the empty line after a removed line; log files paired by name.
- expect_sql_none (sql_none_tests, same groups): zero SQL events on the fixed side with a working capture, at
  least one completed event on the other side, "sql" in expect_diff fields; the own part isolated (pair not active).
- third review of the compare tool (review_6545da0_tests, same groups): GUID numbers per case; the fixed side's
  WinInet calls argument for argument or per_side expect_http_calls; changed requests paired by order; exact "sql"
  delta (one entry per added / removed statement, cursor follow-ups with their statement); exact "out" delta; an
  "after" anchor that matches no line.
- Step 3c tool additions (step3c_tool_tests, same groups): expect_out_unchanged (whole buffer as filled, captured,
  canary intact); absolute expect_sql_none with the capture proven live; expect_log {"line_exact": ""}.
- review of the round 3 patch (review_r3_tests, same groups): the rest of a declared out buffer is the runner's fill
  and its canary intact; line_exact only as an added line of a listed "log" field; declaring SQL entries narrow and
  matching no statement of the other side; GUID format of kept statements and WinInet calls; cursor follow-ups only
  after sp_cursoropen, compared and consistent; fixed-side SQL error counts; the object of an HttpOpenRequestA that
  never sends; top-level expect_sql_none not proven live.
- round 4 gaps and round 5 (review_r4_gap_tests, review_r5_tests, same groups): the tail after a hex prefix, a failed
  open with a follow-up, a removed open without its close; added statements declared by a full-statement regex
  (a fragment or a literal declares none); GUID shapes on declared buffers, calls, log lines, statements and paired
  headers; expect_sql_absent on the raw decoded statement and the removed-statement predicate on the decoded text;
  expect_sql_rows; expect_errors declared in two applicable sets.
"""
import copy
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)          # -I does not add the script folder
sys.dont_write_bytecode = True    # no __pycache__ in tools/
RUNNER = os.path.join(ROOT, 'build', 'compare-dll', 'bin', 'dll-runner.exe')
SECRET = os.path.join(ROOT, 'build', 'secrets', 'sql-compare.txt')
REBUILT_DB = os.path.join(ROOT, 'build', 'dll', 'Database', 'Database.dll')
PY = [sys.executable, '-I', '-X', 'utf8']
WORK = os.path.join(ROOT, 'build', 'compare-dll', 'negtest')
TOOLS = HERE   # folder of compare.py / instance.py under test (--tools: another folder, review group only)
results = []


def check(name, got, want, detail=''):
    ok = got == want
    results.append(ok)
    print('%-4s %-66s exit %s (want %s)%s' % ('PASS' if ok else 'FAIL', name, got, want,
                                              (' | ' + detail) if detail else ''))


def compare(a, b, env=None, width=150):
    r = subprocess.run(PY + [os.path.join(TOOLS, 'compare.py'), a, b, os.path.dirname(a)],
                       capture_output=True, text=True, encoding='utf-8', errors='replace',
                       env=dict(os.environ, **env) if env else None)
    lines = [l for l in r.stdout.splitlines() if l.startswith('DIFF') or 'TOOL ERROR' in l]
    return r.returncode, (lines[0] if lines else (r.stdout.strip().splitlines() or [''])[-1])[:width]


def expect(name, want, a, b):
    rc, msg = compare(a, b)
    check(name, rc, want, msg)


def expect_msg(name, want, sub, a, b, env=None):
    """Exit code and a substring of the first DIFF / TOOL ERROR line (review of b2fffb9, finding 7: a refusal
    for another reason must not pass the test)."""
    rc, msg = compare(a, b, env=env, width=600)
    check(name, (rc, sub in msg), (want, True), msg[:150] if sub in msg else 'message lacks %r: %s' % (sub, msg[:150]))


def runner(cases, out):
    r = subprocess.run([RUNNER, 'run', 'rebuilt', REBUILT_DB, cases, out, '--secret', SECRET, '--tag', 'A',
                        '--no-markers'], capture_output=True, text=True, errors='replace')
    msg = (r.stderr.strip().splitlines() or r.stdout.strip().splitlines() or [''])[-1]
    return r.returncode, msg[:150]


def write_json(path, obj):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(obj, f, indent=1)


def read_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def fresh(base, name):
    d = os.path.join(WORK, name)
    if os.path.exists(d):
        shutil.rmtree(d)
    shutil.copytree(base, d)
    return os.path.join(d, 'A'), os.path.join(d, 'B')


def edit_case(side_dir, dll, cid, fn):
    p = os.path.join(side_dir, dll + '.json')
    j = read_json(p)
    for c in j['cases']:
        if c['id'] == cid:
            fn(c)
    write_json(p, j)


def find_case_with(side_dir, pred):
    for dll in ('Database', 'Clan'):
        p = os.path.join(side_dir, dll + '.json')
        if os.path.exists(p):
            for c in read_json(p)['cases']:
                if pred(c):
                    return dll, c
    return None, None


def runner_tests():
    os.makedirs(WORK, exist_ok=True)
    base = {'config': {'server_name': 'CmpServer'}}
    good = {'id': 'getservername', 'dll': 'Database', 'export': 'GetServerName',
            'args': [{'type': 'out', 'size': 64}]}
    # 1. bogus export name: recorded as a runner error; compare must DIFF even with the same error both sides
    p = os.path.join(WORK, 'bogus-export.json')
    write_json(p, dict(base, cases=[dict(good, id='bogus', export='NoSuchExport')]))
    d = os.path.join(WORK, 'bogus-export-run')
    for s in ('A', 'B'):
        os.makedirs(os.path.join(d, s), exist_ok=True)
        shutil.copy(p, os.path.join(d, s, 'cases.json'))
        rc, msg = runner(p, os.path.join(d, s, 'Database.json'))
        if rc != 0:
            check('runner: bogus export recorded (side %s)' % s, rc, 0, msg)
        else:   # the runner leaves its temp folder (DLL copy) to the caller, as run.sh does
            tmp = read_json(os.path.join(d, s, 'Database.json')).get('tmp_dir')
            if tmp and 'cmpdll-' in os.path.basename(tmp) and os.path.isdir(tmp):
                shutil.rmtree(tmp, ignore_errors=True)
    expect('compare: same "export not found" on both sides -> DIFF', 1, os.path.join(d, 'A'), os.path.join(d, 'B'))
    # 2-5. invalid cases files: the runner refuses before loading the DLL
    bad = {
        'case with "dll":"clan"': [good, dict(good, id='c2', dll='clan')],
        'case without "dll"': [good, {k: v for k, v in dict(good, id='c3').items() if k != 'dll'}],
        'duplicate case id': [good, dict(good)],
        'zero cases': [],
    }
    for name, cases in bad.items():
        p = os.path.join(WORK, 'bad-cases.json')
        write_json(p, dict(base, cases=cases))
        rc, msg = runner(p, os.path.join(WORK, 'bad-cases-out.json'))
        check('runner refuses: %s' % name, rc, 3, msg)


def compare_tests(base):
    # Sanity: the saved run itself compares as recorded (self-test: 0 DIFF expected)
    a, b = fresh(base, 'unchanged')
    rc, msg = compare(a, b)
    check('compare: unchanged copy of the saved self-test -> MATCH', rc, 0, msg)

    # Cases file problems (as copied by run.sh): tool error, never MATCH
    def spec_edit(name, fn, both=True):
        a, b = fresh(base, 'spec')
        for s in ((a, b) if both else (b,)):
            j = read_json(os.path.join(s, 'cases.json'))
            fn(j)
            write_json(os.path.join(s, 'cases.json'), j)
        expect('compare: %s -> tool error' % name, 2, a, b)
    spec_edit('a case with "dll":"clan"', lambda j: j['cases'][-1].__setitem__('dll', 'clan'))
    spec_edit('duplicate case id', lambda j: j['cases'].append(copy.deepcopy(j['cases'][0])))
    spec_edit('zero cases', lambda j: j.__setitem__('cases', []))
    spec_edit('cases file lists a case the runner never ran (no output, no markers)',
              lambda j: j['cases'].insert(1, dict(j['cases'][0], id='extra-case')))
    spec_edit('A and B used different cases files', lambda j: j['cases'][0].__setitem__('export', 'X'), both=False)

    # A case missing from one runner output
    a, b = fresh(base, 'missing-case')
    j = read_json(os.path.join(b, 'Database.json'))
    j['cases'] = j['cases'][1:]
    write_json(os.path.join(b, 'Database.json'), j)
    expect('compare: case missing from B Database.json -> tool error', 2, a, b)

    # sql.json that dropped a case's markers / order differs
    a, b = fresh(base, 'sql-order')
    j = read_json(os.path.join(b, 'sql.json'))
    gone = j['order'].pop(0)
    j['cases'].pop(gone)
    write_json(os.path.join(b, 'sql.json'), j)
    expect('compare: sql.json without one case (marker dropped) -> tool error', 2, a, b)

    # Missing snapshot
    a, b = fresh(base, 'no-snapshot')
    os.remove(os.path.join(b, 'rows-after.json'))
    expect('compare: rows-after.json missing on B -> tool error', 2, a, b)
    a, b = fresh(base, 'no-sql')
    os.remove(os.path.join(a, 'sql.json'))
    expect('compare: sql.json missing on A -> tool error', 2, a, b)

    # Time values: find a SQL event or log line with a date-time of "now"
    import re
    # Both styles occur: YYYY-MM-DD hh:mm:ss and MM-DD-YYYY hh:mm:ss (SQLLogout, CharLog...).
    ymd_rx = re.compile(r'(?<!\d)(?P<y>\d{4})-(?P<mo>\d{2})-(?P<d>\d{2}) (?P<h>\d{2}):(?P<mi>\d{2}):(?P<s>\d{2})(?!\d)')
    mdy_rx = re.compile(r'(?<!\d)(?P<mo>\d{2})-(?P<d>\d{2})-(?P<y>\d{4}) (?P<h>\d{2}):(?P<mi>\d{2}):(?P<s>\d{2})(?!\d)')

    def render(p, style, h=None):
        h = p['h'] if h is None else '%02d' % h
        if style == 'ymd':
            return '%s-%s-%s %s:%s:%s' % (p['y'], p['mo'], p['d'], h, p['mi'], p['s'])
        return '%s-%s-%s %s:%s:%s' % (p['mo'], p['d'], p['y'], h, p['mi'], p['s'])

    def time_edit(name, fn):
        a, b = fresh(base, 'time')
        sj = read_json(os.path.join(b, 'sql.json'))
        for cid in sj['order']:
            for e in sj['cases'][cid]:
                t = e.get('text') or ''
                for style, rx in (('ymd', ymd_rx), ('mdy', mdy_rx)):
                    m = rx.search(t)
                    if m and m.group('y') >= '2026':
                        new = fn(m.group(0), m.groupdict(), style)
                        e['text'] = t[:m.start()] + new + t[m.end():]
                        write_json(os.path.join(b, 'sql.json'), sj)
                        expect('compare: %s (case %s, %s) -> DIFF' % (name, cid, style.upper()), 1, a, b)
                        return
        check('compare: %s: no date-time literal found in the saved run' % name, None, 1)
    time_edit('time with milliseconds added', lambda o, p, st: o + '.123')
    time_edit('time with "T" separator', lambda o, p, st: o.replace(' ', 'T'))
    time_edit('time shifted by -7 h (UTC instead of local)', lambda o, p, st: render(p, st, (int(p['h']) - 7) % 24))
    time_edit('date-time in the other format (YMD <-> MDY)', lambda o, p, st: render(p, 'mdy' if st == 'ymd' else 'ymd'))

    # Log line time prefix outside the case window
    a, b = fresh(base, 'log-prefix')
    dll, c = find_case_with(b, lambda c: any(x['lines'] for x in c.get('log', [])))
    if c:
        def shift(c):
            line = c['log'][0]['lines'][0]
            hh = (int(line[:2]) + 1) % 24
            c['log'][0]['lines'][0] = '%02d%s' % (hh, line[2:])
        edit_case(b, dll, c['id'], shift)
        expect('compare: log time prefix one hour off (case %s) -> DIFF' % c['id'], 1, a, b)

    # GUIDs
    gtok = re.compile(r'<GUID#(\d+):([NULM]{5})>')

    def guid_edit(name, fn):
        a, b = fresh(base, 'guid')
        dll, c = find_case_with(b, lambda c: any(gtok.search(x['text']) for x in c.get('buffers', [])))
        if not c:
            check('compare: %s: no numbered GUID in the saved run' % name, None, 1)
            return

        def ed(c):
            for x in c['buffers']:
                if gtok.search(x['text']):
                    x['text'] = gtok.sub(fn, x['text'], count=1)
                    return
        edit_case(b, dll, c['id'], ed)
        expect('compare: %s (case %s) -> DIFF' % (name, c['id']), 1, a, b)
    guid_edit('nil GUID instead of a session GUID', lambda m: '00000000-0000-0000-0000-000000000000')
    guid_edit('another GUID (number changed)', lambda m: '<GUID#%d:%s>' % (int(m.group(1)) + 7, m.group(2)))
    guid_edit('GUID upper-case vs lower-case', lambda m: '<GUID#%s:%s>' % (m.group(1), m.group(2).replace('U', 'L')))

    # Nit 8: bytes after the 4-byte view
    a, b = fresh(base, 'hex-tail')
    dll, c = find_case_with(b, lambda c: any('i32' in x and len(x['hex']) > 8 for x in c.get('buffers', [])))
    if c:
        def ed(c):
            for x in c['buffers']:
                if 'i32' in x and len(x['hex']) > 8:
                    h = x['hex']
                    x['hex'] = h[:8] + ('00' if h[8:10] != '00' else '01') + h[10:]
                    return
        edit_case(b, dll, c['id'], ed)
        expect('compare: byte 4 of a 4-byte-view buffer changed (case %s) -> DIFF' % c['id'], 1, a, b)

    # Nit 9: XE result / row_count / severity
    def sql_field(name, key, value, event):
        a, b = fresh(base, 'xe-field')
        sj = read_json(os.path.join(b, 'sql.json'))
        for cid in sj['order']:
            for e in sj['cases'][cid]:
                if e['event'] == event:
                    e[key] = value(e.get(key))
                    write_json(os.path.join(b, 'sql.json'), sj)
                    expect('compare: XE %s changed (case %s) -> DIFF' % (name, cid), 1, a, b)
                    return
        check('compare: XE %s: no %s event in the saved run' % (name, event), None, 1)
    sql_field('row_count', 'row_count', lambda v: (v or 0) + 1, 'rpc_completed')
    sql_field('result', 'result', lambda v: 'Error' if v != 'Error' else 'OK', 'rpc_completed')
    sql_field('severity', 'severity', lambda v: (v or 0) + 1, 'error_reported')

    # Nit 11: low32 with a minus sign: same low 32 bits -> MATCH, different -> DIFF
    for name, va, vb, want in (('negative, same low 32 bits', '-4294967295', '1', 0),
                               ('negative, different low 32 bits', '-5', '5', 1)):
        a, b = fresh(base, 'low32')
        ok = True
        for s, v in ((a, va), (b, vb)):
            dll, c = find_case_with(s, lambda c: c['id'] == 'charlog')
            if not c or not c.get('log'):
                ok = False
                break

            def ed(c, v=v):
                import re as _re
                c['log'][0]['lines'][0] = _re.sub(r'(CharLog \S+ )-?\d+', lambda m: m.group(1) + v,
                                                  c['log'][0]['lines'][0])
            edit_case(s, dll, 'charlog', ed)
        if ok:
            rc, msg = compare(a, b)
            check('compare: CharLog low32 %s' % name, rc, want, msg)

    # Finding 1 on saved outputs: same runner error on both sides
    a, b = fresh(base, 'runner-error')
    for s in (a, b):
        edit_case(s, 'Database', read_json(os.path.join(s, 'Database.json'))['cases'][0]['id'],
                  lambda c: c.__setitem__('error', 'export not found'))
    expect('compare: same runner error on both sides (saved run) -> DIFF', 1, a, b)


# ---------------------------------------------------------------------------
# 006-02 Step 1: new features and nit fixes
# ---------------------------------------------------------------------------
def edit_spec(dirs, cid, fn):
    """Edit the cases file copy of both sides (A and B must stay identical)."""
    for s in dirs:
        j = read_json(os.path.join(s, 'cases.json'))
        for c in j['cases']:
            if c['id'] == cid:
                fn(c)
        write_json(os.path.join(s, 'cases.json'), j)


def pair(base, name, cid, fa, fb, spec=None):
    """Fresh copy; fa / fb edit case cid in A / B runner output; spec edits the cases file of both."""
    a, b = fresh(base, name)
    if spec:
        edit_spec((a, b), cid, spec)
    for s, fn in ((a, fa), (b, fb)):
        if fn:
            dll = 'Clan' if find_case_with(s, lambda c: c['id'] == cid)[0] == 'Clan' else 'Database'
            edit_case(s, dll, cid, fn)
    return a, b


def new_compare_tests(base):
    import re
    tmp_a = read_json(os.path.join(base, 'A', 'Database.json'))['tmp_dir']
    tmp_b = read_json(os.path.join(base, 'B', 'Database.json'))['tmp_dir']
    wire = {'kind': '200', 'request_line': 'GET /sodrecord.asp?sno=1 HTTP/1.0',
            'headers': [['Host', '127.0.0.1:<stub-200>'], ['User-Agent', 'CI App']], 'body_len': 0}
    call = {'fn': 'InternetConnectA', 'host': 'www.example.invalid', 'port': 80, 'action': 'rewritten to 127.0.0.1:<stub-200>'}

    def http(c, line=None, host=None):
        w = dict(wire, request_line=line or wire['request_line'])
        c['http'] = {'mode': '200', 'stub': True, 'calls': [dict(call, host=host or call['host'])], 'wire': [w]}
    a, b = pair(base, 'http', 'getgpcode', http, http)
    with open(os.path.join(os.path.dirname(a), 'http-stub-requests.jsonl'), 'w') as f:
        f.write('{"kind": "200"}\n{"kind": "200"}\n')   # the stub log must hold the 2 recorded requests
    expect('006-02 compare: same HTTP section on both sides (stub log holds both requests) -> MATCH', 0, a, b)
    a, b = pair(base, 'http', 'getgpcode', http, lambda c: http(c, line='GET /sodrecord.asp?sno=2 HTTP/1.0'))
    expect('006-02 compare: HTTP request line changed -> DIFF', 1, a, b)
    a, b = pair(base, 'http', 'getgpcode', http, lambda c: http(c, host='other.example.invalid'))
    expect('006-02 compare: HTTP host asked before the rewrite changed -> DIFF', 1, a, b)
    a, b = pair(base, 'http', 'getgpcode', http, lambda c: c.pop('http', None))
    expect('006-02 compare: HTTP section on one side only -> DIFF', 1, a, b)

    def ptr(v):
        def f(c):
            c['buffers'].append({'arg': 99, 'type': 'out', 'text': '', 'ptr': v, 'hex': 'pppppppp', 'overflow': False})
        return f
    a, b = pair(base, 'ptr', 'getgpcode', ptr('<PTR>'), ptr('<PTR>'))
    expect('006-02 compare: <PTR> vs <PTR> -> MATCH', 0, a, b)
    a, b = pair(base, 'ptr', 'getgpcode', ptr('<PTR>'), ptr('<NULL>'))
    expect('006-02 compare: <PTR> vs <NULL> -> DIFF', 1, a, b)

    def st(v):
        def f(c):
            c['buffers'].append({'arg': 98, 'type': 'buf', 'text': '', 'systemtime': v, 'hex': '00' * 16, 'overflow': False})
        return f
    a, b = pair(base, 'systemtime', 'getgpcode', st('2018-03-01 10:00:00.000 dow=4'), st('2018-03-01 10:00:01.000 dow=4'))
    expect('006-02 compare: SYSTEMTIME one second apart (fixed date) -> DIFF', 1, a, b)

    a, b = pair(base, 'timeout', 'getgpcode', None, lambda c: c.__setitem__('timeout', 60))
    expect('006-02 compare: case timed out on one side -> DIFF', 1, a, b)

    a, b = pair(base, 'stdout', 'getgpcode', lambda c: c.__setitem__('stdout', 'hello'),
                lambda c: c.__setitem__('stdout', 'hellO'))
    expect('006-02 compare: stdout differs -> DIFF', 1, a, b)

    # nit 10: a path in front of the temp folder is kept
    def logline(prefix, tmp):
        def f(c):
            c['log'] = [{'file': 'x.log', 'lines': ['open %s%s\\Logs\\x.log' % (prefix, tmp)]}]
        return f
    a, b = pair(base, 'tmp', 'getgpcode', logline('', tmp_a), logline('', tmp_b))
    expect('006-02 compare: temp folder path on both sides -> MATCH', 0, a, b)
    a, b = pair(base, 'tmp', 'getgpcode', logline('', tmp_a), logline('D:\\other\\', tmp_b))
    expect('006-02 compare: a path in front of the temp folder is kept -> DIFF', 1, a, b)

    # nit 10: cursor open that failed (handle 0) vs a real handle
    a, b = fresh(base, 'cursor')
    sj = read_json(os.path.join(b, 'sql.json'))
    done = False
    for cid in sj['order']:
        for e in sj['cases'][cid]:
            t = e.get('text') or ''
            m = re.search(r'(?i)set @p1=([1-9]\d*)', t)
            if m and not done:
                e['text'] = t[:m.start(1)] + '0' + t[m.end(1):]
                done = cid
    write_json(os.path.join(b, 'sql.json'), sj)
    if done:
        expect('006-02 compare: cursor open failed (@p1=0) vs a real handle (case %s) -> DIFF' % done, 1, a, b)
    else:
        check('006-02 compare: no cursor handle in the saved run', None, 1)

    # now_offsets: a log line with a time 30 days ahead of the case's own t_start
    import datetime as _dt
    for name, days_a, days_b, offs, want in (
            ('now+30d on both sides, offset 30d listed', 30, 30, [30 * 86400], 0),
            ('now+30d on both sides, no offset listed (literal compared)', 30, 30, None, 1),
            ('now+30d vs now+31d (off by one day), offset 30d listed', 30, 31, [30 * 86400], 1),
            ('now+30d vs now+31d, offsets 30d and 31d listed (each side keeps its own offset)', 30, 31,
             [30 * 86400, 31 * 86400], 1)):
        def line(days):
            def f(c):
                d = _dt.datetime.fromtimestamp(c['t_start']) + _dt.timedelta(days=days)
                c['log'] = [{'file': 'x.log', 'lines': ['expiry %s' % d.strftime('%Y-%m-%d %H:%M:%S')]}]
            return f
        spec = None
        if offs:
            spec = lambda c, offs=offs: (c.__setitem__('now_offsets', offs), c.__setitem__(   # noqa: E731
                'reasons', {'now_offsets': 'test: expiry date 30 days ahead'}))
        a, b = pair(base, 'now-offsets', 'getgpcode', line(days_a), line(days_b), spec=spec)
        expect('006-02 compare: now_offsets: %s -> %s' % (name, 'MATCH' if want == 0 else 'DIFF'), want, a, b)

    # Expectations (main path)
    def spec_set(**kw):
        def f(c):
            for k, v in kw.items():
                c[k] = v
        return f
    a, b = pair(base, 'expect', 'logon-ok', None, None, spec=spec_set(main_path=True, expect_return=1))
    expect('006-02 compare: main_path, expect_return right, no SQL error -> MATCH', 0, a, b)
    a, b = pair(base, 'expect', 'logon-ok', None, None, spec=spec_set(main_path=True, expect_return=7))
    expect('006-02 compare: main_path, expect_return wrong on both sides -> DIFF (expectation)', 1, a, b)
    a, b = pair(base, 'expect', 'logon-quote', None, None, spec=spec_set(main_path=True, expect_return=0))
    expect('006-02 compare: main_path with SQL errors and no expect_errors -> DIFF (expectation)', 1, a, b)
    errs = sorted({e['error_number'] for e in read_json(os.path.join(base, 'A', 'sql.json'))['cases']['logon-quote']
                   if e['event'] == 'error_reported'})
    a, b = pair(base, 'expect', 'logon-quote', None, None,
                spec=spec_set(main_path=True, expect_return=0, expect_errors=errs,
                              reasons={'expect_errors': 'test: the quote breaks the SQL on both sides'}))
    expect('006-02 compare: main_path with the SQL errors listed in expect_errors -> MATCH', 0, a, b)
    a, b = pair(base, 'expect', 'logon-quote', None, None,
                spec=spec_set(main_path=True, expect_return=0, expect_errors=errs))
    expect('006-02 compare: expect_errors without a reason -> tool error', 2, a, b)

    def rows(before, after):
        def f(c):
            c['rows'] = {'GameLogDB.TestTable': {'table': 'GameLogDB.dbo.TestTable', 'before': before, 'after': after}}
        return f
    a, b = pair(base, 'expect', 'logon-ok', rows(5, 6), rows(5, 6),
                spec=spec_set(main_path=True, expect_return=1, expect_rows={'GameLogDB.TestTable': 1}))
    expect('006-02 compare: expect_rows +1 met on both sides -> MATCH', 0, a, b)
    a, b = pair(base, 'expect', 'logon-ok', rows(5, 6), rows(5, 6),
                spec=spec_set(main_path=True, expect_return=1, expect_rows={'GameLogDB.TestTable': 2}))
    expect('006-02 compare: expect_rows not met (1 vs expected 2) -> DIFF (expectation)', 1, a, b)
    a, b = pair(base, 'expect', 'logon-ok', rows(None, None), rows(None, None),
                spec=spec_set(main_path=True, expect_return=1, expect_rows={'GameLogDB.TestTable': 1}))
    expect('006-02 compare: expect_rows table missing on both sides -> DIFF (expectation)', 1, a, b)
    a, b = pair(base, 'expect', 'clan-ticket', None, None,
                spec=spec_set(expect_range=[2, 999], ignore=['return'], reasons={'ignore': 'test: random ticket number'}))
    expect('006-02 compare: return outside expect_range -> DIFF (expectation)', 1, a, b)
    a, b = pair(base, 'expect', 'clan-ticket', None, None, spec=spec_set(ignore=['return']))
    expect('006-02 compare: ignore without a reason -> tool error', 2, a, b)
    a, b = pair(base, 'expect', 'clan-ticket', None, None, spec=spec_set(expect_retrun=1))
    expect('006-02 compare: unknown case key (typo) -> tool error', 2, a, b)
    a, b = pair(base, 'expect', 'logon-ok', None, None,
                spec=lambda c: c['args'].__setitem__(2, {'type': 'str', 'value': '10.20.30.40'}))
    expect('006-02 compare: IP argument outside the allow-list in the cases file -> tool error', 2, a, b)

    # Config parity (run level)
    a, b = fresh(base, 'config')
    j = read_json(os.path.join(b, 'Database.json'))
    j['config']['PCCheck'] = 1
    write_json(os.path.join(b, 'Database.json'), j)
    expect('006-02 compare: config PCCheck differs between the sides -> DIFF (run level)', 1, a, b)


def new_runner_tests():
    """Real runner runs without markers or a connection (the instance must be STOPPED for the timeout
    test, so the connection attempt blocks)."""
    base = {'config': {'server_name': 'CmpServer'}}
    # IP allow-list in the runner itself (before any DLL is loaded)
    p = os.path.join(WORK, 'bad-ip.json')
    write_json(p, dict(base, cases=[{'id': 'c1', 'dll': 'Database', 'export': 'GetGPCode',
                                     'args': [{'type': 'str', 'value': '10.1.2.3'}, {'type': 'out', 'size': 8}]}]))
    rc, msg = runner(p, os.path.join(WORK, 'bad-ip-out.json'))
    check('006-02 runner refuses an IP argument outside the allow-list', rc, 3, msg)
    p = os.path.join(WORK, 'bad-config.json')
    write_json(p, {'config': {'TimeGPCode': 1}, 'cases': [{'id': 'c1', 'dll': 'Database', 'export': 'Hello',
                                                           'args': [{'type': 'str', 'value': 'x'}]}]})
    rc, msg = runner(p, os.path.join(WORK, 'bad-config-out.json'))
    check('006-02 runner refuses a config override the rebuilt cannot read (TimeGPCode)', rc, 3, msg)

    st = subprocess.run(['sc.exe', 'query', 'MSSQL$SQLEXPRESS2019'], capture_output=True, text=True).stdout
    if 'STOPPED' not in st:
        check('006-02 runner timeout test needs the instance STOPPED: skipped', None, 1)
        return
    # Timeout: SQLLogon waits ~16 s for the stopped instance; the watchdog fires after 2 s.
    p = os.path.join(WORK, 'timeout.json')
    logon = {'type': 'out', 'size': 64}
    write_json(p, dict(base, cases=[
        {'id': 'hello', 'dll': 'Database', 'export': 'Hello', 'stdout': True, 'args': [{'type': 'str', 'value': 'cmpdll-hello'}]},
        {'id': 'slow', 'dll': 'Database', 'export': 'SQLLogon', 'timeout': 2,
         'args': [{'type': 'str', 'value': 'cmpok'}, {'type': 'str', 'value': 'x'}, {'type': 'str', 'value': '127.0.0.1'},
                  logon, {'type': 'out', 'size': 4}, {'type': 'out', 'size': 4}, logon, {'type': 'out', 'size': 4},
                  {'type': 'out', 'size': 4}]},
        {'id': 'after', 'dll': 'Database', 'export': 'GetGPCode', 'args': [{'type': 'str', 'value': 'X'}, {'type': 'out', 'size': 8}]}]))
    d = os.path.join(WORK, 'timeout-run')
    shutil.rmtree(d, ignore_errors=True)
    outs = []
    for s in ('A', 'B'):
        os.makedirs(os.path.join(d, s), exist_ok=True)
        shutil.copy(p, os.path.join(d, s, 'cases.json'))
        rc, msg = runner(p, os.path.join(d, s, 'Database.json'))
        outs.append(rc)
        try:
            j = read_json(os.path.join(d, s, 'Database.json'))
            shutil.rmtree(j.get('tmp_dir') or '', ignore_errors=True)
            cs = {c['id']: c for c in j['cases']}
            ok = (cs['slow'].get('timeout') == 2 and 'not run' in cs['after'].get('error', '') and
                  cs['hello'].get('stdout') == 'cmpdll-hello')
            check('006-02 runner (side %s): timeout recorded, later case "not run", Hello stdout captured, exit 0' % s,
                  rc if ok else 'bad output %r' % cs, 0, msg)
        except (OSError, ValueError, KeyError) as e:
            check('006-02 runner (side %s): timeout output readable' % s, str(e), 0, msg)
    expect('006-02 compare: real runner timeout on both sides -> DIFF', 1, os.path.join(d, 'A'), os.path.join(d, 'B'))


def lock_tests():
    import time
    import instance
    inst = [os.path.join(HERE, 'instance.py')]
    lock = os.path.join(ROOT, 'build', 'compare-dll', 'run.lock')
    test_lock = os.path.join(WORK, 'test.lock')
    if os.path.exists(test_lock):
        os.remove(test_lock)
    # 1. Stale lock of a dead pid: cleared and taken; the token printed is the one in the file.
    dead = subprocess.Popen([sys.executable, '-c', 'pass'])
    dead.wait()
    with open(test_lock, 'w') as f:
        f.write('pid=%d created=12345 token=%s started=test\n' % (dead.pid, '0' * 32))
    r = subprocess.run(PY + inst + ['lock', test_lock, '--pid', str(os.getpid())], capture_output=True, text=True, timeout=60)
    tok = r.stdout.strip()
    info = instance.read_lock(test_lock)[1]
    got = 'cleared a stale lock' in r.stderr and info and info['token'] == tok and info['pid'] == os.getpid()
    check('006-02 lock: stale lock of a dead pid cleared, then taken (token on stdout = token in the file)',
          r.returncode if got else r.stderr.strip()[-120:], 0)
    r = subprocess.run(PY + inst + ['unlock', test_lock, '--token', 'f' * 32], capture_output=True, text=True)
    check('006-02 lock: unlock with a wrong token leaves the lock', os.path.exists(test_lock), True)
    subprocess.run(PY + inst + ['unlock', test_lock, '--token', tok], capture_output=True, text=True)
    check('006-02 lock: released with its token', os.path.exists(test_lock), False)
    # 2. Reused pid: the pid runs (this process) but its creation time differs -> stale.
    with open(test_lock, 'w') as f:
        f.write('pid=%d created=12345 token=%s started=test\n' % (os.getpid(), '1' * 32))
    helper = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)'])
    r = subprocess.run(PY + inst + ['lock', test_lock, '--pid', str(helper.pid)], capture_output=True, text=True, timeout=60)
    info = instance.read_lock(test_lock)[1]
    check('006-02 lock: a live pid with another creation time (reused pid) is stale: cleared, taken',
          bool(info and info['pid'] == helper.pid and 'cleared a stale lock' in r.stderr), True)
    # 3. Three waiters on a lock whose live holder then dies: exactly one takes it, the others keep waiting.
    waiters = [subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(600)']) for _ in range(3)]
    lockers = [subprocess.Popen(PY + inst + ['lock', test_lock, '--pid', str(w.pid)], stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True) for w in waiters]
    time.sleep(4)
    none_yet = all(l.poll() is None for l in lockers)
    subprocess.run(['taskkill', '/F', '/PID', str(helper.pid)], capture_output=True)
    helper.wait()
    time.sleep(8)
    done = [l for l in lockers if l.poll() is not None]
    info = instance.read_lock(test_lock)[1]
    winner_ok = (len(done) == 1 and info and info['token'] == done[0].communicate()[0].strip()
                 and info['pid'] in [w.pid for w in waiters])
    check('006-02 lock: 3 waiters, holder dies: none before, exactly one after, file holds the winner\'s token '
          '(before %s, after %d)' % (none_yet, len(done)), bool(none_yet and winner_ok), True)
    for l in lockers:
        if l.poll() is None:
            l.kill()
        l.communicate()
    for w in waiters:
        w.kill()
        w.wait()
    if os.path.exists(test_lock):
        os.remove(test_lock)
    # A second run.sh waits on the real lock (held here by this live process), then is killed.
    if os.path.exists(lock):
        check('006-02 lock: %s exists (a run is in progress?): wait test skipped' % lock, None, True)
        return
    my_token = 'a' * 32
    with open(lock, 'w') as f:
        f.write(instance.lock_line(os.getpid(), my_token))
    try:
        bash = shutil.which('bash') or r'C:\Program Files\Git\bin\bash.exe'
        p = subprocess.Popen([bash, os.path.join(HERE, 'run.sh'), os.path.join(HERE, 'cases', 'nodb.json'), 'self-rebuilt',
                              '--no-db'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
        seen, t0, lines = False, time.time(), []
        import threading

        def reader():
            for line in p.stdout:
                lines.append(line)
        th = threading.Thread(target=reader, daemon=True)
        th.start()
        while time.time() - t0 < 30 and not seen:
            time.sleep(0.5)
            seen = any('lock: waiting' in l for l in lines)
        time.sleep(3)
        still = p.poll() is None
        subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True)
        p.wait(timeout=30)
        ours = 'pid=%d' % os.getpid() in open(lock).read()
        started = any('### ' in l for l in lines)
        check('006-02 lock: a second run.sh waits on the lock (waiting=%s, still waiting after 3 s=%s, lock untouched=%s, '
              'nothing started=%s)' % (seen, still, ours, not started), seen and still and ours and not started, True,
              (lines[-1].strip() if lines else ''))
        # Instance commands outside run.sh: a wrong CMPDLL_LOCK_TOKEN is refused (also the holder's pid
        # given as a token); without one they wait.
        for bad in ('b' * 32, str(os.getpid())):
            env = dict(os.environ, CMPDLL_LOCK_TOKEN=bad)
            r = subprocess.run(PY + [os.path.join(HERE, 'instance.py'), 'start'], capture_output=True, text=True,
                               env=env, timeout=60)
            check('006-02 lock: instance.py start with a CMPDLL_LOCK_TOKEN that is not the holder\'s -> refused',
                  r.returncode, 3, (r.stderr.strip().splitlines() or [''])[-1][:120])
        env = {k: v for k, v in os.environ.items() if k not in ('CMPDLL_LOCK_TOKEN', 'CMPDLL_LOCK_PID')}
        p = subprocess.Popen(PY + [os.path.join(HERE, 'instance.py'), 'start'], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, env=env)
        time.sleep(6)
        still = p.poll() is None
        subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True)
        out = p.communicate(timeout=30)[0]
        st = subprocess.run(['sc.exe', 'query', 'MSSQL$SQLEXPRESS2019'], capture_output=True, text=True).stdout
        check('006-02 lock: instance.py start by hand waits while a cycle holds the lock (waiting=%s, instance STOPPED=%s)'
              % ('lock: waiting' in out and still, 'STOPPED' in st), 'lock: waiting' in out and still and 'STOPPED' in st,
              True)
    finally:
        os.remove(lock)


# ---------------------------------------------------------------------------
# Review fixes of commit 12ef78e
# ---------------------------------------------------------------------------
def review_runner_tests():
    base = {'config': {'server_name': 'CmpServer'}}
    s = lambda v: {'type': 'str', 'value': v}   # noqa: E731
    bad_args = {
        'IP split over two buf fields ("10.1" + ".2.3")':
            {'type': 'buf', 'size': 16, 'fields': [{'off': 0, 'str': '10.1'}, {'off': 4, 'str': '.2.3'}]},
        'IP from init + field ("10.1" + ".2.3")':
            {'type': 'buf', 'size': 16, 'init': '10.1', 'fields': [{'off': 4, 'str': '.2.3'}]},
        'IP from an i32 field whose bytes are ASCII ("10.1" as 0x312E3031 + ".2.3")':
            {'type': 'buf', 'size': 16, 'fields': [{'off': 0, 'i32': 0x312E3031}, {'off': 4, 'str': '.2.3'}]},
        'IP in out init split by an i32 field':
            {'type': 'buf', 'size': 16, 'init': '8.8', 'fields': [{'off': 3, 'i32': 0x382E382E}]},
    }
    for name, arg in bad_args.items():
        p = os.path.join(WORK, 'bad-assembled.json')
        write_json(p, dict(base, cases=[{'id': 'c1', 'dll': 'Database', 'export': 'GetGPCode', 'args': [arg, s('x')]}]))
        rc, msg = runner(p, os.path.join(WORK, 'bad-assembled-out.json'))
        check('review 1 runner refuses: %s' % name, rc, 3, msg)
        r = subprocess.run(PY + [os.path.join(HERE, 'instance.py'), 'check-cases', p], capture_output=True, text=True)
        check('review 1 check-cases refuses: %s' % name, r.returncode, 2, r.stdout.strip()[-120:])
    # Fix 7: ptr only on a plain out buffer.
    for name, arg in (('ptr with init', {'type': 'out', 'size': 4, 'view': 'ptr', 'init': 'AAA'}),
                      ('ptr with fields', {'type': 'buf', 'size': 4, 'view': 'ptr', 'fields': [{'off': 0, 'i32': 4096}]})):
        p = os.path.join(WORK, 'bad-ptr.json')
        write_json(p, dict(base, cases=[{'id': 'c1', 'dll': 'Database', 'export': 'GetGPCode', 'args': [arg]}]))
        rc, msg = runner(p, os.path.join(WORK, 'bad-ptr-out.json'))
        check('review 7 runner refuses %s' % name, rc, 3, msg)
        r = subprocess.run(PY + [os.path.join(HERE, 'instance.py'), 'check-cases', p], capture_output=True, text=True)
        check('review 7 check-cases refuses %s' % name, r.returncode, 2, r.stdout.strip()[-120:])
    # Fix 7: an export that never writes the ptr argument -> "<NOT WRITTEN>" (GetGPCode writes only arg 1).
    p = os.path.join(WORK, 'ptr-not-written.json')
    write_json(p, dict(base, cases=[{'id': 'c1', 'dll': 'Database', 'export': 'GetGPCode',
                                     'args': [s('PTP-RUD001'), {'type': 'out', 'size': 8}, {'type': 'out', 'size': 4, 'view': 'ptr'}]}]))
    out = os.path.join(WORK, 'ptr-not-written-out.json')
    rc, msg = runner(p, out)
    try:
        j = read_json(out)
        shutil.rmtree(j.get('tmp_dir') or '', ignore_errors=True)
        got = [b.get('ptr') for b in j['cases'][0]['buffers'] if 'ptr' in b]
    except (OSError, ValueError, KeyError, IndexError) as e:
        got = str(e)
    check('review 7 runner: ptr argument the export never writes -> <NOT WRITTEN> (got %s)' % got, got, ['<NOT WRITTEN>'], msg)
    # Fix 6: the rebuilt config is measured (PDB), not declared.
    try:
        j = read_json(out)
        ok = j.get('config_source', '').startswith('measured') and j['config'].get('CommandTimeout') == 200
    except (OSError, ValueError, KeyError) as e:
        ok = str(e)
    check('review 6 runner: rebuilt config measured in the loaded image (CommandTimeout 200)', ok, True)


def review_compare_tests(base):
    import re
    # Fix 2: main path with zero completed SQL events (GetGPCode makes none) -> expectation DIFF.
    a, b = pair(base, 'review2', 'getgpcode', None, None,
                spec=lambda c: (c.__setitem__('main_path', True), c.__setitem__('expect_return', 0)))
    expect('review 2 compare: main_path with no completed SQL event and no expect_rows -> DIFF', 1, a, b)
    # Fix 2: a run-level DIFF clears every main_path_ok.
    a, b = pair(base, 'review2b', 'logon-ok', None, None,
                spec=lambda c: (c.__setitem__('main_path', True), c.__setitem__('expect_return', 1)))
    sj = read_json(os.path.join(b, 'sql.json'))
    sj['dropped'] = 1
    write_json(os.path.join(b, 'sql.json'), sj)
    rc, msg = compare(a, b)
    rep = read_json(os.path.join(os.path.dirname(a), 'report.json'))
    mp = [r['main_path_ok'] for r in rep['cases'] if r['id'] == 'logon-ok']
    check('review 2 compare: XE loss (run level) -> DIFF and main_path_ok false (got %s)' % mp, (rc, mp), (1, [False]), msg)
    # Fix 4: expected http 200 but stub off / no wire / stray / stub log count.
    def http(stub, wire):
        def f(c):
            c['http'] = {'mode': '200', 'stub': stub, 'calls': [],
                         'wire': [{'kind': '200', 'request_line': 'GET / HTTP/1.1', 'headers': [], 'body_len': 0}] if wire else []}
        return f
    spec200 = lambda c: c.__setitem__('http', '200')   # noqa: E731
    a, b = pair(base, 'review4', 'getgpcode', http(False, False), http(False, False), spec=spec200)
    expect('review 4 compare: http 200 expected, stub not running on both sides -> DIFF (expectation)', 1, a, b)
    a, b = pair(base, 'review4', 'getgpcode', http(True, False), http(True, False), spec=spec200)
    expect('review 4 compare: http 200 expected, stub up, nothing reached it -> DIFF', 1, a, b)
    a, b = pair(base, 'review4', 'getgpcode', http(True, True), http(True, True), spec=spec200)
    with open(os.path.join(os.path.dirname(a), 'http-stub-requests.jsonl'), 'w') as f:
        f.write('{"kind": "200"}\n{"kind": "200"}\n')
    expect('review 4 compare: stub log 2 requests = 1 + 1 recorded -> MATCH', 0, a, b)
    with open(os.path.join(os.path.dirname(a), 'http-stub-requests.jsonl'), 'a') as f:
        f.write('{"kind": "200"}\n')
    expect('review 4 compare: stub log has a request no case recorded -> DIFF (run level)', 1, a, b)
    a, b = fresh(base, 'review4s')
    j = read_json(os.path.join(b, 'Database.json'))
    j['stray_wire'] = [{'kind': '200', 'request_line': 'GET / HTTP/1.1', 'headers': [], 'body_len': 0}]
    write_json(os.path.join(b, 'Database.json'), j)
    expect('review 4 compare: a stub request outside any case (stray_wire) -> DIFF (run level)', 1, a, b)
    # Fix 7: <NOT WRITTEN> vs <NULL>.
    def ptr(v):
        def f(c):
            c['buffers'].append({'arg': 99, 'type': 'out', 'text': '', 'ptr': v, 'hex': 'pppppppp', 'overflow': False})
        return f
    a, b = pair(base, 'review7', 'getgpcode', ptr('<NOT WRITTEN>'), ptr('<NULL>'))
    expect('review 7 compare: <NOT WRITTEN> vs <NULL> -> DIFF', 1, a, b)
    # Fix 11: "set @p1=" outside a cursor / prepare RPC is compared literally.
    a, b = pair(base, 'review11', 'getgpcode', None, None)
    for s, v in ((a, 5), (b, 6)):
        sj = read_json(os.path.join(s, 'sql.json'))
        sj['cases']['getgpcode'] = [{'event': 'sql_batch_completed', 'db': 'master', 'text': 'declare @p1 int set @p1=%d select @p1' % v,
                                     'error_number': None, 'severity': None, 'result': 'OK', 'row_count': 1}]
        write_json(os.path.join(s, 'sql.json'), sj)
    expect('review 11 compare: set @p1=5 vs 6 in a plain batch (not a cursor RPC) -> DIFF', 1, a, b)


def review_coverage_tests(base):
    """Fix 3 on a private runs / cases folder: a report counts only if current (cases.json bytes,
    DLL SHA-256), without run-level DIFF; an export with a DIFF case is not covered."""
    import json as _json
    work = os.path.join(WORK, 'coverage')
    shutil.rmtree(work, ignore_errors=True)
    cases_dir, runs_dir = os.path.join(work, 'cases'), os.path.join(work, 'runs')
    os.makedirs(cases_dir)
    run = os.path.join(runs_dir, 'cov-pilot-20990101-000000')
    shutil.copytree(base, run)
    pin_current_dlls(run)
    label_sides(os.path.join(run, 'A'), os.path.join(run, 'B'))   # review of b2fffb9 6: new reports need the pair
    shutil.copy(os.path.join(base, 'A', 'cases.json'), os.path.join(cases_dir, 'cov.json'))
    rep_path = os.path.join(run, 'report.json')
    subprocess.run(PY + [os.path.join(HERE, 'compare.py'), os.path.join(run, 'A'), os.path.join(run, 'B'), run],
                   capture_output=True)

    def cov():
        r = subprocess.run(PY + [os.path.join(HERE, 'coverage.py'), '--cases-dir', cases_dir, '--runs-dir', runs_dir],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        return r.returncode, r.stdout
    rc, out = cov()
    check('review 3 coverage: current report read (no stale note)', 'stale' not in out and rc in (0, 1), True,
          ([l for l in out.splitlines() if 'NOTE' in l] or [''])[0][:120])
    with open(os.path.join(cases_dir, 'cov.json'), 'ab') as f:
        f.write(b' ')
    rc, out = cov()
    check('review 3 coverage: cases file changed by one byte -> report stale', 'cases.json differs' in out, True)
    shutil.copy(os.path.join(base, 'A', 'cases.json'), os.path.join(cases_dir, 'cov.json'))
    rep = read_json(rep_path)
    rep['dll_sha256']['B']['Database'] = '0' * 64
    write_json(rep_path, rep)
    rc, out = cov()
    check('review 3 coverage: DLL SHA-256 not the current build -> report stale', 'is not the current' in out, True)
    subprocess.run(PY + [os.path.join(HERE, 'compare.py'), os.path.join(run, 'A'), os.path.join(run, 'B'), run],
                   capture_output=True)
    rep = read_json(rep_path)
    rep['run_level'] = [{'where': 'test', 'count': 1}]
    write_json(rep_path, rep)
    rc, out = cov()
    check('review 3 coverage: report with a run-level DIFF -> none of its cases counts', 'run-level DIFF' in out, True)
    subprocess.run(PY + [os.path.join(HERE, 'compare.py'), os.path.join(run, 'A'), os.path.join(run, 'B'), run],
                   capture_output=True)
    rep = read_json(rep_path)
    for r in rep['cases']:
        if r['export'] == 'GetGPCode':
            r['status'], r['main_path'], r['main_path_ok'] = 'DIFF', True, True
            break
    for r in rep['cases']:
        if r['export'] == 'GetGPCode' and r['status'] != 'DIFF':
            r['main_path'], r['main_path_ok'] = True, True
    write_json(rep_path, rep)
    rc, out = cov()
    line = [l for l in out.splitlines() if ' GetGPCode ' in l]
    check('review 3 coverage: export with a passed main path but one DIFF case -> not covered (%s)'
          % (line[0].split('<-')[-1].strip() if line else '?'), bool(line and '<- ' in line[0] and 'DIFF' in line[0]), True)
    shutil.rmtree(work, ignore_errors=True)


# ---------------------------------------------------------------------------
# 006-02 final tooling round: no_sql main path and its evidence (1a), main_path_unreachable (1b),
# mask (1c), cases path outside the repo (1d), runner process death (1e)
# ---------------------------------------------------------------------------
def set_spec(**kw):
    def f(c):
        for k, v in kw.items():
            if v is None:
                c.pop(k, None)
            else:
                c[k] = v
    return f


def final_compare_tests(base):
    import datetime as _dt
    gp_ev = {'main_path': True, 'no_sql': 'test: GetGPCode parses its argument only', 'expect_return': 0}
    # 1a. no_sql main path with expect_buffers (GetGPCode writes PG "0" into argument 1)
    a, b = pair(base, 'f1a', 'getgpcode', None, None, spec=set_spec(expect_buffers={'1': {'text': '0'}}, **gp_ev))
    expect('1a compare: no_sql main path, 0 SQL events, expect_buffers right -> MATCH', 0, a, b)
    rep = read_json(os.path.join(os.path.dirname(a), 'report.json'))
    mp = [r['main_path_ok'] for r in rep['cases'] if r['id'] == 'getgpcode']
    check('1a compare: ... and main_path_ok is true (got %s)' % mp, mp, [True])
    a, b = pair(base, 'f1a', 'getgpcode', None, None, spec=set_spec(expect_buffers={'1': {'text': '1'}}, **gp_ev))
    expect('1a compare: no_sql main path, expect_buffers text wrong on both sides -> DIFF', 1, a, b)
    a, b = pair(base, 'f1a', 'getgpcode', None, None, spec=set_spec(expect_buffers={'1': {'hex': '3000'}}, **gp_ev))
    expect('1a compare: no_sql main path, expect_buffers hex prefix (2 bytes) right -> MATCH', 0, a, b)
    a, b = pair(base, 'f1a', 'getgpcode', None, None, spec=set_spec(**gp_ev))
    expect('1a compare: no_sql main path without any evidence -> tool error', 2, a, b)
    a, b = pair(base, 'f1a', 'getgpcode', None, None, spec=set_spec(expect_buffers={'0': {'text': 'PTP-RUD001'}}, **gp_ev))
    expect('1a compare: expect_buffers on a str (input) argument -> tool error', 2, a, b)
    a, b = pair(base, 'f1a', 'getgpcode', None, None, spec=set_spec(expect_buffers={'1': {'text': ''}}, **gp_ev))
    expect('1a compare: expect_buffers with an empty expected text -> tool error', 2, a, b)
    a, b = pair(base, 'f1a', 'getgpcode', None, None,
                spec=set_spec(expect_buffers={'1': {'text': '0'}}, **dict(gp_ev, expect_return=3)))
    expect('1a compare: no_sql main path, evidence right but expect_return wrong -> DIFF', 1, a, b)
    a, b = pair(base, 'f1a', 'getgpcode', None, None,
                spec=set_spec(expect_buffers={'1': {'text': '0'}}, no_sql='short', main_path=True, expect_return=0))
    expect('1a compare: no_sql reason shorter than 8 characters -> tool error', 2, a, b)
    a, b = pair(base, 'f1a', 'getgpcode', None, None,
                spec=set_spec(expect_buffers={'1': {'text': '0'}}, no_sql='test: no main path flag', expect_return=0))
    expect('1a compare: no_sql without main_path -> tool error', 2, a, b)
    # no_sql on a case that does send SQL
    a, b = pair(base, 'f1a', 'logon-ok', None, None, spec=set_spec(
        main_path=True, no_sql='test: claims no SQL but SQLLogon sends some', expect_return=1,
        expect_buffers={'3': {'text': 'PTP-RUD001'}}))
    expect('1a compare: no_sql main path on a case with SQL events -> DIFF', 1, a, b)
    # Undefined return: ignore return + expect_range is now allowed for a main path
    rr = {'ignore': ['return'], 'reasons': {'ignore': 'test: undefined return value',
                                            'expect_range': 'test: void export, the return is no value'}}
    a, b = pair(base, 'f1a', 'getgpcode', None, None, spec=set_spec(
        expect_buffers={'1': {'text': '0'}}, expect_range=[-2147483648, 2147483647], **dict(gp_ev, expect_return=None, **rr)))
    expect('1a compare: no_sql main path with ignore return + expect_range (no expect_return) -> MATCH', 0, a, b)
    a, b = pair(base, 'f1a', 'getgpcode', None, None, spec=set_spec(
        expect_buffers={'1': {'text': '0'}}, expect_range=[5, 9], **dict(gp_ev, expect_return=None, **rr)))
    expect('1a compare: no_sql main path, return outside expect_range -> DIFF', 1, a, b)
    a, b = pair(base, 'f1a', 'getgpcode', None, None, spec=set_spec(
        expect_buffers={'1': {'text': '0'}}, **dict(gp_ev, expect_return=None, **rr)))
    expect('1a compare: main path with ignore return but no expect_range and no expect_return -> tool error', 2, a, b)

    # The group A hack: a SQL main path whose only evidence is an all-zero expect_rows -> DIFF
    def rows(before, after):
        def f(c):
            c['rows'] = {'AccountDB.CGameUser': {'table': 'AccountDB.dbo.CGameUser', 'before': before, 'after': after}}
        return f
    a, b = pair(base, 'f1a', 'getgpcode', rows(24, 24), rows(24, 24), spec=set_spec(
        main_path=True, expect_return=0, expect_rows={'AccountDB.CGameUser': 0}))
    expect('1a compare: main path (not no_sql), no completed SQL event, all-zero expect_rows -> DIFF', 1, a, b)

    # expect_http
    def http(line):
        def f(c):
            c['http'] = {'mode': '200', 'stub': True, 'calls': [],
                         'wire': [{'kind': '200', 'request_line': line, 'headers': [], 'body_len': 0}]}
        return f

    def stub_log(a):
        with open(os.path.join(os.path.dirname(a), 'http-stub-requests.jsonl'), 'w') as f:
            f.write('{"kind": "200"}\n{"kind": "200"}\n')
    hx = dict(gp_ev, http='200', expect_http=r'GET /Sod/Sod\.asp\?sno=2001 HTTP/1\.1')
    a, b = pair(base, 'f1a-http', 'getgpcode', http('GET /Sod/Sod.asp?sno=2001 HTTP/1.1'),
                http('GET /Sod/Sod.asp?sno=2001 HTTP/1.1'), spec=set_spec(**hx))
    stub_log(a)
    expect('1a compare: no_sql main path, expect_http matches the stub request line -> MATCH', 0, a, b)
    a, b = pair(base, 'f1a-http', 'getgpcode', http('GET /Sod/Sod.asp?sno=2002 HTTP/1.1'),
                http('GET /Sod/Sod.asp?sno=2002 HTTP/1.1'), spec=set_spec(**hx))
    stub_log(a)
    expect('1a compare: no_sql main path, expect_http does not match (same on both sides) -> DIFF', 1, a, b)
    a, b = pair(base, 'f1a-http', 'getgpcode', None, None, spec=set_spec(**dict(hx, expect_http='GET .*')))
    expect('1a compare: expect_http regex that matches any request ("GET .*") -> tool error', 2, a, b)
    a, b = pair(base, 'f1a-http', 'getgpcode', None, None, spec=set_spec(**dict(hx, http=None)))
    expect('1a compare: expect_http without "http": "200" / "500" -> tool error', 2, a, b)

    # ptr view evidence
    def ptr(v):
        def f(c):
            for x in c['buffers']:
                if x['arg'] == 1:
                    x['ptr'], x['hex'] = v, '00000000' + x['hex'][8:]
        return f

    def ptr_spec(c):
        set_spec(**gp_ev)(c)
        c['args'][1] = {'type': 'out', 'size': 8, 'view': 'ptr'}
    a, b = pair(base, 'f1a-ptr', 'getgpcode', ptr('<PTR>'), ptr('<PTR>'), spec=ptr_spec)
    expect('1a compare: no_sql main path, ptr view <PTR> on both sides -> MATCH', 0, a, b)
    a, b = pair(base, 'f1a-ptr', 'getgpcode', ptr('<NULL>'), ptr('<NULL>'), spec=ptr_spec)
    expect('1a compare: no_sql main path, ptr view <NULL> on both sides -> DIFF', 1, a, b)

    # expect_stdout
    def out(v):
        return lambda c: c.__setitem__('stdout', v)
    sx = dict(gp_ev, stdout=True, expect_stdout='cmpdll-hello')
    a, b = pair(base, 'f1a-stdout', 'getgpcode', out('cmpdll-hello'), out('cmpdll-hello'), spec=set_spec(**sx))
    expect('1a compare: no_sql main path, expect_stdout equal -> MATCH', 0, a, b)
    a, b = pair(base, 'f1a-stdout', 'getgpcode', out('cmpdll-hellO'), out('cmpdll-hellO'), spec=set_spec(**sx))
    expect('1a compare: no_sql main path, expect_stdout differs on both sides -> DIFF', 1, a, b)

    # expect_log (normalised line: the HHMMSS prefix inside the case window becomes <HHMMSS>)
    def log(text):
        def f(c):
            t = _dt.datetime.fromtimestamp(c['t_start']).strftime('%H%M%S')
            c['log'] = [{'file': 'x.log', 'lines': ['%s|%s' % (t, text)]}]
        return f
    lx = dict(gp_ev, expect_log=r'<HHMMSS>\|PCRNoReservProduct lpszRNo \[7 \] lpszGPCode \[PTP-RUD001\]')
    a, b = pair(base, 'f1a-log', 'getgpcode', log('PCRNoReservProduct lpszRNo [7 ] lpszGPCode [PTP-RUD001]'),
                log('PCRNoReservProduct lpszRNo [7 ] lpszGPCode [PTP-RUD001]'), spec=set_spec(**lx))
    expect('1a compare: no_sql main path, expect_log matches a log line -> MATCH', 0, a, b)
    a, b = pair(base, 'f1a-log', 'getgpcode', log('PCRNoReservProduct lpszRNo [8 ] lpszGPCode [PTP-RUD001]'),
                log('PCRNoReservProduct lpszRNo [8 ] lpszGPCode [PTP-RUD001]'), spec=set_spec(**lx))
    expect('1a compare: no_sql main path, expect_log matches no log line -> DIFF', 1, a, b)
    a, b = pair(base, 'f1a-log', 'getgpcode', None, None, spec=set_spec(**dict(gp_ev, expect_log='(?s).{0,99}')))
    expect('1a compare: expect_log regex that matches anything -> tool error', 2, a, b)

    # return_only: only for an export without arguments
    ro = dict(gp_ev, return_only='test: the return value is the only output')
    a, b = pair(base, 'f1a-ret', 'getgpcode', None, None, spec=set_spec(**ro))
    expect('1a compare: return_only on an export with arguments -> tool error', 2, a, b)
    # (the positive return_only tests moved to review_c40cd18_tests: GetGPCode is not allow-listed)

    # 1b. main-path exemption (validated with the cases file); "main_path_unreachable" became
    # "main_path_exempt" with a kind in the review of c40cd18
    def top(fn):
        a, b = fresh(base, 'f1b')
        for s in (a, b):
            j = read_json(os.path.join(s, 'cases.json'))
            fn(j)
            write_json(os.path.join(s, 'cases.json'), j)
        return a, b

    def ex(why, kind='unreachable'):
        return {'kind': kind, 'reason': why}
    a, b = top(lambda j: j.__setitem__('main_path_exempt', {'GetGPCode': ex('test: success path never reached')}))
    expect('1b compare: main_path_exempt for an export with cases, none main_path -> MATCH', 0, a, b)
    a, b = top(lambda j: j.__setitem__('main_path_exempt', {'GetTicket': ex('test: no case of it in the file')}))
    expect('1b compare: main_path_exempt for an export without a case in the file -> tool error', 2, a, b)
    a, b = top(lambda j: j.__setitem__('main_path_exempt', {'GetGPCode': ex('short')}))
    expect('1b compare: main_path_exempt reason shorter than 8 characters -> tool error', 2, a, b)

    def both(j):
        j['main_path_exempt'] = {'SQLLogon': ex('test: contradicts a main_path case')}
        for c in j['cases']:
            if c['id'] == 'logon-ok':
                c['main_path'], c['expect_return'] = True, 1
    a, b = top(both)
    expect('1b compare: main_path_exempt while a case of the export has main_path -> tool error', 2, a, b)

    # 1c. mask
    def sqltext(t, msg=None):
        def f(s):
            sj = read_json(os.path.join(s, 'sql.json'))
            ev = [{'event': 'rpc_completed', 'db': 'AccountDB', 'text': t, 'result': 'OK', 'row_count': 0}]
            if msg:
                ev.append({'event': 'error_reported', 'db': 'AccountDB', 'error_number': 208, 'severity': 16,
                           'message': msg})
            sj['cases']['getgpcode'] = ev
            write_json(os.path.join(s, 'sql.json'), sj)
        return f

    def masked(a, b, ta, tb, spec, ma=None, mb=None):
        sqltext(ta, ma)(a)
        sqltext(tb, mb)(b)
        edit_spec((a, b), 'getgpcode', spec)
    q = "SELECT UsePeriod FROM RegIPAddress WHERE IP = ''%s'' )) AND Active =''%s''"
    mk_sql = {'field': 'sql', 'regex': r"IP = ''([\s\S]*?)'' \)\)", 'reason': 'test: uninitialised stack buffer'}
    a, b = fresh(base, 'f1c')
    masked(a, b, q % ('\xe4\x84', '1'), q % ('K?\xd8&#1;', '1'), set_spec(mask=[mk_sql]))
    expect('1c compare: mask hides only group 1 (garbage differs) -> MATCH', 0, a, b)
    a, b = fresh(base, 'f1c')
    masked(a, b, q % ('\xe4\x84', '1'), q % ('K?\xd8', '1'), set_spec())
    expect('1c compare: same garbage without a mask -> DIFF', 1, a, b)
    a, b = fresh(base, 'f1c')
    masked(a, b, q % ('\xe4\x84', '1'), q % ('K?\xd8', '2'), set_spec(mask=[mk_sql]))
    expect('1c compare: mask set, a difference outside group 1 -> DIFF', 1, a, b)
    a, b = fresh(base, 'f1c')
    masked(a, b, q % ('ab', '1'), q % ('cd', '1'), set_spec(mask=[dict(mk_sql, field='log')]))
    expect('1c compare: mask on the log field does not hide SQL text -> DIFF', 1, a, b)
    a, b = fresh(base, 'f1c')
    masked(a, b, q % ('ab', '1'), q % ('cd', '1'), set_spec(mask=[mk_sql]),
           "Invalid object name 'X'. IP = ''ab'' ))", "Invalid object name 'Y'. IP = ''cd'' ))")
    expect('1c compare: mask set, error message differs outside group 1 -> DIFF', 1, a, b)
    a, b = fresh(base, 'f1c')
    masked(a, b, q % ('ab', '1'), q % ('cd', '1'), set_spec(mask=[mk_sql]),
           "Invalid object name 'X'. IP = ''ab'' ))", "Invalid object name 'X'. IP = ''cd'' ))")
    expect('1c compare: mask applies to the error message too -> MATCH', 0, a, b)
    for rx in ('(.*)', r'^([\s\S]*)$', '(?s)(.+)', '(x)'):
        a, b = fresh(base, 'f1c')
        masked(a, b, 'x', 'y', set_spec(mask=[dict(mk_sql, regex=rx)]))
        expect('1c compare: mask regex %r (group 1 can be the whole match) -> tool error' % rx, 2, a, b)
    a, b = fresh(base, 'f1c')
    masked(a, b, 'AAAA', 'AAAB', set_spec(mask=[dict(mk_sql, regex='(A+)')]))
    expect('1c compare: mask (A+) (no literal context around group 1, a whole match at compare time) -> tool error', 2, a, b)
    a, b = fresh(base, 'f1c')
    masked(a, b, q % ('ab', '1'), q % ('cd', '1'), set_spec(mask=[dict(mk_sql, reason='short')]))
    expect('1c compare: mask without a reason of 8+ characters -> tool error', 2, a, b)
    a, b = fresh(base, 'f1c')
    masked(a, b, q % ('ab', '1'), q % ('cd', '1'), set_spec(mask=[dict(mk_sql, regex="IP = ''[^']*''")]))
    expect('1c compare: mask regex without a capture group -> tool error', 2, a, b)

    def logl(text):
        def f(c):
            t = _dt.datetime.fromtimestamp(c['t_start']).strftime('%H%M%S')
            c['log'] = [{'file': 'x.log', 'lines': ["%s|DB Error. WHERE IP = '%s' )) AND Active ='1' " % (t, text)]}]
        return f
    mk_log = {'field': 'log', 'regex': r"IP = '([\s\S]*?)' \)\)", 'reason': 'test: uninitialised stack buffer'}
    a, b = pair(base, 'f1c-log', 'getgpcode', logl('\x84\xdb'), logl('K?'), spec=set_spec(mask=[mk_log]))
    expect('1c compare: log mask hides only group 1 -> MATCH', 0, a, b)
    a, b = pair(base, 'f1c-log', 'getgpcode', logl('\x84\xdb'), logl('K?'), spec=set_spec(mask=[dict(mk_log, field='sql')]))
    expect('1c compare: the same mask on the sql field does not hide the log line -> DIFF', 1, a, b)

    # 1e. runner process death (synthesised from the saved run): side B's Database runner ended
    # during its 3rd Database case.
    def die(a, b, keep, died_file=True, sql_died=True):
        p = os.path.join(b, 'Database.json')
        j = read_json(p)
        ids = [c['id'] for c in j['cases']]
        head = {k: v for k, v in j.items() if k not in ('cases', 'stray_wire')}
        text = json.dumps(head, indent=1)[:-2] + ',\n  "cases": [\n'
        text += ',\n'.join('    ' + json.dumps(c) for c in j['cases'][:keep])
        with open(p, 'w', encoding='utf-8') as f:
            f.write(text)
        if died_file:
            with open(os.path.join(b, 'Database.died'), 'w') as f:
                f.write('exit 9\n')
        sj = read_json(os.path.join(b, 'sql.json'))
        gone = ids[keep + 1:]
        sj['order'] = [c for c in sj['order'] if c not in gone]
        for c in gone:
            sj['cases'].pop(c, None)
        if sql_died:
            sj['died'] = ['Database']
        write_json(os.path.join(b, 'sql.json'), sj)
        return ids
    a, b = fresh(base, 'f1e')
    ids = die(a, b, 2)
    rc, msg = compare(a, b)
    rep = read_json(os.path.join(os.path.dirname(a), 'report.json'))
    ended = [r['id'] for r in rep['cases'] if r.get('where') == 'runner process ended']
    check('1e compare: runner died during Database case 3 of side B -> DIFF (exit 1), that case and every later '
          'Database case "runner process ended" (%d of %d)' % (len(ended), len(ids) - 2),
          (rc, ended), (1, ids[2:]), msg)
    a, b = fresh(base, 'f1e')
    die(a, b, 2, died_file=False)
    expect('1e compare: truncated runner output without a .died record -> tool error', 2, a, b)
    a, b = fresh(base, 'f1e')
    die(a, b, 2, sql_died=False)
    expect('1e compare: .died record, but the capture was not split for a died runner -> tool error', 2, a, b)
    a, b = fresh(base, 'f1e')
    die(a, b, len(read_json(os.path.join(base, 'B', 'Database.json'))['cases']))
    expect('1e compare: .died record but every case finished (no case was running) -> tool error', 2, a, b)


def final_runner_tests():
    """1e on a real process: side B's runner is killed while a case runs (the STOPPED instance makes
    SQLLogon wait); its truncated output must give DIFF "runner process ended", not a tool error.
    1d: run.sh with a cases file outside the repo (absolute Windows path)."""
    import time
    st = subprocess.run(['sc.exe', 'query', 'MSSQL$SQLEXPRESS2019'], capture_output=True, text=True).stdout
    if 'STOPPED' not in st:
        check('1e runner test needs the instance STOPPED: skipped', None, 1)
        return
    logon = {'type': 'out', 'size': 64}
    spec = {'config': {'server_name': 'CmpServer'}, 'cases': [
        {'id': 'first', 'dll': 'Database', 'export': 'GetGPCode', 'args': [{'type': 'str', 'value': 'PTP-RUD001'},
                                                                         {'type': 'out', 'size': 8}]},
        {'id': 'slow', 'dll': 'Database', 'export': 'SQLLogon', 'timeout': 120,
         'args': [{'type': 'str', 'value': 'cmpok'}, {'type': 'str', 'value': 'x'}, {'type': 'str', 'value': '127.0.0.1'},
                  logon, {'type': 'out', 'size': 4}, {'type': 'out', 'size': 4}, logon, {'type': 'out', 'size': 4},
                  {'type': 'out', 'size': 4}]},
        {'id': 'after', 'dll': 'Database', 'export': 'GetGPCode', 'args': [{'type': 'str', 'value': 'X'},
                                                                         {'type': 'out', 'size': 8}]}]}
    d = os.path.join(WORK, 'died-run')
    shutil.rmtree(d, ignore_errors=True)
    p = os.path.join(WORK, 'died.json')
    write_json(p, spec)
    for s in ('A', 'B'):
        os.makedirs(os.path.join(d, s))
        shutil.copy(p, os.path.join(d, s, 'cases.json'))
    rc, msg = runner(p, os.path.join(d, 'A', 'Database.json'))
    out_b = os.path.join(d, 'B', 'Database.json')
    proc = subprocess.Popen([RUNNER, 'run', 'rebuilt', REBUILT_DB, p, out_b, '--secret', SECRET, '--tag', 'B',
                             '--no-markers'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    t0 = time.time()
    while time.time() - t0 < 60:
        if os.path.exists(out_b) and '"first"' in open(out_b, encoding='utf-8', errors='replace').read():
            break
        time.sleep(0.2)
    time.sleep(1)
    alive = proc.poll() is None
    subprocess.run(['taskkill', '/F', '/PID', str(proc.pid)], capture_output=True)
    rc_b = proc.wait(timeout=30)
    with open(os.path.join(d, 'B', 'Database.died'), 'w') as f:
        f.write('exit %d\n' % rc_b)
    rc2, msg2 = compare(os.path.join(d, 'A'), os.path.join(d, 'B'))
    rep = read_json(os.path.join(d, 'report.json')) if os.path.exists(os.path.join(d, 'report.json')) else {'cases': []}
    st = {r['id']: (r['status'], r.get('where')) for r in rep['cases']}
    ok = (alive and rc == 0 and st.get('first') == ('MATCH', None) and st.get('slow') == ('DIFF', 'runner process ended')
          and st.get('after') == ('DIFF', 'runner process ended'))
    check('1e runner: side B killed during "slow" (alive before kill=%s): compare exit 1, first MATCH, slow and after '
          'DIFF "runner process ended"' % alive, rc2 if ok else 'bad %r' % st, 1, msg2)
    for s in ('A', 'B'):
        try:
            text = open(os.path.join(d, s, 'Database.json'), encoding='utf-8').read()
            i = text.find('"tmp_dir": "')
            tmp = json.loads('"' + text[i + 12:text.index('"', i + 12)] + '"') if i >= 0 else ''
            if tmp and 'cmpdll-' in os.path.basename(tmp):
                shutil.rmtree(tmp, ignore_errors=True)
        except (OSError, ValueError):
            pass
    # 1d: run.sh with a cases file outside the repo, given as an absolute Windows path.
    lock = os.path.join(ROOT, 'build', 'compare-dll', 'run.lock')
    if os.path.exists(lock):
        check('1d run.sh test: %s exists (a run is in progress?): skipped' % lock, None, True)
        return
    import tempfile
    outside = tempfile.mkdtemp(prefix='cmpneg-outside-')
    try:
        cp = os.path.join(outside, 'negtest-outside.json')
        write_json(cp, {'config': {'server_name': 'CmpServer'}, 'cases': [spec['cases'][0]]})
        bash = shutil.which('bash') or r'C:\Program Files\Git\bin\bash.exe'
        r = subprocess.run([bash, os.path.join(HERE, 'run.sh'), cp.replace('\\', '/'), 'self-rebuilt', '--no-db'],
                           capture_output=True, text=True, errors='replace', timeout=600)
        runs = [x for x in os.listdir(os.path.join(ROOT, 'build', 'compare-dll'))
                if x.startswith('negtest-outside-self-rebuilt-nodb-')]
        check('1d run.sh: cases file outside the repo (%s) -> exit 0, 1 MATCH' % cp.replace('\\', '/'),
              r.returncode if 'total: 1 case(s), 1 MATCH' in r.stdout else 'no MATCH line', 0,
              (r.stdout.strip().splitlines() or [''])[-1][:120])
        for x in runs:
            shutil.rmtree(os.path.join(ROOT, 'build', 'compare-dll', x), ignore_errors=True)
    finally:
        shutil.rmtree(outside, ignore_errors=True)
    # 1e through run.sh: side A's dll-runner is killed during "slow"; run.sh records A/Database.died,
    # runs side B and compares: exit 1 (DIFF "runner process ended"), not 2.
    cp = os.path.join(WORK, 'negtest-died-sh.json')
    write_json(cp, spec)
    bash = shutil.which('bash') or r'C:\Program Files\Git\bin\bash.exe'
    p = subprocess.Popen([bash, os.path.join(HERE, 'run.sh'), cp.replace('\\', '/'), 'self-rebuilt', '--no-db'],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
    import threading
    lines = []
    th = threading.Thread(target=lambda: lines.extend(p.stdout), daemon=True)
    th.start()
    base_dir = os.path.join(ROOT, 'build', 'compare-dll')
    t0, killed = time.time(), False
    while time.time() - t0 < 120 and p.poll() is None and not killed:
        for x in os.listdir(base_dir):
            if x.startswith('negtest-died-sh-self-rebuilt-nodb-'):
                f = os.path.join(base_dir, x, 'A', 'Database.json')
                if os.path.exists(f) and '"first"' in open(f, encoding='utf-8', errors='replace').read():
                    time.sleep(1)
                    subprocess.run(['taskkill', '/F', '/IM', 'dll-runner.exe'], capture_output=True)
                    killed = True
        time.sleep(0.2)
    rc = p.wait(timeout=600)
    th.join(timeout=10)
    out = ''.join(lines)
    runs = [x for x in os.listdir(base_dir) if x.startswith('negtest-died-sh-self-rebuilt-nodb-')]
    rep = {}
    for x in runs:
        rp = os.path.join(base_dir, x, 'report.json')
        if os.path.exists(rp):
            rep = {r['id']: r.get('where') for r in read_json(rp)['cases']}
    ok = (killed and '.died' in out and rep.get('first') is None and rep.get('slow') == 'runner process ended'
          and rep.get('after') == 'runner process ended')
    check('1e run.sh: side A runner killed during "slow" (killed=%s): run.sh goes on, compare exit 1, slow and after '
          'DIFF "runner process ended"' % killed, rc if ok else 'bad %r' % rep, 1,
          ([l for l in out.splitlines() if 'process ended' in l] or [''])[0][:120])
    for x in runs:
        shutil.rmtree(os.path.join(base_dir, x), ignore_errors=True)


# ---------------------------------------------------------------------------
# Review of c40cd18: false-pass paths. Every test marked "(old: pass)" got MATCH / no error from the
# tooling of c40cd18 and must now be refused. Run against another tooling folder with --tools DIR
# (e.g. the c40cd18 files from git show) to see which of them the old code let through.
# ---------------------------------------------------------------------------
def load_tool(name):
    import importlib.util
    spec = importlib.util.spec_from_file_location('cmp_%s_%d' % (name, len(results)), os.path.join(TOOLS, name + '.py'))
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, TOOLS)
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(TOOLS)
    return mod


def review_c40cd18_tests(base):
    import datetime as _dt
    import re
    inst = load_tool('instance')
    gp = {'main_path': True, 'no_sql': 'test: GetGPCode parses its argument only', 'expect_return': 0}

    def valid(spec):
        try:
            inst.validate_cases(spec)
            return 'valid'
        except inst.CaseError as e:
            return 'refused: %s' % str(e)[:110]

    # Findings 1 / 2: one undifferentiated "main_path_unreachable" -> "main_path_exempt" with a kind
    def top(fn):
        a, b = fresh(base, 'r12')
        for s in (a, b):
            j = read_json(os.path.join(s, 'cases.json'))
            fn(j)
            write_json(os.path.join(s, 'cases.json'), j)
        return a, b
    a, b = top(lambda j: j.__setitem__('main_path_unreachable', {'GetGPCode': 'test: success path never reached'}))
    expect('review 1/2: old key main_path_unreachable (no kind) -> tool error (old: pass)', 2, a, b)
    a, b = top(lambda j: j.__setitem__('main_path_exempt', {'GetGPCode': {'kind': 'other', 'reason': 'test: some reason'}}))
    expect('review 1/2: main_path_exempt with an unknown kind -> tool error', 2, a, b)
    a, b = top(lambda j: j.__setitem__('main_path_exempt', {'GetGPCode': 'test: a reason without a kind'}))
    expect('review 1/2: main_path_exempt as a plain reason (no kind) -> tool error', 2, a, b)
    a, b = top(lambda j: j.__setitem__('main_path_exempt', {'GetGPCode': {'kind': 'undefined_behaviour',
                                                                          'reason': 'test: gated by stack garbage'}}))
    expect('review 1/2: main_path_exempt kind undefined_behaviour, MATCH cases -> MATCH', 0, a, b)

    # Finding 3: masks not bounded by literal context, and a too long / unbounded group 1 at compare time
    def sqltext(s, t):
        sj = read_json(os.path.join(s, 'sql.json'))
        sj['cases']['getgpcode'] = [{'event': 'rpc_completed', 'db': 'AccountDB', 'text': t, 'result': 'OK',
                                     'row_count': 0}]
        write_json(os.path.join(s, 'sql.json'), sj)

    def masked(rx, ta, tb):
        a, b = fresh(base, 'r3')
        sqltext(a, ta)
        sqltext(b, tb)
        edit_spec((a, b), 'getgpcode', set_spec(mask=[{'field': 'sql', 'regex': rx, 'reason': 'test: masked bytes'}]))
        return a, b
    q = "SELECT UsePeriod FROM RegIPAddress WHERE IP = ''%s'' )) AND Active =''1''"
    for rx, ta, tb in (('exec (.*)', "exec sp_x ''ab'' 1", "exec sp_y ''cd'' 2"),
                       ('IP = (.*)', q % 'ab', q % 'cd'),
                       (r'^.([\s\S]*)', q % 'ab', q % 'cd'),
                       (r'(?s)\A.(.*)\Z', q % 'ab', q % 'cd')):
        a, b = masked(rx, ta, tb)
        expect('review 3: mask %r (no closing literal) -> tool error (old: pass)' % rx, 2, a, b)
    a, b = masked(r"IP = ''([\s\S]*?)'' \)\)", q % ('A' * 300), q % ('B' * 300))
    expect('review 3: valid mask, group 1 hides 300 bytes (> 256) -> tool error (old: pass)', 2, a, b)
    a, b = masked(r"IP = ''([\s\S]*?)'' \)\)", q % ('&#1;' * 200), q % ('&#2;' * 200))
    expect('review 3: valid mask, 200 escaped bytes ("&#N;" = 1 byte, <= 256) -> MATCH', 0, a, b)
    a, b = masked(r"IP = ''([\s\S]*?)'' \)\)", q % '\xe4\x84', q % 'K?\xd8')
    expect('review 3: the k6 mask still works -> MATCH', 0, a, b)
    cmp = load_tool('compare')
    try:
        got = 'not refused: %r' % cmp.apply_mask([re.compile(r'IP = (.*)')], 'IP = abc')
    except cmp.ToolError as e:
        got = 'refused'
        print('     (%s)' % e)
    check('review 3: apply_mask, group 1 reaches the end of the field -> refused at compare time (old: pass)',
          got, 'refused', got)

    # Finding 4: return_only only for an allow-listed export without parameters
    ro = dict(gp, return_only='test: the return value is the only output')
    a, b = pair(base, 'r4', 'getgpcode', None, None, spec=set_spec(args=[], **ro))
    expect('review 4: return_only on GetGPCode called with no argument (prototype has 2) -> tool error (old: pass)', 2, a, b)
    a, b = pair(base, 'r4', 'getgpcode', None, None, spec=set_spec(args=[], export='ServerExit', **ro))
    expect('review 4: return_only on ServerExit (no parameter, but the return is not its output) -> tool error '
           '(old: pass)', 2, a, b)
    ret = [c for c in read_json(os.path.join(base, 'B', 'Clan.json'))['cases'] if c['id'] == 'clan-ticket'][0]['ret']

    def ticket(**kw):
        a, b = fresh(base, 'r4-ticket')
        for s in (a, b):
            sj = read_json(os.path.join(s, 'sql.json'))
            sj['cases']['clan-ticket'] = []
            write_json(os.path.join(s, 'sql.json'), sj)
        fields = dict(export='GetTicket', args=[], main_path=True, no_sql='test: GetTicket calls rand only',
                      return_only='test: no argument, the return is its only output', expect_return=ret)
        fields.update(kw)
        edit_spec((a, b), 'clan-ticket', set_spec(**fields))
        return a, b
    expect('review 4: return_only on Clan.GetTicket (allow-listed), expect_return right -> MATCH', 0, *ticket())
    expect('review 4: return_only on Clan.GetTicket, expect_return wrong -> DIFF', 1, *ticket(expect_return=ret + 1))
    wide = dict(expect_return=None, ignore=['return'], expect_range=[-2147483648, 2147483647],
                reasons={'ignore': 'test: random return value', 'expect_range': 'test: any value of the int32 range'})
    expect('review 4: return_only + ignore return + full int32 expect_range -> tool error (old: pass)', 2, *ticket(**wide))

    # Finding 5: hex evidence equal to the buffer's own bytes, or of a single byte without a reason
    a, b = pair(base, 'r5', 'getgpcode', None, None, spec=set_spec(expect_buffers={'1': {'hex': '30'}}, **gp))
    expect('review 5: expect_buffers hex of 1 byte without a reason -> tool error (old: pass)', 2, a, b)
    a, b = pair(base, 'r5', 'getgpcode', None, None, spec=set_spec(
        expect_buffers={'1': {'hex': '30'}}, reasons={'expect_buffers': 'test: PG is one character'}, **gp))
    expect('review 5: expect_buffers hex of 1 byte with reasons.expect_buffers -> MATCH', 0, a, b)

    def untouched(c):
        for x in c['buffers']:
            if x['arg'] == 1:
                x['hex'], x['text'] = '6162' + '00' * 6, 'ab'

    def init_spec(c):
        set_spec(expect_buffers={'1': {'hex': '6162'}}, **gp)(c)
        c['args'][1] = {'type': 'out', 'size': 8, 'init': 'ab'}
    a, b = pair(base, 'r5', 'getgpcode', untouched, untouched, spec=init_spec)
    expect('review 5: expect_buffers hex equal to the buffer\'s init bytes (DLL wrote nothing) -> tool error '
           '(old: pass)', 2, a, b)

    # Finding 6: expect_log wide patterns on log-shaped lines
    def log(text):
        def f(c):
            t = _dt.datetime.fromtimestamp(c['t_start']).strftime('%H%M%S')
            c['log'] = [{'file': 'x.log', 'lines': ['%s|%s' % (t, text)]}]
        return f
    for rx, line in ((r'<HHMMSS>\|.*', 'GetGPCode x'),
                     (r'<HHMMSS>\|[A-Za-z]+ .*', 'GetGPCode x'),
                     (r'<HHMMSS>\|\w+ \[7 \]', 'PCRNoReservProduct [7 ]')):
        a, b = pair(base, 'r6', 'getgpcode', log(line), log(line), spec=set_spec(expect_log=rx, **gp))
        expect('review 6: expect_log %r -> tool error (old: pass)' % rx, 2, a, b)
    rx = r'<HHMMSS>\|GetGPCode lpsz \[PTP-RUD001\]'
    a, b = pair(base, 'r6', 'getgpcode', log('GetGPCode lpsz [PTP-RUD001]'), log('GetGPCode lpsz [PTP-RUD001]'),
                spec=set_spec(expect_log=rx, **gp))
    expect('review 6: expect_log with the export name and its argument -> MATCH', 0, a, b)

    # Finding 7: ignore return + a near-full expect_range needs its own reason
    rr = dict(gp, expect_return=None, ignore=['return'], expect_range=[-2147483648, 2147483647],
              expect_buffers={'1': {'text': '0'}}, reasons={'ignore': 'test: undefined return value'})
    a, b = pair(base, 'r7', 'getgpcode', None, None, spec=set_spec(**rr))
    expect('review 7: main path, ignore return + full int32 expect_range without reasons.expect_range -> tool error '
           '(old: pass)', 2, a, b)
    a, b = pair(base, 'r7', 'getgpcode', None, None, spec=set_spec(**dict(rr, expect_range=[-1, 2147483647])))
    expect('review 7: main path, expect_range of 2^31 + 1 values without its reason -> tool error (old: pass)', 2, a, b)
    c = {'id': 't', 'dll': 'Database', 'export': 'GetPCUseTime', 'ignore': ['return'], 'expect_range': [1700000000, 2147483647],
         'reasons': {'ignore': 'test: the return is the call time'}, 'args': [{'type': 'str', 'value': 'x'}]}
    check('review 7: nodb-all GetPCUseTime range [1700000000, 2^31-1] stays valid without its own reason',
          valid({'cases': [c]}), 'valid')
    c = dict(c, reasons={'ignore': 'test: the return is the call time', 'bogus': 'test: unknown reason key'})
    check('review 7: an unknown "reasons" key is refused', valid({'cases': [c]})[:7], 'refused')


def final_coverage_tests(base):
    """1b / 1c in coverage.py on a private folder: an export declared unreachable counts as covered
    with a MATCH and no DIFF, is listed with its reason; masks are listed with their reason."""
    work = os.path.join(WORK, 'coverage-final')
    shutil.rmtree(work, ignore_errors=True)
    cases_dir, runs_dir = os.path.join(work, 'cases'), os.path.join(work, 'runs')
    os.makedirs(cases_dir)
    run = os.path.join(runs_dir, 'cov-pilot-20990101-000000')
    shutil.copytree(base, run)
    pin_current_dlls(run)
    label_sides(os.path.join(run, 'A'), os.path.join(run, 'B'))   # review of b2fffb9 6: new reports need the pair
    j = read_json(os.path.join(base, 'A', 'cases.json'))
    j['main_path_exempt'] = {'GetGPCode': {'kind': 'unreachable', 'reason': 'test: success path cannot be reached'},
                             'GetUseID': {'kind': 'unobservable', 'reason': 'test: no effect the runner sees'},
                             'CharLog': {'kind': 'undefined_behaviour', 'reason': 'test: gated by stack garbage'}}
    for c in j['cases']:
        if c['id'] == 'getgpcode':
            c['mask'] = [{'field': 'sql', 'regex': r"IP = '([^']*)' AND", 'reason': 'test: listed mask reason'}]
        if c['export'] in ('GetUseID', 'CharLog'):
            c.pop('main_path', None)
    for path in (os.path.join(cases_dir, 'cov.json'), os.path.join(run, 'A', 'cases.json'),
                 os.path.join(run, 'B', 'cases.json')):
        write_json(path, j)

    def cov():
        subprocess.run(PY + [os.path.join(HERE, 'compare.py'), os.path.join(run, 'A'), os.path.join(run, 'B'), run],
                       capture_output=True)
        r = subprocess.run(PY + [os.path.join(HERE, 'coverage.py'), '--cases-dir', cases_dir, '--runs-dir', runs_dir],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        return r.stdout
    out = cov()
    line = [l for l in out.splitlines() if ' GetGPCode ' in l and l.startswith('Database')]
    check('1b coverage: export declared unreachable, MATCH, no DIFF -> covered, listed with its reason',
          bool(line and '<-' not in line[0] and 'success path cannot be reached' in out), True, line[0][:120] if line else '')
    check('1c coverage: mask listed with its reason', 'test: listed mask reason' in out, True)
    # Review of c40cd18, findings 1 / 2: each exemption kind is listed and counted on its own; the final
    # line does not hide them (the old coverage.py printed one "unreachable" list and one total).
    fin = [l for l in out.splitlines() if l.startswith('coverage: ')]
    kinds_ok = (bool(fin) and '1 unreachable, 1 unobservable, 1 undefined behaviour' in fin[0]
                and 'main path exempt, kind unobservable (1):' in out and 'test: no effect the runner sees' in out
                and 'main path exempt, kind undefined_behaviour (1):' in out)
    check('review c40cd18 1/2 coverage: each exemption kind listed and counted in the final line', kinds_ok, True,
          fin[0][:150] if fin else '')
    rows = {e: [l for l in out.splitlines() if (' %s ' % e) in l and l.startswith('Database')] for e in ('GetUseID', 'CharLog')}
    check('review c40cd18 1/2 coverage: main column shows unobs / ub',
          bool(rows['GetUseID'] and rows['GetUseID'][0].split()[-1] == 'unobs' and rows['CharLog']
               and rows['CharLog'][0].split()[-1] == 'ub'), True, '%s | %s' % (rows['GetUseID'][:1], rows['CharLog'][:1]))
    rep = read_json(os.path.join(run, 'report.json'))
    for r in rep['cases']:
        if r['export'] == 'GetGPCode':
            r['status'] = 'DIFF'
    write_json(os.path.join(run, 'report.json'), rep)
    r = subprocess.run(PY + [os.path.join(HERE, 'coverage.py'), '--cases-dir', cases_dir, '--runs-dir', runs_dir],
                       capture_output=True, text=True, encoding='utf-8', errors='replace')
    line = [l for l in r.stdout.splitlines() if ' GetGPCode ' in l and l.startswith('Database')]
    check('1b coverage: export declared unreachable with a DIFF case -> not covered',
          bool(line and '<- ' in line[0] and 'DIFF' in line[0]), True, line[0][:120] if line else '')
    shutil.rmtree(work, ignore_errors=True)


# ---------------------------------------------------------------------------
# Phase 009: DLL pairs (side.json), expect_diff, expect_sql_contains / expect_sql_absent, per_side,
# coverage rules for EXPECTED-DIFF and labelled reports, run.sh --a / --b, the baseline's PDB
# ---------------------------------------------------------------------------
SIDE_PATHS = {'original': 'server/{dll}.dll.goc', 'baseline-006': 'build/dll-006/{dll}/{dll}.dll',
              'rebuilt': 'build/dll/{dll}/{dll}.dll'}   # run.sh dll_path


def label_sides(a, b, la='original', lb='rebuilt', paths='real'):
    """Write side.json into both sides of a copied run as run.sh does (label, runner side type, repo path,
    SHA-256 of what the runner loaded); the runner outputs' "side" is set to the label's runner type.
    paths="negtest": "negtest/<label>/<Dll>.dll", accepted only with CMPDLL_TEST_SIDE_PATHS=1."""
    for d, lab in ((a, la), (b, lb)):
        typ = 'original' if lab == 'original' else 'rebuilt'
        dlls = {}
        for kind in ('Database', 'Clan'):
            p = os.path.join(d, kind + '.json')
            if os.path.exists(p):
                j = read_json(p)
                if j.get('side') != typ:
                    j['side'] = typ
                    write_json(p, j)
                path = SIDE_PATHS[lab].format(dll=kind) if paths == 'real' else 'negtest/%s/%s.dll' % (lab, kind)
                dlls[kind] = {'path': path, 'sha256': j['dll_sha256']}
        write_json(os.path.join(d, 'side.json'), {'label': lab, 'runner_side': typ, 'dlls': dlls})


def pin_current_dlls(run_dir):
    """Coverage fixtures: set the runner outputs' dll_sha256 of a copied run to the current server/<Dll>.dll.goc
    (A) and build/dll/<Dll>/<Dll>.dll (B), so the fixture stays "current" after build/dll is rebuilt."""
    import hashlib
    for s, tmpl in (('A', os.path.join(ROOT, 'server', '{k}.dll.goc')),
                    ('B', os.path.join(ROOT, 'build', 'dll', '{k}', '{k}.dll'))):
        for k in ('Database', 'Clan'):
            p = os.path.join(run_dir, s, k + '.json')
            if os.path.exists(p):
                j = read_json(p)
                with open(tmpl.format(k=k), 'rb') as f:
                    j['dll_sha256'] = hashlib.sha256(f.read()).hexdigest()
                write_json(p, j)


def add_case_copy(run_dir, cid, new_id, cases_files=()):
    """Duplicate case cid as new_id right after it in a copied run (cases.json of both sides and the extra
    cases_files, runner outputs, sql.json): a second case of the same export with the same results."""
    for s in ('A', 'B'):
        d = os.path.join(run_dir, s)
        for p in [os.path.join(d, 'cases.json')] + list(cases_files if s == 'A' else ()):
            j = read_json(p)
            i = [c['id'] for c in j['cases']].index(cid)
            j['cases'].insert(i + 1, dict(copy.deepcopy(j['cases'][i]), id=new_id))
            write_json(p, j)
        dll, _ = find_case_with(d, lambda c: c['id'] == cid)
        p = os.path.join(d, dll + '.json')
        j = read_json(p)
        i = [c['id'] for c in j['cases']].index(cid)
        j['cases'].insert(i + 1, dict(copy.deepcopy(j['cases'][i]), id=new_id))
        write_json(p, j)
        p = os.path.join(d, 'sql.json')
        j = read_json(p)
        j['cases'][new_id] = copy.deepcopy(j['cases'][cid])
        j['order'].insert(j['order'].index(cid) + 1, new_id)
        write_json(p, j)


def die_side(b, keep):
    """Side B's Database runner ended during its case number keep + 1 (as final_compare_tests 1e)."""
    p = os.path.join(b, 'Database.json')
    j = read_json(p)
    ids = [c['id'] for c in j['cases']]
    head = {k: v for k, v in j.items() if k not in ('cases', 'stray_wire')}
    text = json.dumps(head, indent=1)[:-2] + ',\n  "cases": [\n'
    text += ',\n'.join('    ' + json.dumps(c) for c in j['cases'][:keep])
    with open(p, 'w', encoding='utf-8') as f:
        f.write(text)
    with open(os.path.join(b, 'Database.died'), 'w') as f:
        f.write('exit 9\n')
    sj = read_json(os.path.join(b, 'sql.json'))
    gone = ids[keep + 1:]
    sj['order'] = [c for c in sj['order'] if c not in gone]
    for c in gone:
        sj['cases'].pop(c, None)
    sj['died'] = ['Database']
    write_json(os.path.join(b, 'sql.json'), sj)
    return ids


def edit_sql(side_dir, cid, fn):
    p = os.path.join(side_dir, 'sql.json')
    j = read_json(p)
    for e in j['cases'][cid]:
        fn(e)
    write_json(p, j)


def report_of(a):
    p = os.path.join(os.path.dirname(a), 'report.json')
    return read_json(p) if os.path.exists(p) else {'cases': []}


def case_of(a, cid):
    return ([r for r in report_of(a)['cases'] if r['id'] == cid] or [{}])[0]


def phase009_compare_tests(base):
    def ed(fields, pairs=('original-rebuilt',), **kw):
        x = {'fields': list(fields), 'fix': '009-T1', 'reason': 'test: intended difference of the fix',
             'pairs': list(pairs)}
        x.update(kw)
        return set_spec(expect_diff=x)

    def ret(v):
        def f(c):
            c['ret'] = v
        return f

    def run(name, cid, fa=None, fb=None, spec=None, la='original', lb='rebuilt', labels=True):
        a, b = pair(base, name, cid, fa, fb, spec=spec)
        if labels:
            label_sides(a, b, la, lb)
        return a, b

    def all_of(*fns):
        return lambda c: [f(c) for f in fns]

    def fixed(**kw):   # review of b2fffb9: the fixed side's absolute assertions an expect_diff needs
        return set_spec(per_side={'rebuilt': kw})
    r7 = fixed(expect_return=7)

    # expect_diff: both directions
    a, b = run('x1', 'getgpcode', fb=ret(7), spec=all_of(ed(['return']), r7))
    rc, msg = compare(a, b)
    r, rep = case_of(a, 'getgpcode'), report_of(a)
    txt = open(os.path.join(os.path.dirname(a), 'report.txt'), encoding='utf-8').read()
    check('009 expect_diff: listed field differs -> EXPECTED-DIFF, exit 0, counted apart from MATCH / DIFF',
          (rc, r.get('status'), rep.get('expected_diff_count'), 'total: 16 case(s), 15 MATCH, 1 EXPECTED-DIFF, 0 DIFF' in txt,
           'EXPECTED-DIFF getgpcode: expected difference (fix 009-T1)' in txt),
          (0, 'EXPECTED-DIFF', 1, True, True), msg)
    # Review of b2fffb9, finding 7: a real main path (it would pass on both sides), so reverting
    # compare.py "main_path_ok ... status == 'MATCH'" makes this test fail.
    gp_main = set_spec(main_path=True, no_sql='test: GetGPCode sends no SQL', expect_buffers={'1': {'text': '0'}},
                       expect_return=0)
    line = 'GetGPCode test line of the fix'
    a, b = run('x1m', 'getgpcode', fb=lambda c: c.update(log=[{'file': 'neg.log', 'lines': [line]}]),
               spec=all_of(gp_main, ed(['log']), fixed(expect_log=line)))
    rc, msg = compare(a, b)
    r = case_of(a, 'getgpcode')
    check('009 expect_diff: an EXPECTED-DIFF main path (passing on both sides) never passes',
          (rc, r.get('status'), r.get('main_path'), r.get('expect_fail_a'), r.get('expect_fail_b'), r.get('main_path_ok')),
          (0, 'EXPECTED-DIFF', True, [], [], False), msg)
    a, b = run('x2', 'getgpcode', spec=all_of(ed(['return']), fixed(expect_return=0)))
    expect('009 expect_diff: listed field equal -> DIFF "expected difference not seen" (old: MATCH)', 1, a, b)
    check('009 ... where says "expected difference not seen"',
          'expected difference not seen' in (case_of(a, 'getgpcode').get('where') or ''), True)

    def ret_and_out(c):
        c['ret'] = 7
        for x in c['buffers']:
            if x['arg'] == 1:
                x['text'], x['hex'] = '1', '3100000000000000'
    a, b = run('x3', 'getgpcode', fb=ret_and_out, spec=all_of(ed(['return']), r7))
    expect('009 expect_diff: an unlisted field (out) differs too -> DIFF', 1, a, b)
    check('009 ... where names the unlisted field',
          'is not in expect_diff' in (case_of(a, 'getgpcode').get('where') or ''), True)
    a, b = run('x4', 'getgpcode', fb=ret(7), spec=all_of(ed(['return', 'out']), fixed(
        expect_return=7, expect_buffers={'1': {'text': '0'}})))
    expect_msg('009 expect_diff: two fields listed, only one differs -> DIFF (not seen)', 1,
               'expected difference not seen', a, b)
    a, b = run('x5', 'getgpcode', fb=ret(7), spec=all_of(ed(['return'], pairs=['baseline-006-rebuilt']), r7))
    expect('009 expect_diff for another pair: ignored, the difference is a DIFF', 1, a, b)
    check('009 ... as a plain "return value" DIFF', case_of(a, 'getgpcode').get('where'), 'return value')
    a, b = run('x6', 'getgpcode', spec=all_of(ed(['return'], pairs=['baseline-006-rebuilt']), fixed(expect_return=0)))
    expect('009 expect_diff for another pair, no difference -> MATCH', 0, a, b)
    a, b = run('x7', 'getgpcode', fb=ret(7), spec=all_of(ed(['return'], pairs=['original-rebuilt', 'baseline-006-rebuilt']),
                                                         set_spec(per_side={'b': {'expect_return': 7}})),
               la='rebuilt', lb='rebuilt')
    expect_msg('009 expect_diff in a self run (rebuilt-rebuilt is never a pair) -> DIFF', 1, 'DIFF getgpcode: return value',
               a, b)
    a, b = run('x8', 'getgpcode', fb=set_spec(error='export not found'), spec=all_of(ed(['return']), r7))
    expect_msg('009 expect_diff never excuses a runner error -> DIFF', 1, 'runner error', a, b)
    a, b = run('x9', 'getgpcode', fb=ret(7), spec=all_of(ed(['return']), set_spec(per_side={'b': {'expect_return': 7}})),
               labels=False)
    expect_msg('009 expect_diff in a run without side.json -> tool error', 2, 'the run has no side labels', a, b)
    a, b = run('x10', 'getgpcode', fb=ret(7), spec=all_of(ed(['return'], pairs=['baseline-006-rebuilt']), r7),
               la='baseline-006', lb='rebuilt')
    expect('009 expect_diff for baseline-006-rebuilt in a baseline-006 vs rebuilt run -> EXPECTED-DIFF', 0, a, b)
    check('009 ... report records pair baseline-006-rebuilt and side A baseline-006',
          (report_of(a).get('pair'), (report_of(a).get('sides', {}).get('A') or {}).get('label')),
          ('baseline-006-rebuilt', 'baseline-006'))

    def inject(e):
        if e.get('text'):
            e['text'] = e['text'].replace("'cmpok'", "'cmp''ok'")
    fixed_sql = fixed(expect_sql_contains=CT_FULL,
                      expect_sql_absent=r"values\('cmpok','CmpChar'")   # third review: the old statement, declared
    a, b = pair(base, 'x11', 'clan-ticket', None, None, spec=all_of(ed(['sql']), fixed_sql))
    edit_sql(b, 'clan-ticket', inject)
    label_sides(a, b)
    expect('009 expect_diff sql: SQL text differs -> EXPECTED-DIFF', 0, a, b)

    # side.json checks
    a, b = run('x12', 'getgpcode')
    j = read_json(os.path.join(b, 'side.json'))
    j['dlls']['Database']['sha256'] = '0' * 64
    write_json(os.path.join(b, 'side.json'), j)
    expect('009 side.json SHA-256 differs from what the runner loaded -> tool error', 2, a, b)
    a, b = run('x13', 'getgpcode')
    j = read_json(os.path.join(a, 'side.json'))
    j['label'], j['runner_side'] = 'baseline-006', 'rebuilt'
    write_json(os.path.join(a, 'side.json'), j)
    expect('009 side.json label baseline-006 on an original runner output -> tool error', 2, a, b)
    a, b = run('x14', 'getgpcode')
    rc, msg = compare(a, b)
    txt = open(os.path.join(os.path.dirname(a), 'report.txt'), encoding='utf-8').read()
    sha = read_json(os.path.join(a, 'Database.json'))['dll_sha256']
    check('009 report: both sides with label and SHA-256 (report.txt and report.json)',
          (rc, 'side A: original' in txt, 'A Database.dll sha256 %s' % sha in txt, 'side B: rebuilt' in txt,
           report_of(a)['sides']['A']['dlls']['Database']['sha256'] == sha), (0, True, True, True, True), msg)

    # rows: per-case change and the run-level accounting
    ct = {'ClanDB.CT': None}

    def rows(before, after):
        def f(c):
            c['rows'] = {'ClanDB.CT': {'table': 'ClanDB.dbo.CT', 'before': before, 'after': after}}
        return f

    def after_ct(side_dir, n):
        p = os.path.join(side_dir, 'rows-after.json')
        j = read_json(p)
        j['ClanDB']['dbo.CT'] = n
        write_json(p, j)
    def rows_spec(fields, na=1, nb=0):   # review of b2fffb9, finding 3: declared numbers on both sides
        return all_of(set_spec(expect_rows=ct, per_side={'a': {'expect_rows': {'ClanDB.CT': na}},
                                                         'rebuilt': {'expect_rows': {'ClanDB.CT': nb}}}), ed(fields))
    a, b = run('x15', 'clan-ticket', fa=rows(10, 11), fb=rows(10, 10), spec=rows_spec(['rows']))
    after_ct(b, 10)
    rc, msg = compare(a, b)
    check('009 expect_diff rows: case and run level agree -> EXPECTED-DIFF, run-level row DIFF excused',
          (rc, case_of(a, 'clan-ticket').get('status'), report_of(a).get('run_level'),
           report_of(a).get('run_level_expected')), (0, 'EXPECTED-DIFF', [], {'rows': {'clandb.dbo.ct': -1}}), msg)
    a, b = run('x16', 'clan-ticket', fa=rows(10, 11), fb=rows(10, 10), spec=rows_spec(['rows']))
    after_ct(b, 9)
    rc, msg = compare(a, b)
    check('009 expect_diff rows: run-level change not what the cases account for -> run-level DIFF',
          (rc, bool(report_of(a).get('run_level'))), (1, True), msg)
    a, b = run('x17', 'clan-ticket', fa=rows(10, 11), fb=rows(10, 10), spec=rows_spec(['rows']))
    rc, msg = compare(a, b)
    check('009 expect_diff rows: per-case difference but no run-level difference -> run-level DIFF',
          (rc, bool(report_of(a).get('run_level'))), (1, True), msg)
    a, b = run('x18', 'clan-ticket', fa=rows(10, 11), fb=rows(10, 11), spec=rows_spec(['rows'], 1, 1))
    expect_msg('009 expect_diff rows: per-case rows equal -> DIFF (not seen)', 1, 'expected difference not seen', a, b)

    def ret_rows(v, before, after):
        def f(c):
            c['ret'] = v
            rows(before, after)(c)
        return f
    a, b = run('x19', 'clan-ticket', fa=rows(10, 11), fb=ret_rows(9, 10, 10), spec=lambda c: (
        set_spec(expect_rows=ct, per_side={'a': {'expect_rows': {'ClanDB.CT': 1}}, 'rebuilt': {'expect_return': 9}})(c),
        ed(['return'])(c)))
    rc, msg = compare(a, b)
    check('009 expect_diff active: unlisted rows differ -> case DIFF',
          (rc, case_of(a, 'clan-ticket').get('status'), 'rows' in (case_of(a, 'clan-ticket').get('where') or '')),
          (1, 'DIFF', True), msg)

    # per_side: evaluated on the named side only
    a, b = run('x20', 'getgpcode', spec=set_spec(per_side={'b': {'expect_return': 5}}))
    rc, msg = compare(a, b)
    r = case_of(a, 'getgpcode')
    check('009 per_side b: wrong expect_return -> DIFF, failure on side B only',
          (rc, r.get('expect_fail_a'), bool(r.get('expect_fail_b'))), (1, [], True), msg)
    a, b = run('x21', 'getgpcode', spec=set_spec(per_side={'a': {'expect_return': 0}}))
    expect('009 per_side a: right expect_return -> MATCH', 0, a, b)
    a, b = run('x22', 'getgpcode', spec=set_spec(per_side={'baseline-006': {'expect_return': 5}}))
    expect('009 per_side keyed by a label not in the run (baseline-006) -> not evaluated, MATCH', 0, a, b)
    a, b = run('x23', 'getgpcode', spec=set_spec(per_side={'original': {'expect_return': 5}}))
    rc, msg = compare(a, b)
    r = case_of(a, 'getgpcode')
    check('009 per_side keyed by label original -> evaluated on side A only',
          (rc, bool(r.get('expect_fail_a')), r.get('expect_fail_b')), (1, True, []), msg)
    a, b = run('x24', 'getgpcode', spec=set_spec(per_side={'rebuilt': {'expect_return': 0}}), labels=False)
    expect_msg('009 per_side keyed by a label in a run without side.json -> tool error', 2,
               'expect_diff or a label-keyed per_side, but the run has no side labels', a, b)
    a, b = run('x24b', 'getgpcode', spec=set_spec(per_side={'b': {'expect_return': 5}}), fb=set_spec(error='x'))
    rc, msg = compare(a, b)
    check('009 per_side on a side without a result -> failure recorded on that side',
          bool(case_of(a, 'getgpcode').get('expect_fail_b')), True, msg)

    # expect_sql_contains / expect_sql_absent
    ins = r"INSERT INTO CT \(userid, ChName"
    a, b = run('x25', 'clan-ticket', spec=set_spec(expect_sql_contains=ins))
    expect('009 expect_sql_contains found on both sides -> MATCH', 0, a, b)
    a, b = run('x26', 'clan-ticket', spec=set_spec(expect_sql_contains=r"INSERT INTO CT \(userid, Nothing"))
    expect('009 expect_sql_contains not found -> DIFF', 1, a, b)
    a, b = run('x27', 'clan-ticket', spec=set_spec(per_side={'b': {'expect_sql_absent': r"values\('cmpok',"}}))
    rc, msg = compare(a, b)
    r = case_of(a, 'clan-ticket')
    check('009 per_side b expect_sql_absent found on B -> DIFF, on side B only',
          (rc, r.get('expect_fail_a'), bool(r.get('expect_fail_b'))), (1, [], True), msg)
    a, b = pair(base, 'x28', 'clan-ticket', None, None, spec=lambda c: (ed(['sql'])(c), set_spec(per_side={
        'original': {'expect_sql_contains': r"values\('cmpok','CmpChar'"},
        'rebuilt': {'expect_sql_contains': CT_FULL, 'expect_sql_absent': r"values\('cmpok',"}})(c)))
    edit_sql(b, 'clan-ticket', inject)
    label_sides(a, b)
    expect('009 security shape: original shows the raw literal, rebuilt the doubled one, expect_diff sql -> '
           'EXPECTED-DIFF', 0, a, b)
    a, b = pair(base, 'x29', 'clan-ticket', None, None, spec=lambda c: (ed(['sql'])(c), set_spec(per_side={
        'rebuilt': {'expect_sql_absent': r"values\('cmpok',"}})(c)))
    edit_sql(b, 'clan-ticket', lambda e: e.update(text=(e.get('text') or '') + ' '))
    label_sides(a, b)
    expect('009 security shape: rebuilt still sends the raw literal (fix missing) -> DIFF', 1, a, b)
    a, b = run('x30', 'getgpcode', spec=set_spec(expect_sql_contains=r"select GPCode from"))
    expect('009 expect_sql_contains on a case without SQL -> DIFF', 1, a, b)

    # validation (compare.py and check-cases refuse the cases file). Review of b2fffb9, finding 7: each refusal is
    # checked by its message, so a refusal for another reason does not pass.
    bad = {
        'expect_diff unknown field': (ed(['retrun']), 'expect_diff "fields" must be'),
        'expect_diff empty fields': (ed([]), 'expect_diff "fields" must be'),
        'expect_diff duplicate field': (ed(['return', 'return']), 'expect_diff "fields" must be'),
        'expect_diff empty reason': (ed(['return'], reason=''), 'expect_diff needs a reason'),
        'expect_diff reason shorter than 8': (ed(['return'], reason='short'), 'expect_diff needs a reason'),
        'expect_diff empty fix': (ed(['return'], fix=''), 'expect_diff "fix" must be'),
        'expect_diff unknown pair': (ed(['return'], pairs=['original-original']), 'expect_diff "pairs" must be'),
        'expect_diff empty pairs': (ed(['return'], pairs=[]), 'expect_diff "pairs" must be'),
        'expect_diff without pairs': (set_spec(expect_diff={'fields': ['return'], 'fix': '009-T1',
                                                            'reason': 'test: missing pairs key'}),
                                      '"expect_diff" needs exactly'),
        'expect_diff field also ignored': (lambda c: (ed(['out'])(c), set_spec(
            ignore=['buffers'], reasons={'ignore': 'test: buffers ignored'})(c)), 'is ignored by the case'),
        'expect_diff rows without expect_rows': (ed(['rows']), 'needs the tables in the top-level "expect_rows"'),
        'per_side unknown side': (set_spec(per_side={'c': {'expect_return': 0}}), 'unknown side'),
        'per_side unknown assertion': (set_spec(per_side={'b': {'expect_bogus': [208]}}), 'must be a non-empty object of'),
        'per_side empty': (set_spec(per_side={'b': {}}), 'must be a non-empty object of'),
        'per_side expect_rows key not a null top-level key': (set_spec(per_side={'b': {'expect_rows': {'ClanDB.CT': 1}}}),
                                                              'must also be a top-level expect_rows key with value null'),
        'null expect_rows key used nowhere': (set_spec(expect_rows={'ClanDB.CT': None}),
                                              'are null (count only) but no per_side expect_rows'),
        'per_side expect_log too wide': (set_spec(per_side={'b': {'expect_log': '.*'}}), 'is too wide'),
        'no_sql with expect_sql_contains': (set_spec(main_path=True, expect_return=0, no_sql='test: no SQL at all here',
                                                     expect_buffers={'1': {'text': '0'}},
                                                     expect_sql_contains=r"select GPCode from"),
                                            '"no_sql" with "expect_sql_contains"'),
    }
    for wide in ('update', '.*', "'", 'select .*', 'INSERT INTO', '[a-z]+ where [a-z]', r'x|INSERT INTO CT \(user',
                 r'(?s).*values\(', 'GPCode'):
        bad['expect_sql_contains too wide %r' % wide] = (set_spec(expect_sql_contains=wide), 'is too wide')
    bad['per_side expect_sql_absent too wide'] = (set_spec(per_side={'b': {'expect_sql_absent': "'.*'"}}), 'is too wide')
    for name, (fn, sub) in bad.items():
        a, b = run('xv', 'getgpcode', spec=fn)
        expect_msg('009 refused: %s -> tool error' % name, 2, sub, a, b)
    p = os.path.join(WORK, 'x-check.json')
    j = read_json(os.path.join(base, 'A', 'cases.json'))
    for c in j['cases']:
        if c['id'] == 'getgpcode':
            c['expect_diff'] = {'fields': ['return'], 'fix': '009-T1', 'reason': '', 'pairs': ['original-rebuilt']}
    write_json(p, j)
    r = subprocess.run(PY + [os.path.join(TOOLS, 'instance.py'), 'check-cases', p], capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    check('009 check-cases: expect_diff with an empty reason -> INVALID (exit 2)', r.returncode, 2,
          r.stdout.strip()[-120:])


def phase009_coverage_tests(base):
    """coverage.py: EXPECTED-DIFF never counts as the MATCH or the main path an export needs; a labelled
    report counts only as original (A) vs rebuilt (B)."""
    work = os.path.join(WORK, 'coverage-009')
    shutil.rmtree(work, ignore_errors=True)
    cases_dir, runs_dir = os.path.join(work, 'cases'), os.path.join(work, 'runs')
    os.makedirs(cases_dir)
    run = os.path.join(runs_dir, 'cov-pilot-20990101-000000')
    shutil.copytree(base, run)
    j = read_json(os.path.join(base, 'A', 'cases.json'))
    for c in j['cases']:
        if c['id'] == 'getgpcode':
            # A passing no_sql main path on both sides; the only difference is an (expected) log line.
            c['expect_diff'] = {'fields': ['log'], 'fix': '009-T9', 'reason': 'test: listed intended difference',
                                'pairs': ['original-rebuilt']}
            c['per_side'] = {'rebuilt': {'expect_log': 'GetGPCode test line of the fix'}}
            c.update(main_path=True, no_sql='test: GetGPCode sends no SQL', expect_buffers={'1': {'text': '0'}},
                     expect_return=0)
    for path in (os.path.join(cases_dir, 'cov.json'), os.path.join(run, 'A', 'cases.json'),
                 os.path.join(run, 'B', 'cases.json')):
        write_json(path, j)
    edit_case(os.path.join(run, 'B'), 'Database', 'getgpcode',
              lambda c: c.update(log=[{'file': 'neg.log', 'lines': ['GetGPCode test line of the fix']}]))
    pin_current_dlls(run)
    label_sides(os.path.join(run, 'A'), os.path.join(run, 'B'))

    def cov(recompare=True, env=None):
        if recompare:
            subprocess.run(PY + [os.path.join(TOOLS, 'compare.py'), os.path.join(run, 'A'), os.path.join(run, 'B'), run],
                           capture_output=True, env=dict(os.environ, **env) if env else None)
        r = subprocess.run(PY + [os.path.join(TOOLS, 'coverage.py'), '--cases-dir', cases_dir, '--runs-dir', runs_dir],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        return r.stdout
    out = cov()
    st = case_of(os.path.join(run, 'A'), 'getgpcode')
    line = [l for l in out.splitlines() if ' GetGPCode ' in l and l.startswith('Database')]
    check('009 coverage: export whose only case is EXPECTED-DIFF (with a main path) -> not covered, "only EXPECTED-DIFF"',
          (st.get('status'), bool(line and 'no MATCH (only 1 EXPECTED-DIFF)' in line[0]), 'stale' in out),
          ('EXPECTED-DIFF', True, False), line[0][:140] if line else out[-200:])
    check('009 coverage: expect_diff listed with fix id and reason', 'fix 009-T9' in out and
          'test: listed intended difference' in out, True)
    # Review of b2fffb9, finding 7: a second GetGPCode case (MATCH, no main path) gives the export its MATCH, so
    # only the "status == 'MATCH'" condition of coverage.py's main-path count keeps it uncovered.
    add_case_copy(run, 'getgpcode', 'getgpcode-plain')
    for s in ('A', 'B'):
        edit_spec((os.path.join(run, s),), 'getgpcode-plain', set_spec(
            main_path=None, no_sql=None, expect_buffers=None, expect_return=None, expect_diff=None, per_side=None))
        edit_case(os.path.join(run, s), 'Database', 'getgpcode-plain', lambda c: c.update(log=[]))
    jc = read_json(os.path.join(run, 'A', 'cases.json'))
    write_json(os.path.join(cases_dir, 'cov.json'), jc)
    label_sides(os.path.join(run, 'A'), os.path.join(run, 'B'))
    out = cov()
    st2 = case_of(os.path.join(run, 'A'), 'getgpcode-plain').get('status')
    rep = read_json(os.path.join(run, 'report.json'))
    for r in rep['cases']:
        if r['id'] == 'getgpcode':
            r['main_path_ok'] = True   # hand-edited: an EXPECTED-DIFF main path must still not count
    write_json(os.path.join(run, 'report.json'), rep)
    out = cov(recompare=False)
    line = [l for l in out.splitlines() if ' GetGPCode ' in l and l.startswith('Database')]
    check('009 coverage: EXPECTED-DIFF with main_path_ok forced true, plus a MATCH case of the export -> still not '
          'covered (no main path)', (st2, bool(line and '<- no main path' in line[0])), ('MATCH', True),
          line[0][:140] if line else '')
    for r in rep['cases']:
        if r['id'] == 'getgpcode':
            r['status'] = 'WHATEVER'
    write_json(os.path.join(run, 'report.json'), rep)
    out = cov(recompare=False)
    line = [l for l in out.splitlines() if ' GetGPCode ' in l and l.startswith('Database')]
    check('009 coverage: unknown status counts as a DIFF', bool(line and '1 DIFF' in line[0]), True,
          line[0][:140] if line else '')
    # Labelled reports: only original (A) vs rebuilt (B) counts, even when the SHA-256 would match.
    cov()
    for side, lab, want in (('A', 'baseline-006', 'side A is'), ('B', 'baseline-006', 'side B is'),
                            ('A', 'rebuilt', 'side A is')):
        rep = read_json(os.path.join(run, 'report.json'))
        rep['sides'][side]['label'] = lab
        write_json(os.path.join(run, 'report.json'), rep)
        out = cov(recompare=False)
        check('009 coverage: report labelled %s = %s in a -pilot- folder -> stale' % (side, lab),
              want in out and 'stale' in out, True, ([l for l in out.splitlines() if 'stale' in l] or [''])[0][:140])
        cov()
    out = cov()
    check('009 coverage: report labelled original vs rebuilt -> current (no stale note)', 'stale' not in out, True)
    rep = read_json(os.path.join(run, 'report.json'))
    rep['pair'] = 'baseline-006-rebuilt'
    write_json(os.path.join(run, 'report.json'), rep)
    out = cov(recompare=False)
    check('009 coverage: report whose pair is not original-rebuilt -> stale', 'is not original-rebuilt' in out, True)
    # Review of b2fffb9, finding 6: a report of the phase 009 compare.py on a run without side.json (pair null) does
    # not fall back to the SHA-256 check; nor does a report whose side paths only the test override accepted.
    for s in ('A', 'B'):
        os.remove(os.path.join(run, s, 'side.json'))
        edit_spec((os.path.join(run, s),), 'getgpcode', set_spec(expect_diff=None, per_side=None))
    write_json(os.path.join(cases_dir, 'cov.json'), read_json(os.path.join(run, 'A', 'cases.json')))
    out = cov()
    rep = read_json(os.path.join(run, 'report.json'))
    check('review b2fffb9 6 coverage: report of the new compare.py without side labels (pair null) -> stale '
          '(old: counted by SHA-256)', ('pair' in rep, rep.get('pair'), 'pair None is not original-rebuilt' in out),
          (True, None, True), ([l for l in out.splitlines() if 'NOTE' in l] or [''])[0][:140])
    label_sides(os.path.join(run, 'A'), os.path.join(run, 'B'), paths='negtest')
    out = cov(env={'CMPDLL_TEST_SIDE_PATHS': '1'})
    rep = read_json(os.path.join(run, 'report.json'))
    check('review b2fffb9 6 coverage: report whose side paths only the test override accepted -> stale',
          (rep.get('pair'), 'side_path_override' in out and 'stale' in out), ('original-rebuilt', True),
          ([l for l in out.splitlines() if 'NOTE' in l] or [''])[0][:140])
    shutil.rmtree(work, ignore_errors=True)


def phase009_runner_tests():
    """The baseline's config is measured through the PDB in its own folder, also when the PDB path recorded
    in the DLL names an existing PDB that does not match (the situation once build/dll is rebuilt in 009);
    no matching PDB -> runner refusal. Then run.sh --a / --b: argument errors, a real --no-db run of
    baseline-006 vs rebuilt (side labels and SHA-256 in the report), and sql listed in expect_diff on a run
    without a capture -> not seen."""
    import hashlib
    src = os.path.join(ROOT, 'build', 'dll-006', 'Database', 'Database.dll')
    data = open(src, 'rb').read()
    i = data.find(b'RSDS')
    j = data.find(b'\0', i + 24)
    old_path = data[i + 24:j]
    mm = os.path.join(ROOT, 'build', 'compare-dll', 'Database.pdb')   # short enough to fit the recorded path
    new_path = mm.encode('ascii')
    ok = i > 0 and len(new_path) <= len(old_path) and not os.path.exists(mm)
    if not ok:
        check('009 PDB test: cannot place a mismatching PDB at %s (exists or path too long): skipped' % mm, None, True)
    else:
        spec = {'config': {'server_name': 'CmpServer'}, 'cases': [
            {'id': 'gp', 'dll': 'Database', 'export': 'GetGPCode',
             'args': [{'type': 'str', 'value': 'PTP-RUD001'}, {'type': 'out', 'size': 8}]}]}
        cp = os.path.join(WORK, 'pdb-cases.json')
        write_json(cp, spec)
        import glob
        import tempfile
        try:
            # copyfile, not copy: build/dll-006 files are read-only and copy() would keep that attribute.
            shutil.copyfile(os.path.join(ROOT, 'build', 'dll-006', 'Clan', 'Clan.pdb'), mm)   # does not match
            for name, with_pdb, want in (('matching PDB next to the DLL -> config measured', True, 0),
                                         ('no matching PDB next to the DLL -> runner refusal', False, 3)):
                d = os.path.join(WORK, 'pdb-' + ('with' if with_pdb else 'without'))
                shutil.rmtree(d, ignore_errors=True)
                os.makedirs(d)
                patched = data[:i + 24] + new_path + b'\0' * (len(old_path) - len(new_path)) + data[j:]
                with open(os.path.join(d, 'Database.dll'), 'wb') as f:
                    f.write(patched)
                if with_pdb:
                    shutil.copyfile(os.path.join(ROOT, 'build', 'dll-006', 'Database', 'Database.pdb'),
                                    os.path.join(d, 'Database.pdb'))
                out = os.path.join(d, 'out.json')
                p = subprocess.Popen([RUNNER, 'run', 'rebuilt', os.path.join(d, 'Database.dll'), cp, out, '--secret',
                                      SECRET, '--tag', 'A', '--no-markers'], stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE, text=True, errors='replace')
                so, se = p.communicate(timeout=300)
                msg = (se.strip().splitlines() or so.strip().splitlines() or [''])[-1][:140]
                measured = '(PDB) measured' in so
                check('009 PDB (recorded PDB path names a mismatching PDB): %s' % name,
                      (p.returncode, measured), (want, with_pdb), msg)
                # The runner leaves its temp folder (DLL copy) to the caller, also when it refuses.
                for t in glob.glob(os.path.join(tempfile.gettempdir(), 'cmpdll-%d-*' % p.pid)):
                    shutil.rmtree(t, ignore_errors=True)
                shutil.rmtree(d, ignore_errors=True)
        finally:
            if os.path.exists(mm):
                os.chmod(mm, 0o666)
                os.remove(mm)
    # The real runner reads a cases file with every phase 009 key (null expect_rows value, expect_diff,
    # per_side, expect_sql_*): accepted, and the null-valued table is still counted (rows in the output).
    spec = {'config': {'server_name': 'CmpServer'}, 'cases': [
        {'id': 'gp9', 'dll': 'Database', 'export': 'GetGPCode',
         'args': [{'type': 'str', 'value': 'PTP-RUD001'}, {'type': 'out', 'size': 8}],
         'expect_rows': {'AccountDB.CGameUser': None},
         'expect_diff': {'fields': ['rows', 'return'], 'fix': '009-T3', 'reason': 'test: runner reads new keys',
                         'pairs': ['original-rebuilt']},
         'expect_sql_absent': r"select GPCode from",
         'reasons': {'expect_errors': 'test: runner reads per-side expect_errors'},
         'per_side': {'b': {'expect_rows': {'AccountDB.CGameUser': 0}, 'expect_sql_contains': r"select GPCode from",
                            'expect_return': 0, 'expect_exception': None, 'expect_errors': [208],
                            'expect_sql_literal': [{'arg': 0, 'plain': True, 'reason': 'test: runner reads the key'}]},
                      'original': {'expect_return': 0, 'expect_rows': {'AccountDB.CGameUser': 0}}}}]}
    cp = os.path.join(WORK, 'keys009.json')
    write_json(cp, spec)
    r = subprocess.run(PY + [os.path.join(HERE, 'instance.py'), 'check-cases', cp], capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    out = os.path.join(WORK, 'keys009-out.json')
    rc, msg = runner(cp, out)
    rows = ((read_json(out)['cases'][0].get('rows') or {}) if rc == 0 and os.path.exists(out) else {})
    check('009 runner: cases file with every phase 009 key -> check-cases OK, runner exit 0, null-valued table counted',
          (r.returncode, rc, 'AccountDB.CGameUser' in rows), (0, 0, True), msg)
    if os.path.exists(out):
        tmp = read_json(out).get('tmp_dir')
        if tmp and 'cmpdll-' in os.path.basename(tmp):
            shutil.rmtree(tmp, ignore_errors=True)
    # run.sh argument errors (all before the lock)
    bash = shutil.which('bash') or r'C:\Program Files\Git\bin\bash.exe'
    pilot = os.path.join(HERE, 'cases', 'pilot.json').replace('\\', '/')
    for args, name in ((['--a', 'bogus', '--b', 'rebuilt'], 'unknown side'),
                       (['pilot', '--a', 'original', '--b', 'rebuilt'], 'mode and --a / --b together'),
                       (['--a', 'baseline-006'], '--a without --b'), (['--a'], '--a without a value')):
        r = subprocess.run([bash, os.path.join(HERE, 'run.sh'), pilot] + args, capture_output=True, text=True,
                           errors='replace', timeout=120)
        check('009 run.sh refuses: %s' % name, r.returncode, 2, (r.stdout.strip().splitlines() or [''])[0][:100])
    st = subprocess.run(['sc.exe', 'query', 'MSSQL$SQLEXPRESS2019'], capture_output=True, text=True).stdout
    lock = os.path.join(ROOT, 'build', 'compare-dll', 'run.lock')
    if 'STOPPED' not in st or os.path.exists(lock):
        check('009 run.sh baseline test needs the instance STOPPED and no run.lock: skipped', None, True)
        return
    cp = os.path.join(WORK, 'negtest-baseline.json')
    write_json(cp, {'config': {'server_name': 'CmpServer'}, 'cases': [
        {'id': 'gp', 'dll': 'Database', 'export': 'GetGPCode',
         'args': [{'type': 'str', 'value': 'PTP-RUD001'}, {'type': 'out', 'size': 8}]},
        {'id': 'ticket', 'dll': 'Clan', 'export': 'GetTicket', 'ignore': ['return'],
         'reasons': {'ignore': 'test: random ticket number'}}]})
    base_dir = os.path.join(ROOT, 'build', 'compare-dll')
    r = subprocess.run([bash, os.path.join(HERE, 'run.sh'), cp.replace('\\', '/'), '--a', 'baseline-006', '--b',
                        'rebuilt', '--no-db'], capture_output=True, text=True, errors='replace', timeout=600)
    runs = [x for x in os.listdir(base_dir) if x.startswith('negtest-baseline-baseline-006-vs-rebuilt-nodb-')]
    rep = read_json(os.path.join(base_dir, runs[-1], 'report.json')) if runs else {}
    sides = rep.get('sides') or {}
    want = {}
    for lab, folder in (('baseline-006', 'dll-006'), ('rebuilt', 'dll')):
        want[lab] = {k: hashlib.sha256(open(os.path.join(ROOT, 'build', folder, k, k + '.dll'), 'rb').read()).hexdigest()
                     for k in ('Database', 'Clan')}
    got = {(sides.get(s) or {}).get('label'): {k: v['sha256'] for k, v in (sides.get(s) or {}).get('dlls', {}).items()}
           for s in ('A', 'B')}
    a_json = read_json(os.path.join(base_dir, runs[-1], 'A', 'Database.json')) if runs else {}
    check('009 run.sh --a baseline-006 --b rebuilt --no-db: exit 0, folder name, labels, SHA-256 of build/dll-006 and '
          'build/dll, baseline config measured through its PDB',
          (r.returncode, len(runs), got == want, rep.get('pair'), a_json.get('side'),
           'PDB' in (a_json.get('config_source') or ''), 'side A: baseline-006' in r.stdout),
          (0, 1, True, 'baseline-006-rebuilt', 'rebuilt', True, True), (r.stdout.strip().splitlines() or [''])[-1][:120])
    if runs:
        run_dir = os.path.join(base_dir, runs[-1])
        for s in ('A', 'B'):
            j = read_json(os.path.join(run_dir, s, 'cases.json'))
            j['cases'][0]['expect_diff'] = {'fields': ['sql'], 'fix': '009-T2', 'reason': 'test: no capture here',
                                            'pairs': ['baseline-006-rebuilt']}
            j['cases'][0]['per_side'] = {'rebuilt': {'expect_sql_contains': r"select GPCode from"}}
            write_json(os.path.join(run_dir, s, 'cases.json'), j)
        rc, msg = compare(os.path.join(run_dir, 'A'), os.path.join(run_dir, 'B'))
        check('009 expect_diff sql on a run without a capture -> DIFF (not seen), never a free pass',
              (rc, 'expected difference not seen' in msg), (1, True), msg)
    for x in runs:
        shutil.rmtree(os.path.join(base_dir, x), ignore_errors=True)


def expect_case(name, want, a, b, cid, sub=None, status=None, env=None):
    """compare.py exit code, and for a verdict (0 / 1) the case's status and / or a substring of its "where" and
    expectation failures in report.json."""
    rc, msg = compare(a, b, env=env)
    r = case_of(a, cid) if rc in (0, 1) else {}
    text = ' | '.join([str(r.get('where'))] + [str(x) for x in (r.get('expect_fail_a') or []) + (r.get('expect_fail_b') or [])])
    got = (rc, (sub in text) if sub else None, r.get('status') if status else None)
    check(name, got, (want, True if sub else None, status), (text if sub and sub not in text else msg)[:150])


def review_b2fffb9_tests(base):
    """Review of b2fffb9: false passes of the phase 009 comparison. "(old: X)" says what the b2fffb9 tooling gave
    (run `<run dir> --tools DIR --group 009` against those files to see it); "(old: refused)" = the old tooling
    exited 2 on a key it did not know."""
    def run(name, cid, fa=None, fb=None, spec=None, la='original', lb='rebuilt', paths='real'):
        a, b = pair(base, name, cid, fa, fb, spec=spec)
        label_sides(a, b, la, lb, paths=paths)
        return a, b

    def all_of(*fns):
        return lambda c: [f(c) for f in fns]

    def ed(fields, pairs=('original-rebuilt',)):
        return set_spec(expect_diff={'fields': list(fields), 'fix': '009-R1', 'pairs': list(pairs),
                                     'reason': 'test: intended difference of the fix'})

    def ps(**sides):
        return set_spec(per_side={k.replace('_', '-'): v for k, v in sides.items()})

    def ret(v):
        return lambda c: c.update(ret=v)

    def exc(code):
        return lambda c: c.update(exception=code, ret=None)

    def logline(text):
        return lambda c: c.update(log=[{'file': 'neg.log', 'lines': [text]}])

    def inject(e):
        if e.get('text'):
            e['text'] = e['text'].replace("'cmpok'", "'cmp''ok'")

    def sql_text(side_dir, cid, text):
        edit_sql(side_dir, cid, lambda e: e.update(text=text) if e.get('text') else None)

    gp_line = 'GetGPCode test line of the fix'
    contains_fixed = CT_FULL

    # Finding 1: expect_sql_absent on an empty capture, and a literal hidden by the normalisation (mask)
    a, b = run('y1a', 'getgpcode', spec=ps(b={'expect_sql_absent': r"select GPCode from"}))
    expect_case('review b2fffb9 1: expect_sql_absent on a side without any SQL event -> DIFF (old: MATCH)', 1, a, b,
                'getgpcode', sub='no completed SQL event')
    mask = [{'field': 'sql', 'regex': r"values\('([^']*)','CmpChar", 'reason': 'test: masks the user id'}]
    a, b = run('y1b', 'clan-ticket', spec=set_spec(mask=mask, per_side={'b': {'expect_sql_absent': r"values\('cmpok','Cmp"}}))
    expect_case('review b2fffb9 1: expect_sql_absent literal hidden by a mask, present in the raw text -> DIFF '
                '(old: MATCH)', 1, a, b, 'clan-ticket', sub="expect_sql_absent \"values\\\\('cmpok','Cmp\": found")
    a, b = run('y1c', 'clan-ticket', spec=ps(b={'expect_sql_absent': r"values\('cmp''ok',"}))
    expect_case('review b2fffb9 1: expect_sql_absent, really absent, side with SQL -> MATCH', 0, a, b, 'clan-ticket',
                status='MATCH')

    # Finding 2: expect_diff without an absolute assertion on the fixed side
    for name, cid, fb, fields, side_spec in (
            ('return, no per_side', 'getgpcode', ret(7), ['return'], None),
            ('return, asserted on the original side only', 'getgpcode', ret(7), ['return'],
             {'original': {'expect_return': 0}}),
            ('log, fixed side asserts only the return', 'getgpcode', logline(gp_line), ['log'],
             {'rebuilt': {'expect_return': 0}}),
            ('exception (A 0xC0000005, B 0xC00000FD), no expect_exception', 'getgpcode', exc('0xC00000FD'),
             ['exception'], None)):
        fa = exc('0xC0000005') if 'exception' in fields else None
        spec = all_of(ed(fields), set_spec(per_side=side_spec)) if side_spec else ed(fields)
        a, b = run('y2', cid, fa=fa, fb=fb, spec=spec)
        expect_msg('review b2fffb9 2: expect_diff %s -> tool error (old: EXPECTED-DIFF)' % name, 2,
                   'has no absolute assertion on it', a, b)
    a, b = run('y2s', 'clan-ticket', spec=all_of(ed(['sql']), ps(rebuilt={'expect_return': 1})))
    edit_sql(b, 'clan-ticket', inject)
    expect_msg('review b2fffb9 2: expect_diff sql, fixed side asserts only the return -> tool error (old: EXPECTED-DIFF)',
               2, "field 'sql'", a, b)
    a, b = run('y2x', 'getgpcode', fa=exc('0xC0000005'), fb=exc('0xC00000FD'),
               spec=all_of(ed(['exception']), ps(rebuilt={'expect_exception': None})))
    expect_case('review b2fffb9 2: A 0xC0000005 vs B 0xC00000FD, expect_diff exception, fixed side expect_exception '
                'null -> DIFF (old: refused)', 1, a, b, 'getgpcode', sub='exception 0xC00000FD, expected none')
    a, b = run('y2y', 'getgpcode', fa=exc('0xC0000005'),
               spec=all_of(ed(['exception', 'return']), ps(rebuilt={'expect_exception': None, 'expect_return': 0})))
    expect_case('review b2fffb9 2: A 0xC0000005, B no exception and return 0, both asserted -> EXPECTED-DIFF '
                '(old: refused)', 0, a, b, 'getgpcode', status='EXPECTED-DIFF')
    a, b = run('y2z', 'getgpcode', fa=exc('0xC0000005'), fb=lambda c: (exc('0xC0000005')(c), logline(gp_line)(c)),
               spec=all_of(ed(['log']), ps(rebuilt={'expect_log': gp_line})))
    expect_case('review b2fffb9 2: exception not listed, fixed side has an exception (same on both sides) -> DIFF '
                '(old: EXPECTED-DIFF)', 1, a, b, 'getgpcode', sub='has exception 0xC0000005 and "exception" is not')

    # Finding 2: expect_sql_literal (clan-ticket's first argument made "cmp'ok" in the cases file)
    quoted = lambda c: c['args'][0].update(value="cmp'ok")   # noqa: E731
    a, b = run('y2l1', 'clan-ticket', spec=all_of(quoted, ed(['sql']), ps(rebuilt={
        'expect_sql_literal': [{'arg': 0}], 'expect_sql_contains': [CT_FULL],
        'expect_sql_absent': [r"values\('cmpok','CmpChar'"]})))
    edit_sql(b, 'clan-ticket', inject)
    expect_case('review b2fffb9 2: expect_sql_literal, rebuilt sends the escaped literal \'cmp\'\'ok\', expect_diff '
                'sql -> EXPECTED-DIFF (old: refused)', 0, a, b, 'clan-ticket', status='EXPECTED-DIFF')
    a, b = run('y2l2', 'clan-ticket', spec=all_of(quoted, ps(b={'expect_sql_literal': [{'arg': 0}]})))
    expect_case('review b2fffb9 2: expect_sql_literal, escaped literal missing -> DIFF (old: refused)', 1, a, b,
                'clan-ticket', sub="expect_sql_literal arg 0")
    raw_ins = "INSERT INTO CT (userid, ChName, IP, ServerName, SNo) values('%s','CmpChar','127.0.0.1','CmpServer','1')"
    for name, text, part, want in (
            ('the unescaped literal sent instead', raw_ins % "cmp'ok", False, 1),
            ('the unescaped literal sent instead ("part")', raw_ins % "cmp'ok", True, 1),
            ('wrapped in sp_cursoropen, escaped', "declare @p1 int\nset @p1=0\nexec sp_cursoropen @p1 output,N'select a "
             "from CT where userid=''cmp''''ok'' and n=1',@p3 output", False, 0),
            ('wrapped in sp_cursoropen, unescaped (the wrapper doubles it once)', "declare @p1 int\nset @p1=0\nexec "
             "sp_cursoropen @p1 output,N'select a from CT where userid=''cmp''ok'' and n=1',@p3 output", False, 1),
            ('wrapped in sp_cursoropen, unescaped, "part"', "declare @p1 int\nset @p1=0\nexec sp_cursoropen @p1 output,"
             "N'select a from CT where userid=''cmp''ok'' and n=1',@p3 output", True, 1)):
        item = dict({'arg': 0}, **({'part': True} if part else {}))
        a, b = run('y2l3', 'clan-ticket', spec=all_of(quoted, ps(b={'expect_sql_literal': [item]})))
        for s in (a, b):   # same text on both sides: only the literal check decides
            sql_text(s, 'clan-ticket', text)
        if want:
            expect_case('review b2fffb9 2: expect_sql_literal, %s -> DIFF (old: refused)' % name, 1, a, b, 'clan-ticket',
                        sub='expect_sql_literal arg 0')
        else:
            expect_case('review b2fffb9 2: expect_sql_literal, %s -> MATCH (old: refused)' % name, 0, a, b, 'clan-ticket',
                        status='MATCH')
    a, b = run('y2l4', 'clan-ticket', spec=ps(b={'expect_sql_literal': [{'arg': 1}]}))
    expect_msg('review b2fffb9 2: expect_sql_literal on an argument without a quote -> tool error', 2, 'has no quote', a, b)
    a, b = run('y2l5', 'clan-ticket', spec=ps(b={'expect_sql_literal': [{'arg': 3}]}))
    expect_msg('review b2fffb9 2: expect_sql_literal on an int argument -> tool error', 2, 'not a "str" argument', a, b)
    a, b = run('y2l6', 'clan-ticket', spec=ps(b={'expect_sql_literal': [
        {'arg': 1, 'plain': True, 'reason': 'test: the character name has no quote'}]}))
    expect_case('review b2fffb9 2: expect_sql_literal "plain" with a reason, literal present -> MATCH (old: refused)', 0,
                a, b, 'clan-ticket', status='MATCH')

    # Finding 3: the run-level row excuse from declared numbers only
    ct = {'ClanDB.CT': None}

    def rows(before, after):
        return lambda c: c.update(rows={'ClanDB.CT': {'table': 'ClanDB.dbo.CT', 'before': before, 'after': after}})

    def after_ct(side_dir, n):
        p = os.path.join(side_dir, 'rows-after.json')
        j = read_json(p)
        j['ClanDB']['dbo.CT'] = n
        write_json(p, j)
    for name, side_spec in (('no per_side numbers', None),
                            ('a number on the fixed side only', {'rebuilt': {'expect_rows': {'ClanDB.CT': 0}}})):
        spec = all_of(set_spec(expect_rows=ct), ed(['rows']), set_spec(per_side=side_spec))
        a, b = run('y3', 'clan-ticket', fa=rows(10, 11), fb=rows(10, 10), spec=spec)
        after_ct(b, 10)
        expect_msg('review b2fffb9 3: expect_diff rows, %s -> tool error (old: EXPECTED-DIFF, row DIFF excused from the '
                   'observed change)' % name, 2, 'declares no expect_rows number', a, b)

    # Finding 4: a null expect_rows key asserted only for a label not in this run
    mp = set_spec(main_path=True, expect_return=1, expect_rows=ct)
    a, b = run('y4a', 'clan-ticket', spec=all_of(mp, ps(baseline_006={'expect_rows': {'ClanDB.CT': 1}})))
    expect_case('review b2fffb9 4: main path, null expect_rows key asserted only for baseline-006 (not in this run) -> '
                'DIFF (old: MATCH, main path passed)', 1, a, b, 'clan-ticket', sub='no per_side set for side a (original)')
    a, b = run('y4b', 'clan-ticket', fa=rows(10, 11), fb=rows(10, 11),
               spec=all_of(mp, ps(a={'expect_rows': {'ClanDB.CT': 1}}, rebuilt={'expect_rows': {'ClanDB.CT': 1}})))
    rc, msg = compare(a, b)
    check('review b2fffb9 4: main path, null key asserted for both sides of this run -> MATCH, main path passed',
          (rc, case_of(a, 'clan-ticket').get('main_path_ok')), (0, True), msg)

    # Finding 5: SQL errors on the fixed side of an EXPECTED-DIFF case
    err = {'event': 'error_reported', 'db': 'ClanDB', 'error_number': 102, 'severity': 15,
           'message': "Incorrect syntax near 'ok'."}

    def with_error(side_dir):
        p = os.path.join(side_dir, 'sql.json')
        j = read_json(p)
        j['cases']['clan-ticket'].insert(0, dict(err))
        write_json(p, j)
    why = {'expect_errors': 'test: the fixed statement still raises 102'}
    for name, extra, want, sub in (
            ('no expect_errors', {}, 1, 'outside its per_side expect_errors'),
            ('only a top-level expect_errors (covers the original, never the fix)',
             {'expect_errors': [102], 'reasons': why}, 1, 'outside its per_side expect_errors'),
            ('per_side expect_errors [102] on the fixed side', {'reasons': why, 'fixed_errors': [102]}, 0, None)):
        fixed = {'expect_sql_contains': contains_fixed,
                 'expect_sql_absent': [r"values\('cmpok','CmpChar'"]}   # third review: the old statement, declared
        if 'fixed_errors' in extra:
            fixed['expect_errors'] = extra.pop('fixed_errors')
        a, b = run('y5', 'clan-ticket', spec=all_of(ed(['sql']), set_spec(per_side={'rebuilt': fixed}, **extra)))
        edit_sql(b, 'clan-ticket', inject)
        with_error(b)
        if want:
            expect_case('review b2fffb9 5: EXPECTED-DIFF, fixed side has SQL error 102, %s -> DIFF (old: EXPECTED-DIFF)'
                        % name, want, a, b, 'clan-ticket', sub=sub)
        else:
            expect_case('review b2fffb9 5: EXPECTED-DIFF, fixed side has SQL error 102, %s -> EXPECTED-DIFF (old: '
                        'refused)' % name, 0, a, b, 'clan-ticket', status='EXPECTED-DIFF')

    # Finding 6: side.json paths must be the label's build; the test override is explicit and recorded
    a, b = run('y6a', 'getgpcode')
    j = read_json(os.path.join(b, 'side.json'))
    j['dlls']['Database']['path'] = 'build/dll-006/Database/Database.dll'
    write_json(os.path.join(b, 'side.json'), j)
    expect_msg('review b2fffb9 6: side.json label rebuilt with the build/dll-006 path -> tool error (old: MATCH)', 2,
               'is not the rebuilt build', a, b)
    a, b = run('y6b', 'getgpcode', paths='negtest')
    expect_msg('review b2fffb9 6: side.json negtest paths without the test override -> tool error (old: MATCH)', 2,
               'is not the original build', a, b)
    a, b = run('y6c', 'getgpcode', paths='negtest')
    rc, msg = compare(a, b, env={'CMPDLL_TEST_SIDE_PATHS': '1'})
    txt = open(os.path.join(os.path.dirname(a), 'report.txt'), encoding='utf-8').read()
    check('review b2fffb9 6: negtest paths with CMPDLL_TEST_SIDE_PATHS=1 -> MATCH, recorded in report.json / .txt',
          (rc, report_of(a).get('side_path_override'), 'side paths: test override' in txt), (0, True, True), msg)

    # Finding 8: timeout and runner death stay DIFF with an active expect_diff
    r7 = all_of(ed(['return']), ps(rebuilt={'expect_return': 7}))
    a, b = run('y8a', 'getgpcode', fb=lambda c: (c.update(timeout=5), c.pop('ret', None)), spec=r7)
    expect_case('review b2fffb9 8: expect_diff return, side B timed out -> DIFF', 1, a, b, 'getgpcode', sub='timeout')
    a, b = run('y8b', 'getgpcode', fb=ret(7), spec=r7)
    ids = [c['id'] for c in read_json(os.path.join(b, 'Database.json'))['cases']]
    die_side(b, ids.index('getgpcode'))
    expect_case('review b2fffb9 8: expect_diff return, side B runner died during the case -> DIFF', 1, a, b, 'getgpcode',
                sub='runner process ended')


def gaps_g1_g2_tests(base):
    """009 Step 2, tool gaps G1 / G2: absence on the fixed side, proven against the other side of the active pair.
    "(old: refused)" = the 3cd909c tooling exited 2 on the unknown per_side key (run `<run dir> --tools DIR --group
    009` against it to see the FAIL lines)."""
    def run(name, cid, fa=None, fb=None, spec=None, la='original', lb='rebuilt'):
        a, b = pair(base, name, cid, fa, fb, spec=spec)
        label_sides(a, b, la, lb)
        return a, b

    def all_of(*fns):
        return lambda c: [f(c) for f in fns]

    def ed(fields, pairs=('original-rebuilt',)):
        return set_spec(expect_diff={'fields': list(fields), 'fix': '009-G1', 'pairs': list(pairs),
                                     'reason': 'test: the fix drops the error line'})

    def ps(**sides):
        return set_spec(per_side={k.replace('_', '-'): v for k, v in sides.items()})

    def lines(*texts):
        return lambda c: c.update(log=[{'file': 'neg.log', 'lines': list(texts)}])

    old = "123456|DB Error Incorrect syntax near 'q'. select GPCode from T where userid='cmp'q'"
    gone = r"userid='cmp'q'"
    other = '123456|GetGPCode another line of the fixed side'

    # G1: expect_log_absent
    a, b = run('g1a', 'getgpcode', fa=lines(old), spec=all_of(ed(['log']), ps(rebuilt={'expect_log_absent': [gone]})))
    expect_case('G1: line on the original, gone on the rebuilt, expect_log_absent as the fixed-side log assertion -> '
                'EXPECTED-DIFF (old: refused)', 0, a, b, 'getgpcode', status='EXPECTED-DIFF')
    a, b = run('g1b', 'getgpcode', fa=lines(old), fb=lines(old, other),
               spec=all_of(ed(['log']), ps(rebuilt={'expect_log_absent': [gone]})))
    expect_case('G1: the absent line is still on the fixed side (plus another line) -> DIFF (old: refused)', 1, a, b,
                'getgpcode', sub='expect_log_absent "userid=\'cmp\'q\'": found')
    a, b = run('g1c', 'getgpcode', fa=lines("123456|DB Error Incorrect syntax near 'x'. other text"),
               spec=all_of(ed(['log']), ps(rebuilt={'expect_log_absent': [gone]})))
    expect_case('G1: the absent line was never on the other side (vacuous absence) -> DIFF (old: refused)', 1, a, b,
                'getgpcode', sub='absent line never present on the other side')
    a, b = run('g1d', 'getgpcode', fa=lines(old), fb=lines(other),
               spec=all_of(ed(['log']), ps(rebuilt={'expect_log_absent': [gone, r"never written by anyone"]})))
    expect_case('G1: second regex of the list matches nothing on the other side -> DIFF (old: refused)', 1, a, b,
                'getgpcode', sub="'never written by anyone': absent line never present on the other side")
    mask = [{'field': 'log', 'regex': r"userid='(cmp'q)' and", 'reason': 'test: masks the user id'}]
    a, b = run('g1e', 'getgpcode', fa=lines(old),
               fb=lines("123457|GetGPCode select GPCode from T where userid='cmp'q' and n=1"),
               spec=all_of(set_spec(mask=mask), ed(['log']), ps(rebuilt={'expect_log_absent': [gone]})))
    expect_case('G1: absent literal hidden by a log mask, present in the raw line -> DIFF (old: refused)', 1, a, b,
                'getgpcode', sub='expect_log_absent "userid=\'cmp\'q\'": found')
    def in_window(text, extra=()):
        # a time prefix inside the case's window (compare.py turns only such a prefix into "<HHMMSS>|")
        return lambda c: c.update(log=[{'file': 'neg.log', 'lines': [time.strftime('%H%M%S', time.localtime(
            c['t_start'])) + '|' + text] + list(extra)}])
    a, b = run('g1f', 'getgpcode', fa=in_window('GetGPCode error line'), fb=in_window('GetGPCode error line', [other]),
               spec=all_of(ed(['log']), ps(rebuilt={'expect_log_absent': [r'<HHMMSS>\|GetGPCode error line']})))
    expect_case('G1: absent regex found in the normalised line only (time prefix) -> DIFF (old: refused)', 1, a, b,
                'getgpcode', sub='found in <HHMMSS>|GetGPCode error line')
    inactive = all_of(ed(['log'], pairs=('baseline-006-rebuilt',)), ps(rebuilt={'expect_log_absent': [gone]}))
    a, b = run('g1g', 'getgpcode', fa=lines(old), spec=inactive)
    expect_case('G1: set applies (rebuilt) but the pair original-rebuilt is not declared: no absence check, the log is '
                'compared -> DIFF (old: refused)', 1, a, b, 'getgpcode', sub='log line')
    a, b = run('g1h', 'getgpcode', fa=lines(old), fb=lines(old), spec=inactive)
    expect_case('G1: same, the line on both sides: expect_log_absent not evaluated outside an active pair -> MATCH '
                '(old: refused)', 0, a, b, 'getgpcode', status='MATCH')
    for name, spec, sub in (
            ('without expect_diff', ps(rebuilt={'expect_log_absent': [gone]}), 'only in a case with "expect_diff"'),
            ('on a side in none of the pairs', all_of(ed(['log']), ps(baseline_006={'expect_log_absent': [gone]},
                                                                      rebuilt={'expect_log_absent': [gone]})),
             'in none of the expect_diff pairs'),
            ('too wide (a 3-character literal)', all_of(ed(['log']), ps(rebuilt={'expect_log_absent': [r"(?:a|b).{0,40}cmp"]})),
             'too wide'),
            ('too wide (matches a probe line)', all_of(ed(['log']), ps(rebuilt={'expect_log_absent': [r"DB Error\. x"]})),
             'too wide'),
            ('not a list', all_of(ed(['log']), ps(rebuilt={'expect_log_absent': gone})), 'non-empty list'),
            ('empty list', all_of(ed(['log']), ps(rebuilt={'expect_log_absent': []})), 'non-empty list')):
        a, b = run('g1r', 'getgpcode', fa=lines(old), spec=spec)
        expect_msg('G1: expect_log_absent %s -> tool error' % name, 2, sub, a, b)

    # Log rule: with "log" listed, the fixed side's log = the other side's minus the lines expect_log_absent finds,
    # plus lines its expect_log regexes match (an empty line directly after an added line allowed), order kept.
    # "(pre: X)" = the uncommitted tooling before this rule.
    entry = '123456|GetGPCode entry line PTP-RUD001'
    new1, new2 = '123456|GetGPCode new line one of the fix', '123456|GetGPCode new line two of the fix'
    rx1, rx2 = r'<HHMMSS>\|GetGPCode new line one of the fix', r'<HHMMSS>\|GetGPCode new line two of the fix'

    def rule(log=None):
        reb = {'expect_log_absent': [gone]}
        if log is not None:
            reb['expect_log'] = log
        return all_of(ed(['log']), ps(rebuilt=reb))

    def in_win(*texts):
        # every line given a time prefix inside the case's window ("<HHMMSS>|" after normalisation)
        return lambda c: c.update(log=[{'file': 'neg.log', 'lines': [
            (time.strftime('%H%M%S', time.localtime(c['t_start'])) + t[6:]) if t[:6].isdigit() else t for t in texts]}])
    a, b = run('g3a', 'getgpcode', fa=in_win(entry, old), fb=in_win(entry, new1), spec=rule(rx1))
    expect_case('log rule: entry line kept, the error line removed (absent), one new line (expect_log) -> EXPECTED-DIFF',
                0, a, b, 'getgpcode', status='EXPECTED-DIFF')
    a, b = run('g3b', 'getgpcode', fa=in_win(entry, old), fb=in_win(entry, other), spec=rule())
    expect_case('log rule: an extra unrelated line on the fixed side -> DIFF (pre: EXPECTED-DIFF)', 1, a, b, 'getgpcode',
                sub='unexpected log change on the fixed side')
    a, b = run('g3c', 'getgpcode', fa=in_win(entry, old), fb=in_win(), spec=rule())
    expect_case('log rule: a line removed that no expect_log_absent regex finds (the entry line) -> DIFF (pre: '
                'EXPECTED-DIFF)', 1, a, b, 'getgpcode', sub='a line of the other side is missing')
    a, b = run('g3d', 'getgpcode', fa=in_win(entry, old, '123456|GetGPCode exit line'),
               fb=in_win('123456|GetGPCode exit line', entry), spec=rule())
    expect_case('log rule: kept lines in another order -> DIFF (pre: EXPECTED-DIFF)', 1, a, b, 'getgpcode',
                sub='unexpected log change on the fixed side')
    a, b = run('g3e', 'getgpcode', fa=in_win(entry, old), fb=in_win(entry, new1, ''), spec=rule(rx1))
    expect_case('log rule: an empty line directly after the added line (DefaultLogPrint) -> EXPECTED-DIFF', 0, a, b,
                'getgpcode', status='EXPECTED-DIFF')
    a, b = run('g3f', 'getgpcode', fa=in_win(entry, old), fb=in_win('', entry, new1), spec=rule(rx1))
    expect_case('log rule: an empty line not after an added line -> DIFF (pre: EXPECTED-DIFF)', 1, a, b, 'getgpcode',
                sub='unexpected log change on the fixed side')
    a, b = run('g3g', 'getgpcode', fa=in_win(entry, old), fb=in_win(entry, new1, new2), spec=rule([rx1, rx2]))
    expect_case('log rule: two new lines, expect_log as a list -> EXPECTED-DIFF (old: refused)', 0, a, b, 'getgpcode',
                status='EXPECTED-DIFF')
    a, b = run('g3h', 'getgpcode', fa=in_win(entry, old), fb=in_win(entry, new1, new2), spec=rule(rx1))
    expect_case('log rule: two new lines, only one in expect_log -> DIFF (pre: EXPECTED-DIFF)', 1, a, b, 'getgpcode',
                sub='unexpected log change on the fixed side')
    a, b = run('g3i', 'getgpcode', fa=in_win(entry, old), fb=in_win(entry, new1), spec=rule([rx1, rx2]))
    expect_case('log rule: expect_log list, one regex matches no line -> DIFF (old: refused)', 1, a, b, 'getgpcode',
                sub='expect_log %r: no log line matches' % rx2)
    a, b = run('g3j', 'getgpcode', spec=rule([]))
    expect_msg('log rule: expect_log empty list -> tool error (old: refused for another reason)', 2,
               'must be a regex or a non-empty list', a, b)

    # G2: expect_http_none (getgpcode given an "http" mode; the http records are written into the runner output)
    call = {'fn': 'HttpSendRequestA', 'headers': None, 'optional_len': 0, 'action': 'test'}
    req = {'kind': '200', 'request_line': 'GET /Sod/Sod.asp?sno=6 HTTP/1.1', 'headers': [], 'body_len': 0}

    def http(calls, wire, stub=True):
        return lambda c: c.update(http={'mode': '200', 'stub': stub, 'calls': list(calls), 'wire': list(wire)})

    def stub_log(a, n):
        with open(os.path.join(os.path.dirname(a), 'http-stub-requests.jsonl'), 'w', encoding='utf-8') as f:
            f.write('{"request_line": "test"}\n' * n)
    want_http = r'GET /Sod/Sod\.asp\?sno=6 HTTP/1\.1'
    g2 = all_of(set_spec(http='200'), ed(['http'], pairs=('original-rebuilt', 'baseline-006-rebuilt')),
                ps(original={'expect_http_none': True}, baseline_006={'expect_http_none': True},
                   rebuilt={'expect_http': want_http}))
    # third review: the fixed side's calls are declared when the other side makes none
    g2_calls = all_of(g2, ps(original={'expect_http_none': True}, baseline_006={'expect_http_none': True},
                             rebuilt={'expect_http': want_http, 'expect_http_calls': declared(SOD_CALLS)}))
    a, b = run('g2a', 'getgpcode', fa=http([], []), fb=http(SOD_CALLS, [req]), spec=g2_calls)
    stub_log(a, 1)
    expect_case('G2: no call on the original, request at the stub on the rebuilt, expect_http_none + expect_http -> '
                'EXPECTED-DIFF (old: refused)', 0, a, b, 'getgpcode', status='EXPECTED-DIFF')
    a, b = run('g2b', 'getgpcode', fa=http([call], []), fb=http([call], [req]), spec=g2)
    stub_log(a, 1)
    expect_case('G2: the original side made a call (expect_http_none) -> DIFF (old: refused)', 1, a, b, 'getgpcode',
                sub='expect_http_none: 1 HTTP call(s)')
    a, b = run('g2c', 'getgpcode', fa=http([], []), fb=http([call], []), spec=g2)
    stub_log(a, 0)
    expect_case('G2: no request of the other side reached the stub (vacuous absence) -> DIFF (old: refused)', 1, a, b,
                'getgpcode', sub='absent request never present on the other side')
    a, b = run('g2d', 'getgpcode', fa=http([], []), fb=http(SOD_CALLS, [req]), spec=g2_calls, la='baseline-006',
               lb='rebuilt')
    stub_log(a, 1)
    expect_case('G2: same declaration, pair baseline-006-rebuilt -> EXPECTED-DIFF (old: refused)', 0, a, b, 'getgpcode',
                status='EXPECTED-DIFF')
    # outside an active pair (original vs baseline-006, both sides expect_http_none): only the own part applies
    a, b = run('g2e', 'getgpcode', fa=http([], []), fb=http([], []), spec=g2, la='original', lb='baseline-006')
    stub_log(a, 0)
    expect_case('G2: undeclared pair, no call on either side, both expect_http_none: the stub check is replaced -> '
                'MATCH (old: refused)', 0, a, b, 'getgpcode', status='MATCH')
    a, b = run('g2f', 'getgpcode', fa=http([], []), fb=http([call], []), spec=g2, la='original', lb='baseline-006')
    stub_log(a, 0)
    expect_case('G2: undeclared pair, a call on the baseline-006 side (expect_http_none) -> DIFF (old: refused)', 1, a,
                b, 'getgpcode', sub='per_side baseline-006: expect_http_none: 1 HTTP call(s)')
    a, b = run('g2g', 'getgpcode', fa=http([], []), fb=http([], []), spec=g2)
    stub_log(a, 0)
    expect_case('G2: the rebuilt side (no expect_http_none) without a request keeps the stub check -> DIFF (old: '
                'refused)', 1, a, b, 'getgpcode', sub='http 200 expected, but no request reached the stub')
    for name, spec, sub in (
            ('in a case without an "http" mode', all_of(ed(['http']), ps(original={'expect_http_none': True},
                                                                         rebuilt={'expect_http_none': True})),
             'needs an "http" mode'),
            ('false', all_of(set_spec(http='200'), ed(['http']), ps(original={'expect_http_none': False},
                                                                    rebuilt={'expect_http': want_http})),
             'must be true'),
            ('without expect_diff', all_of(set_spec(http='200'), ps(original={'expect_http_none': True})),
             'only in a case with "expect_diff"')):
        a, b = run('g2r', 'getgpcode', spec=spec)
        expect_msg('G2: expect_http_none %s -> tool error' % name, 2, sub, a, b)


def review_d72db58_tests(base):
    """Review of d72db58 (false passes of the 009 Step 2 rules). "(old: X)" = the 9bebb98 tooling."""
    def run(name, cid, fa=None, fb=None, spec=None, la='original', lb='rebuilt'):
        a, b = pair(base, name, cid, fa, fb, spec=spec)
        label_sides(a, b, la, lb)
        return a, b

    def all_of(*fns):
        return lambda c: [f(c) for f in fns]

    def ed(fields, pairs=('original-rebuilt',)):
        return set_spec(expect_diff={'fields': list(fields), 'fix': '009-RV', 'pairs': list(pairs),
                                     'reason': 'test: the fix changes this field'})

    def ps(**sides):
        return set_spec(per_side={k.replace('_', '-'): v for k, v in sides.items()})

    def logs(*files):
        # files: (name, [lines]); a line starting with 6 digits gets a time prefix inside the case's window
        def f(c):
            hh = time.strftime('%H%M%S', time.localtime(c['t_start']))
            c['log'] = [{'file': n, 'lines': [(hh + t[6:]) if t[:6].isdigit() else t for t in ls]} for n, ls in files]
        return f

    def one(*lines):
        return logs(('neg.log', list(lines)))

    old = "123456|DB Error Incorrect syntax near 'q'. select GPCode from T where userid='cmp'q'"
    old2 = "123456|cmp'q|1|select GPCode from T where userid='cmp'q'"
    gone, gone2 = r"Incorrect syntax near 'q'\..*userid='cmp'q'", r"userid='cmp'q'"
    entry = '123456|GetGPCode entry line PTP-RUD001'
    new1, new2 = '123456|GetGPCode new line one of the fix', '123456|GetGPCode new line two of the fix'
    rx1, rx2 = r'<HHMMSS>\|GetGPCode new line one of the fix', r'<HHMMSS>\|GetGPCode new line two of the fix'

    def rule(absent=(gone,), log=None):
        reb = {'expect_log_absent': list(absent)}
        if log is not None:
            reb['expect_log'] = log
        return all_of(ed(['log']), ps(rebuilt=reb))

    # 1: each expect_log entry is exactly one added line, in list order, in its file; never a line of the other side
    a, b = run('r1a', 'getgpcode', fa=one(entry, old), fb=one(entry, new1, new1), spec=rule(log=[rx1]))
    expect_case('review d72db58 1: added line duplicated, one expect_log entry -> DIFF (old: EXPECTED-DIFF)', 1, a, b,
                'getgpcode', sub='neither the next kept line')
    a, b = run('r1b', 'getgpcode', fa=one(entry, old), fb=one(entry, new1, new1), spec=rule(log=[rx1, rx1]))
    expect_case('review d72db58 1: added line twice, the entry repeated -> EXPECTED-DIFF', 0, a, b, 'getgpcode',
                status='EXPECTED-DIFF')
    a, b = run('r1c', 'getgpcode', fa=one(entry, old), fb=one(entry, new2, new1), spec=rule(log=[rx1, rx2]))
    expect_case('review d72db58 1: two added lines out of the list order -> DIFF (old: EXPECTED-DIFF)', 1, a, b,
                'getgpcode', sub='neither the next kept line')
    a, b = run('r1d', 'getgpcode', fa=logs(('neg.log', [entry, old]), ('other.log', ['123456|GetGPCode other file'])),
               fb=logs(('neg.log', [entry]), ('other.log', ['123456|GetGPCode other file', new1])),
               spec=rule(log=[{'file': 'neg.log', 'line': rx1}]))
    expect_case('review d72db58 1: added line in another file than its entry names -> DIFF (old: refused)', 1, a, b,
                'getgpcode', sub='neither the next kept line')
    a, b = run('r1e', 'getgpcode', fa=logs(('neg.log', [entry, old]), ('other.log', ['123456|GetGPCode other file'])),
               fb=logs(('neg.log', [entry, new1]), ('other.log', ['123456|GetGPCode other file'])),
               spec=rule(log=[rx1]))
    expect_case('review d72db58 1: log spans two files, expect_log entry without its file -> DIFF (old: EXPECTED-DIFF)',
                1, a, b, 'getgpcode', sub='must name its file')
    a, b = run('r1f', 'getgpcode', fa=logs(('neg.log', [entry, old]), ('other.log', ['123456|GetGPCode other file'])),
               fb=logs(('neg.log', [entry, new1]), ('other.log', ['123456|GetGPCode other file'])),
               spec=rule(log=[{'file': 'neg.log', 'line': rx1}]))
    expect_case('review d72db58 1: same, the entry names its file -> EXPECTED-DIFF (old: refused)', 0, a, b, 'getgpcode',
                status='EXPECTED-DIFF')
    # review of 4810bd3 (nit): A [K, X], B [K, K, X], the entry matches K and is anchored after K, so the refusal of an
    # entry that matches a line of the other side is the only thing that fails it
    k_line, x_line = '123456|GetGPCode entry line PTP-RUD001', '123456|GetGPCode exit line'
    rx_k = r'<HHMMSS>\|GetGPCode entry line PTP-RUD001'
    a, b = run('r1g', 'getgpcode', fa=one(k_line, x_line), fb=one(k_line, k_line, x_line),
               spec=all_of(ed(['log']), ps(rebuilt={'expect_log': [{'line': rx_k, 'after': rx_k}]})))
    expect_case('review d72db58 1: expect_log entry matches a line of the other side -> DIFF (old: refused)', 1, a,
                b, 'getgpcode', sub='matches a line of the other side')

    # 2: with "http" listed, the fixed side's requests are exactly its expect_http list
    call = {'fn': 'HttpSendRequestA', 'headers': None, 'optional_len': 0, 'action': 'test'}
    req = {'kind': '200', 'request_line': 'GET /Sod/Sod.asp?sno=6 HTTP/1.1', 'headers': [], 'body_len': 0}
    want_http = r'GET /Sod/Sod\.asp\?sno=6 HTTP/1\.1'

    def http(calls, wire):
        return lambda c: c.update(http={'mode': '200', 'stub': True, 'calls': list(calls), 'wire': list(wire)})

    def stub_log(a, n):
        with open(os.path.join(os.path.dirname(a), 'http-stub-requests.jsonl'), 'w', encoding='utf-8') as f:
            f.write('{"request_line": "test"}\n' * n)
    g2 = all_of(set_spec(http='200'), ed(['http']), ps(original={'expect_http_none': True},
                                                       rebuilt={'expect_http': want_http}))
    a, b = run('r2a', 'getgpcode', fa=http([], []), fb=http([call, call], [req, req]), spec=g2)
    stub_log(a, 2)
    expect_case('review d72db58 2: an extra request on the fixed side (two, expect_http lists one) -> DIFF (old: '
                'EXPECTED-DIFF)', 1, a, b, 'getgpcode', sub='unexpected HTTP change on the fixed side')
    a, b = run('r2b', 'getgpcode', fa=http([], []), fb=http(SOD_CALLS + SOD_CALLS, [req, req]),
               spec=all_of(set_spec(http='200'), ed(['http']), ps(original={'expect_http_none': True},
                                                                  rebuilt={'expect_http': [want_http, want_http],
                                                                           'expect_http_calls':
                                                                               declared(SOD_CALLS + SOD_CALLS)})))
    stub_log(a, 2)
    expect_case('review d72db58 2: two requests, expect_http lists both -> EXPECTED-DIFF (old: refused)', 0, a, b,
                'getgpcode', status='EXPECTED-DIFF')
    fixed_none = all_of(set_spec(http='200'), ed(['http']), ps(original={'expect_http': want_http},
                                                               rebuilt={'expect_http_none': True}))
    a, b = run('r2c', 'getgpcode', fa=http([call], [req]), fb=http([], []), spec=fixed_none)
    stub_log(a, 1)
    expect_case('review d72db58 2: fixed side expect_http_none, the fix drops the request -> EXPECTED-DIFF', 0, a, b,
                'getgpcode', status='EXPECTED-DIFF')
    a, b = run('r2d', 'getgpcode', fa=http([call], [req]), fb=http([call], [req, req]), spec=fixed_none)
    stub_log(a, 3)
    expect_case('review d72db58 2: fixed side expect_http_none, the fix still sends -> DIFF', 1, a, b, 'getgpcode',
                sub='expect_http_none: 1 HTTP call(s)')

    # 3: a kept line keeps its GUID format
    a, b = run('r3', 'getgpcode', fa=one('123456|GetGPCode guid <GUID#1:UUUUU> kept', old),
               fb=one('123456|GetGPCode guid <GUID#1:LLLLL> kept'), spec=rule())
    expect_case('review d72db58 3: GUID format of a kept line changes -> DIFF (old: EXPECTED-DIFF)', 1, a, b, 'getgpcode',
                sub='GUID format')

    # 4: each expect_log_absent entry removes exactly one line, in order; no export-name allowance
    a, b = run('r4a', 'getgpcode', fa=one(old, old2), fb=one(), spec=rule(absent=[gone2]))
    expect_case('review d72db58 4: one absent entry, two removed lines -> DIFF (old: EXPECTED-DIFF)', 1, a, b,
                'getgpcode', sub='a line of the other side is missing')
    a, b = run('r4b', 'getgpcode', fa=one(old, old2), fb=one(), spec=rule(absent=[gone, gone2]))
    expect_case('review d72db58 4: one entry per removed line, in order -> EXPECTED-DIFF', 0, a, b, 'getgpcode',
                status='EXPECTED-DIFF')
    a, b = run('r4c', 'getgpcode', fa=one(old, old2), fb=one(), spec=rule(absent=[gone2, gone]))
    expect_case('review d72db58 4: entries in another order than the lines -> DIFF (old: EXPECTED-DIFF)', 1, a, b,
                'getgpcode', sub='removes no line of the other side')
    a, b = run('r4d', 'getgpcode', fa=one('123456|Hello x line'),
               spec=all_of(set_spec(export='Hello'), rule(absent=[r'Hello.lin'])))
    expect_msg('review d72db58 4: absent regex whose only long literal is the export name -> tool error (old: accepted)',
               2, 'is too wide', a, b)

    # 5: one empty line directly after an added line, same file
    a, b = run('r5a', 'getgpcode', fa=one(entry, old), fb=one(entry, new1, '', ''), spec=rule(log=[rx1]))
    expect_case('review d72db58 5: two empty lines after one added line -> DIFF', 1, a, b, 'getgpcode',
                sub='neither the next kept line')
    a, b = run('r5b', 'getgpcode', fa=logs(('neg.log', [entry, old]), ('other.log', [])),
               fb=logs(('neg.log', [entry, new1]), ('other.log', [''])),
               spec=rule(log=[{'file': 'neg.log', 'line': rx1}]))
    expect_case('review d72db58 5: the empty line in another file than the added line -> DIFF (old: refused)', 1, a, b,
                'getgpcode', sub='neither the next kept line')

    # 6: the relative keys need their field in expect_diff fields
    a, b = run('r6a', 'getgpcode', fa=one(old), spec=all_of(ed(['return']), ps(rebuilt={'expect_log_absent': [gone],
                                                                                         'expect_return': 0})))
    expect_msg('review d72db58 6: expect_log_absent without "log" in fields -> tool error (old: accepted)', 2,
               'needs "log" in expect_diff fields', a, b)
    a, b = run('r6b', 'getgpcode', spec=all_of(set_spec(http='200'), ed(['return']),
                                               ps(rebuilt={'expect_http_none': True, 'expect_return': 0})))
    expect_msg('review d72db58 6: fixed-side expect_http_none without "http" in fields -> tool error (old: accepted)', 2,
               'needs "http" in expect_diff fields', a, b)


def review_4810bd3_tests(base):
    """Review of 4810bd3 (weak checks). "(old: X)" = the 4810bd3 tooling."""
    def run(name, cid, fa=None, fb=None, spec=None, la='original', lb='rebuilt'):
        a, b = pair(base, name, cid, fa, fb, spec=spec)
        label_sides(a, b, la, lb)
        return a, b

    def all_of(*fns):
        return lambda c: [f(c) for f in fns]

    def ed(fields, pairs=('original-rebuilt',)):
        return set_spec(expect_diff={'fields': list(fields), 'fix': '009-RW', 'pairs': list(pairs),
                                     'reason': 'test: the fix changes this field'})

    def ps(**sides):
        return set_spec(per_side={k.replace('_', '-'): v for k, v in sides.items()})

    def logs(*files):
        def f(c):
            hh = time.strftime('%H%M%S', time.localtime(c['t_start']))
            c['log'] = [{'file': n, 'lines': [(hh + t[6:]) if t[:6].isdigit() else t for t in ls]} for n, ls in files]
        return f

    def one(*lines):
        return logs(('neg.log', list(lines)))

    k1, k2 = '123456|GetGPCode kept line one', '123456|GetGPCode kept line two'
    x = "123456|DB Error Incorrect syntax near 'q'. select GPCode from T where userid='cmp'q'"
    gone = r"Incorrect syntax near 'q'\..*userid='cmp'q'"
    n = '123456|GetGPCode new line of the fix'
    rx_n, rx_k1 = r'<HHMMSS>\|GetGPCode new line of the fix', r'<HHMMSS>\|GetGPCode kept line one'

    def rule(absent=(gone,), log=None):
        reb = {}
        if absent:
            reb['expect_log_absent'] = list(absent)
        if log is not None:
            reb['expect_log'] = log
        return all_of(ed(['log']), ps(rebuilt=reb))

    # 1: an added line sits where lines were removed, or after its "after" anchor, or at the end of its file
    a, b = run('w1a', 'getgpcode', fa=one(k1, x, k2), fb=one(n, k1, k2), spec=rule(log=[rx_n]))
    expect_case('review 4810bd3 1: A [K, X, K2], X removed, added N before K -> DIFF (old: EXPECTED-DIFF)', 1, a, b,
                'getgpcode', sub='not where lines were removed')
    a, b = run('w1b', 'getgpcode', fa=one(k1, x, k2), fb=one(k1, n, k2), spec=rule(log=[rx_n]))
    expect_case('review 4810bd3 1: same, N where X was -> EXPECTED-DIFF', 0, a, b, 'getgpcode', status='EXPECTED-DIFF')
    a, b = run('w1c', 'getgpcode', fa=one(k1, k2), fb=one(k1, n, k2), spec=rule(absent=(), log=[rx_n]))
    expect_case('review 4810bd3 1: nothing removed, N between kept lines without an anchor -> DIFF (old: EXPECTED-DIFF)',
                1, a, b, 'getgpcode', sub='not where lines were removed')
    a, b = run('w1d', 'getgpcode', fa=one(k1, k2), fb=one(k1, n, k2),
               spec=rule(absent=(), log=[{'line': rx_n, 'after': rx_k1}]))
    expect_case('review 4810bd3 1: same, the entry anchored after K -> EXPECTED-DIFF (old: refused)', 0, a, b,
                'getgpcode', status='EXPECTED-DIFF')
    a, b = run('w1e', 'getgpcode', fa=one(k1, k2), fb=one(k1, k2, n), spec=rule(absent=(), log=[rx_n]))
    expect_case('review 4810bd3 1: nothing removed, N at the end of the file -> EXPECTED-DIFF', 0, a, b, 'getgpcode',
                status='EXPECTED-DIFF')

    # 2: with "http" listed the whole fixed side is pinned
    call = lambda fn, action='test': {'fn': fn, 'action': action}   # noqa: E731
    stub_calls = sod_calls(c2_object='/Sod/Sod.asp?sno=1')   # third review: calls carry their request's object
    stub_calls2 = sod_calls(c2_object='/Sod/Sod.asp?sno=2')
    h1, h2 = [['Accept', 'text/*'], ['User-Agent', 'SQL']], [['Accept', 'text/html'], ['User-Agent', 'SQL']]

    def req(line, headers, body=0):
        return {'kind': '200', 'request_line': line, 'headers': headers, 'body_len': body}
    r1, r2 = 'GET /Sod/Sod.asp?sno=1 HTTP/1.1', 'GET /Sod/Sod.asp?sno=2 HTTP/1.1'
    x1, x2 = r'GET /Sod/Sod\.asp\?sno=1 HTTP/1\.1', r'GET /Sod/Sod\.asp\?sno=2 HTTP/1\.1'

    def http(calls, wire):
        return lambda c: c.update(http={'mode': '200', 'stub': True, 'calls': list(calls), 'wire': list(wire)})

    def stub_log(a, k):
        with open(os.path.join(os.path.dirname(a), 'http-stub-requests.jsonl'), 'w', encoding='utf-8') as f:
            f.write('{"request_line": "test"}\n' * k)

    def hspec(want, a_none=False):
        sides = dict(rebuilt={'expect_http': want}, **({'original': {'expect_http_none': True}} if a_none else {}))
        return all_of(set_spec(http='200'), ed(['http']), ps(**sides))
    a, b = run('w2a', 'getgpcode', fa=http([], []),
               fb=http(stub_calls + [call('getaddrinfo', 'refused: DNS')], [req(r1, h1)]), spec=hspec([x1], a_none=True))
    stub_log(a, 1)
    expect_case('review 4810bd3 2: an extra refused call on the fixed side -> DIFF (old: EXPECTED-DIFF)', 1, a, b,
                'getgpcode', sub='do not reach the stub')
    a, b = run('w2b', 'getgpcode', fa=http(stub_calls, [req(r1, h1)]), fb=http(stub_calls, [req(r1, h2)]),
               spec=hspec([x1]))
    stub_log(a, 2)
    expect_case('review 4810bd3 2: same request, changed header -> DIFF (old: EXPECTED-DIFF)', 1, a, b, 'getgpcode',
                sub='headers / body length differ')
    two, owt = stub_calls + stub_calls2, stub_calls2 + stub_calls
    a, b = run('w2c', 'getgpcode', fa=http(two, [req(r1, h1), req(r2, h2)]), fb=http(owt, [req(r2, h1), req(r1, h2)]),
               spec=hspec([x2, x1]))
    stub_log(a, 4)
    expect_case('review 4810bd3 2: two different requests swapped, headers not following -> DIFF (old: EXPECTED-DIFF)',
                1, a, b, 'getgpcode', sub='headers / body length differ')
    a, b = run('w2d', 'getgpcode', fa=http(two, [req(r1, h1), req(r2, h2)]), fb=http(owt, [req(r2, h2), req(r1, h1)]),
               spec=hspec([x2, x1]))
    stub_log(a, 4)
    expect_case('review 4810bd3 2: two different requests swapped, each with its own headers -> EXPECTED-DIFF', 0, a, b,
                'getgpcode', status='EXPECTED-DIFF')
    a, b = run('w2e', 'getgpcode', fa=http([], []), fb=http(two, [req(r1, h1)]), spec=hspec([x1], a_none=True))
    stub_log(a, 1)
    expect_case('review 4810bd3 2: two HttpSendRequestA calls, one request at the stub -> DIFF (old: EXPECTED-DIFF)', 1,
                a, b, 'getgpcode', sub='HttpSendRequestA call(s) but 1 request(s)')
    a, b = run('w2f', 'getgpcode', fa=http([], []), fb=http(SOD_CALLS, [req(SOD_LINE, h1, body=5)]),
               spec=all_of(hspec([SOD_RX], a_none=True),
                           ps(original={'expect_http_none': True},
                              rebuilt={'expect_http': [SOD_RX], 'expect_http_calls': declared(SOD_CALLS)})))
    stub_log(a, 1)
    expect_case('review 4810bd3 2: a request the other side did not send carries a body -> DIFF (old: EXPECTED-DIFF)', 1,
                a, b, 'getgpcode', sub='has a body of 5 byte(s)')

    # 3: expect_http needs a literal path
    a, b = run('w3', 'getgpcode', spec=hspec([r'GET /[a-z]{1,9}\.asp HTTP/1\.1']))
    expect_msg('review 4810bd3 3: expect_http without a literal path -> tool error (old: accepted)', 2,
               'no literal path of 6+ characters', a, b)

    # 4: fixed-side expect_log of a listed log field: no export-name allowance
    a, b = run('w4', 'getgpcode', fa=one(x),
               spec=all_of(set_spec(export='Hello'), rule(log=[r'<HHMMSS>\|Hello.ab'])))
    expect_msg('review 4810bd3 4: fixed-side expect_log whose only long literal is the export name -> tool error (old: '
               'accepted)', 2, 'on the fixed side of a listed "log" field is too wide', a, b)

    # 5: a case window crossing midnight with log lines is refused (daily file names would merge)
    midnight = int(time.mktime((2026, 12, 13, 0, 0, 0, 0, 0, -1)))

    def at_midnight(c):
        c.update(t_start=midnight - 1, t_end=midnight + 1)
    a, b = run('w5', 'getgpcode', fa=all_of(at_midnight, lambda c: c.update(log=[{'file': 'neg20261212.log',
                                                                                  'lines': [x[7:]]}])),
               fb=at_midnight, spec=rule())
    expect_case('review 4810bd3 5: case window crossing midnight, log listed -> DIFF (old: EXPECTED-DIFF)', 1, a, b,
                'getgpcode', sub='crosses midnight')

    # nits: one empty line after a removed line goes with it; files paired by name, not by the runner's file order
    a, b = run('w6a', 'getgpcode', fa=one(k1, x, ''), fb=one(k1), spec=rule())
    expect_case('review 4810bd3 nit: the empty line after a removed line goes with it -> EXPECTED-DIFF (old: DIFF)', 0,
                a, b, 'getgpcode', status='EXPECTED-DIFF')
    a, b = run('w6b', 'getgpcode', fa=one(k1, x, '', ''), fb=one(k1), spec=rule())
    expect_case('review 4810bd3 nit: a second empty line after a removed line stays (missing on B) -> DIFF', 1, a, b,
                'getgpcode', sub='a line of the other side is missing')
    a, b = run('w6c', 'getgpcode', fa=logs(('neg.log', [k1, x]), ('aaa.log', [k2])),
               fb=logs(('aaa.log', [k2]), ('neg.log', [k1])), spec=rule())
    expect_case('review 4810bd3 nit: the same files listed in another order by the runner -> EXPECTED-DIFF (old: DIFF)',
                0, a, b, 'getgpcode', status='EXPECTED-DIFF')


def expect_only(name, a, b, cid, sub):
    """Third review, item 4: the case is a DIFF only through its expectations, and side B has exactly one failure,
    the one named (side A none): the check under test caught it, not a general one."""
    rc, msg = compare(a, b)
    r = case_of(a, cid) if rc in (0, 1) else {}
    fb = r.get('expect_fail_b') or []
    got = (r.get('status'), r.get('where'), len(fb) == 1 and sub in fb[0], r.get('expect_fail_a') or [])
    check(name, got, ('DIFF', 'expectation', True, []), ('%s | %s | %s' % (r.get('where'), fb, msg))[:200])


def sql_none_tests(base):
    """per_side expect_sql_none (009 Step 3b): the fixed side sends no SQL in the case. "(old: refused)" = the
    4810bd3 tooling exited 2 on the unknown key."""
    cid = 'logitem'   # one completed SQL event on both sides of the base run, no top-level SQL expectation

    def run(name, spec, a_events=None, b_events=None):
        a, b = pair(base, name, cid, None, None, spec=spec)
        label_sides(a, b, 'original', 'rebuilt')
        for side, ev in ((a, a_events), (b, b_events)):
            if ev is not None:
                p = os.path.join(side, 'sql.json')
                j = read_json(p)
                j['cases'][cid] = ev(j['cases'][cid])
                write_json(p, j)
        return a, b

    def rule(fields=('sql',), value=True, pairs=('original-rebuilt',)):
        return lambda c: [set_spec(expect_diff={'fields': list(fields), 'fix': '009-SN', 'pairs': list(pairs),
                                                'reason': 'test: the fix sends no SQL here'})(c),
                          set_spec(per_side={'rebuilt': {'expect_sql_none': value}})(c)]

    none = lambda evs: []   # noqa: E731

    def changed(evs):
        return [dict(e, text=(e.get('text') or '') + ' /* other */') for e in evs]

    def error_only(evs):
        return [{'event': 'error_reported', 'text': 'Incorrect syntax near q', 'error_number': 102}]

    a, b = run('sn1', rule(), b_events=none)
    expect_case('expect_sql_none: zero SQL events on the fixed side, one on the other -> EXPECTED-DIFF (old: refused)',
                0, a, b, cid, status='EXPECTED-DIFF')
    a, b = run('sn2', rule(), b_events=changed)
    expect_case('expect_sql_none: one (changed) SQL event on the fixed side -> DIFF', 1, a, b, cid,
                sub='expect_sql_none: 1 SQL event(s) on this side')
    # Third review, item 4: sn2i-sn5 reach sql_none_failures only. The expect_diff pair is not the run's pair, so
    # the case is otherwise a MATCH and the own part (any run naming the side) is the only failure.
    a, b = run('sn2i', rule(pairs=('baseline-006-rebuilt',)))
    expect_only('expect_sql_none (pair not active): one SQL event on the side, equal on both -> DIFF from '
                'sql_none_failures only', a, b, cid, 'expect_sql_none: 1 SQL event(s) on this side')
    a, b = run('sn3', rule(pairs=('baseline-006-rebuilt',)), a_events=error_only, b_events=error_only)
    expect_only('expect_sql_none (pair not active): only an error event, equal on both -> DIFF from sql_none_failures '
                'only (any event counts)', a, b, cid, 'expect_sql_none: 1 SQL event(s) on this side')
    a, b = run('sn4', rule(pairs=('baseline-006-rebuilt',)), a_events=none, b_events=none)
    for side in (a, b):   # neither side in database mode: no capture at all
        for kind in ('Database', 'Clan'):
            p = os.path.join(side, kind + '.json')
            j = read_json(p)
            j['markers'] = False
            write_json(p, j)
    expect_only('expect_sql_none (pair not active): no database mode (no capture) -> DIFF from sql_none_failures only',
                a, b, cid, 'expect_sql_none needs the SQL capture')
    a, b = run('sn5', rule(pairs=('baseline-006-rebuilt',)), a_events=none, b_events=none)
    p = os.path.join(b, 'sql.json')
    j = read_json(p)
    j['dropped'] = 3
    write_json(p, j)
    expect_only('expect_sql_none (pair not active): zero events but the side\'s capture lost events -> DIFF in '
                'sql_none_failures (and the run-level DIFF)', a, b, cid, 'the SQL capture of this run lost events')
    # A missing sql.json, or a case missing from it or not a list, is refused when the run is loaded (check_sql),
    # before any case is evaluated: general checks, kept here as such.
    a, b = run('sn4g', rule(), b_events=none)
    os.remove(os.path.join(b, 'sql.json'))
    expect_msg('expect_sql_none (general check): fixed side without sql.json -> tool error at load', 2, 'sql.json', a, b)
    a, b = run('sn6', rule(), b_events=none)
    p = os.path.join(b, 'sql.json')
    j = read_json(p)
    del j['cases'][cid]
    write_json(p, j)
    expect_msg('expect_sql_none (general check): the case missing from the capture -> tool error at load', 2,
               'sql.json', a, b)
    a, b = run('sn6b', rule(), b_events=lambda evs: None)
    expect_msg('general check: a case of sql.json that is not a list -> tool error at load (third review)', 2,
               'is not a list of events', a, b)
    a, b = run('sn7', rule(), a_events=none, b_events=none)
    expect_case('expect_sql_none: zero SQL events on both sides -> DIFF', 1, a, b, cid,
                sub='absent SQL never present on the other side')
    a, b = run('sn8', rule(), a_events=error_only, b_events=none)
    expect_case('expect_sql_none: the other side has only an error event (no completed one) -> DIFF', 1, a, b, cid,
                sub='absent SQL never present on the other side')
    a, b = run('sn9', rule(fields=('return',)), b_events=none)
    expect_msg('expect_sql_none without "sql" in expect_diff fields -> tool error', 2,
               'needs "sql" in expect_diff fields', a, b)
    a, b = run('sn10', rule(value=False), b_events=none)
    expect_msg('expect_sql_none: false -> tool error', 2, '"expect_sql_none" must be true', a, b)


# Third review of the compare tool: the WinInet calls of one SOD request as the runner records them (k2 sod-quote).
SOD_CALLS = [
    {'fn': 'InternetOpenA', 'agent': 'CI App', 'access': 0, 'proxy': None, 'bypass': None, 'flags': '0x00000000',
     'action': 'real call, INTERNET_OPEN_TYPE_DIRECT, no proxy'},
    {'fn': 'InternetConnectA', 'host': 'www.pristontale.jp', 'port': 80, 'user': None, 'password': None, 'service': 3,
     'flags': '0x00000000', 'action': 'rewritten to 127.0.0.1:<stub-200>'},
    {'fn': 'HttpOpenRequestA', 'verb': 'GET', 'object': '/Sod/Sod.asp?sno=6', 'version': 'HTTP/1.0', 'referrer': None,
     'accept': [], 'flags': '0x24200000', 'action': 'real call, + INTERNET_FLAG_RELOAD | INTERNET_FLAG_NO_CACHE_WRITE'},
    {'fn': 'HttpAddRequestHeadersA', 'headers': 'Accept: text/*\r\nUser-Agent: SQL\r\n', 'modifiers': '0x10000000',
     'action': 'real call (local)'},
    {'fn': 'HttpSendRequestA', 'headers': None, 'optional_len': 0,
     'action': 'real call (connection bound to 127.0.0.1:<stub-200>)'}]
SOD_LINE, SOD_RX = 'GET /Sod/Sod.asp?sno=6 HTTP/1.1', r'GET /Sod/Sod\.asp\?sno=6 HTTP/1\.1'
SOD_HEADERS = [['Accept', 'text/*'], ['User-Agent', 'SQL'], ['Host', '127.0.0.1:<stub-200>'], ['Cache-Control', 'no-cache']]


# Round 5: added statements are declared by a regex that fully matches the decoded, normalised statement.
CT_FULL = (r"INSERT INTO CT \(userid, ChName, IP, ServerName, SNo\) values\('cmp''ok','CmpChar','127\.0\.0\.1',"
           r"'CmpServer','1'\) *")
IL_FULL = (r"INSERT INTO  IL\(UserId,CharName,IP, Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay\)  VALUES "
           r"\('%s', 'CmpChar', '127\.0\.0\.1', 1, 1, 16843009, 12345, 67890,'[^']*' \)")
ADD1_FULL = r"INSERT INTO CmpAdded \(a\) VALUES \('cmpadded'\)"
CUR_FULL = r"SELECT a FROM CmpAdded WHERE a='cmpadded' "
# fully matches the decoded cursor statement and is found in its raw text (quotes doubled) too, so a test that uses it
# fails on the older tooling (searched the raw text) by the rule under test only
CUR_BOTH = r"SELECT a FROM CmpAdded WHERE a='?'cmpadded'?' "


def sod_calls(**changes):
    """SOD_CALLS with changes {"<index>_<arg>": value} (e.g. c1_host="x")."""
    out = copy.deepcopy(SOD_CALLS)
    for k, v in changes.items():
        i, arg = k[1:].split('_', 1)
        out[int(i)][arg] = v
    return out


def declared(calls):
    return [{k: v for k, v in x.items() if k != 'action'} for x in calls]


def review_6545da0_tests(base):
    """Third review of the compare tool (6545da0): GUID numbers per case, WinInet call arguments, request pairing,
    exact "sql" and "out" deltas, an "after" anchor that matches no line. "(old: X)" = the 6545da0 tooling."""
    def run(name, cid, fa=None, fb=None, spec=None, la='original', lb='rebuilt'):
        a, b = pair(base, name, cid, fa, fb, spec=spec)
        label_sides(a, b, la, lb)
        return a, b

    def all_of(*fns):
        return lambda c: [f(c) for f in fns]

    def ed(fields, pairs=('original-rebuilt',)):
        return set_spec(expect_diff={'fields': list(fields), 'fix': '009-R3', 'pairs': list(pairs),
                                     'reason': 'test: the fix changes this field'})

    def ps(**sides):
        return set_spec(per_side={k.replace('_', '-'): v for k, v in sides.items()})

    # --- GUID numbers per case (maintainer addition): Database.json cases of the pilot run, logon-ok holds
    # <GUID#1:UNLUU> in buffer 6 on both sides.
    def guids(name, a_edits, b_edits):
        a, b = fresh(base, name)
        for side, edits in ((a, a_edits), (b, b_edits)):
            for cid, arg, text in edits:
                def f(c, arg=arg, text=text):
                    for x in c['buffers']:
                        if x['arg'] == arg:
                            x['text'] = text
                edit_case(side, 'Database', cid, f)
        return a, b
    g = lambda n: '<GUID#%s:UNLUU>' % n   # noqa: E731
    a, b = guids('rg1', [('logon-wrong-password', 6, g(2)), ('logon-null-passwd', 6, g(3))],
                 [('logon-null-passwd', 6, g(2))])
    expect_case('review 6545da0 GUID: an earlier case made one GUID on A only, a later case one new GUID on each side '
                '-> that later case MATCH (old: DIFF)', 1, a, b, 'logon-null-passwd', status='MATCH')
    a, b = guids('rg2', [('logon-null-passwd', 6, g(2)), ('logon-null-passwd', 7, g(2))],
                 [('logon-null-passwd', 6, g(2)), ('logon-null-passwd', 7, g(3))])
    expect_case('review 6545da0 GUID: inside a case, one GUID used twice on A, two GUIDs on B -> DIFF', 1, a, b,
                'logon-null-passwd', sub='buffer arg 7 text')
    a, b = guids('rg3', [('logon-null-passwd', 6, g(1))], [('logon-null-passwd', 6, g(2))])
    expect_case('review 6545da0 GUID: A reuses the GUID of an earlier case, B shows a new one -> DIFF', 1, a, b,
                'logon-null-passwd', sub='buffer arg 6 text')
    a, b = guids('rg4', [('logon-null-passwd', 6, g(1))], [('logon-null-passwd', 6, g(1))])
    expect_case('review 6545da0 GUID: both sides reuse the same earlier GUID -> MATCH', 0, a, b, 'logon-null-passwd',
                status='MATCH')
    a, b = guids('rg5', [('logon-null-passwd', 6, g(2))], [('logon-null-passwd', 6, '<GUID#2:LNLLL>')])
    expect_case('review 6545da0 GUID: same number, other letter case -> DIFF (format still compared)', 1, a, b,
                'logon-null-passwd', sub='GUID format')

    # --- item 1 / 2: HTTP calls and request pairing (case getgpcode given a stub mode)
    def http(calls, wire):
        return lambda c: c.update(http={'mode': '200', 'stub': True, 'calls': list(calls), 'wire': list(wire)})

    def req(line, headers=SOD_HEADERS, body=0):
        return {'kind': '200', 'request_line': line, 'headers': headers, 'body_len': body}

    def stub_log(a, k):
        with open(os.path.join(os.path.dirname(a), 'http-stub-requests.jsonl'), 'w', encoding='utf-8') as f:
            f.write('{"request_line": "test"}\n' * k)

    def hspec(want, a_none=False, calls=None):
        reb = {'expect_http': want}
        if calls is not None:
            reb['expect_http_calls'] = calls
        sides = dict(rebuilt=reb, **({'original': {'expect_http_none': True}} if a_none else {}))
        return all_of(set_spec(http='200'), ed(['http']), ps(**sides))
    line7, rx7 = SOD_LINE.replace('sno=6', 'sno=7'), SOD_RX.replace('sno=6', 'sno=7')
    h2 = [['Accept', 'text/html']] + SOD_HEADERS[1:]

    def both(name, calls_b, wire_b, want=(SOD_RX,), calls_a=None, wire_a=None, calls=None):
        a, b = run(name, 'getgpcode', fa=http(SOD_CALLS if calls_a is None else calls_a,
                                              [req(SOD_LINE)] if wire_a is None else wire_a),
                   fb=http(calls_b, wire_b), spec=hspec(list(want), calls=calls))
        stub_log(a, (1 if wire_a is None else len(wire_a)) + len(wire_b))
        return a, b
    a, b = both('rh1', sod_calls(c1_host='www.example.invalid'), [req(SOD_LINE)])
    expect_case('review 6545da0 1: InternetConnectA host changed on the fixed side, same request line -> DIFF (old: '
                'EXPECTED-DIFF)', 1, a, b, 'getgpcode', sub='differ from the other side')
    a, b = both('rh2', sod_calls(c0_agent='Other Agent'), [req(SOD_LINE)])
    expect_case('review 6545da0 1: InternetOpenA agent changed -> DIFF (old: EXPECTED-DIFF)', 1, a, b, 'getgpcode',
                sub='differ from the other side')
    extra = SOD_CALLS[:3] + [dict(SOD_CALLS[2], object='/Sod/Other.asp')] + SOD_CALLS[3:]
    a, b = both('rh3', extra, [req(SOD_LINE)])
    expect_case('review 6545da0 1: an extra stub-bound HttpOpenRequestA that never sends -> DIFF (old: EXPECTED-DIFF)', 1,
                a, b, 'getgpcode', sub='differ from the other side')
    a, b = both('rh4', sod_calls(c2_object='/Sod/Sod.asp?sno=7'), [req(line7)], want=(rx7,))
    expect_case('review 6545da0 1: only the HttpOpenRequestA object and its request line changed (declared) -> '
                'EXPECTED-DIFF', 0, a, b, 'getgpcode', status='EXPECTED-DIFF')
    a, b = both('rh5', sod_calls(c2_object='/Sod/Sod.asp?sno=7'), [req(line7, h2)], want=(rx7,))
    expect_case('review 6545da0 2: request line changed and a header changed -> DIFF (headers compared with the request '
                'left on the other side; old: EXPECTED-DIFF)', 1, a, b, 'getgpcode', sub='by order of the requests left')
    a, b = run('rh6', 'getgpcode', fa=http([], []), fb=http(SOD_CALLS, [req(SOD_LINE)]),
               spec=hspec([SOD_RX], a_none=True, calls=declared(SOD_CALLS)))
    stub_log(a, 1)
    expect_case('review 6545da0 1: the other side makes no call, expect_http_calls declares every call -> EXPECTED-DIFF '
                '(old: refused)', 0, a, b, 'getgpcode', status='EXPECTED-DIFF')
    a, b = run('rh7', 'getgpcode', fa=http([], []), fb=http(SOD_CALLS, [req(SOD_LINE)]),
               spec=hspec([SOD_RX], a_none=True, calls=declared(sod_calls(c1_host='www.example.invalid'))))
    stub_log(a, 1)
    expect_case('review 6545da0 1: expect_http_calls names another host than the call made -> DIFF', 1, a, b,
                'getgpcode', sub='must be exactly its per_side expect_http_calls')
    a, b = run('rh8', 'getgpcode', fa=http([], []), fb=http(SOD_CALLS, [req(SOD_LINE)]),
               spec=hspec([SOD_RX], a_none=True))
    stub_log(a, 1)
    expect_case('review 6545da0 1: the other side makes no call and nothing declares the calls -> DIFF (old: '
                'EXPECTED-DIFF)', 1, a, b, 'getgpcode', sub='differ from the other side')
    other = sod_calls(c2_object='/Sod/Other.asp?sno=6')
    a, b = run('rh9', 'getgpcode', fa=http([], []), fb=http(other, [req(SOD_LINE)]),
               spec=hspec([SOD_RX], a_none=True, calls=declared(other)))
    stub_log(a, 1)
    expect_case('review 6545da0 1: the request line does not carry its HttpOpenRequestA object -> DIFF', 1, a, b,
                'getgpcode', sub='does not carry the verb and object')
    refused = sod_calls(c1_action='refused: service is not HTTP')
    a, b = both('rh10', refused, [req(SOD_LINE)])
    expect_case('review 6545da0 4: a refused InternetConnectA on the fixed side (not a DNS lookup) -> DIFF', 1, a, b,
                'getgpcode', sub='do not reach the stub')
    bad = declared(SOD_CALLS)
    del bad[1]['port']
    a, b = run('rh11', 'getgpcode', spec=hspec([SOD_RX], calls=bad))
    expect_msg('review 6545da0 1: expect_http_calls entry without one of its recorded arguments -> tool error', 2,
               'expect_http_calls[1] must be', a, b)
    a, b = run('rh12', 'getgpcode', spec=all_of(set_spec(http='200'), ed(['http']),
                                                ps(original={'expect_http': [SOD_RX],
                                                             'expect_http_calls': declared(SOD_CALLS)},
                                                   rebuilt={'expect_http': [SOD_RX]})))
    expect_msg('review 6545da0 1: expect_http_calls on the original side -> tool error', 2,
               'only on the fixed side of an expect_diff pair', a, b)

    # --- item 3: exact "sql" delta (case logitem: one INSERT INTO IL on both sides)
    def sql(name, a_fn=None, b_fn=None, reb=None, fields=('sql',)):
        a, b = run(name, 'logitem', spec=all_of(ed(fields), ps(rebuilt=reb)))
        for side, fn in ((a, a_fn), (b, b_fn)):
            if fn:
                p = os.path.join(side, 'sql.json')
                j = read_json(p)
                j['cases']['logitem'] = fn(j['cases']['logitem'])
                write_json(p, j)
        return a, b

    def ev(e0, text):
        return dict(e0, text=text)
    add1 = "INSERT INTO CmpAdded (a) VALUES ('cmpadded')"
    add2 = "INSERT INTO CmpAdded (a) VALUES ('cmpadded2')"
    esc = lambda e: ev(e, e['text'].replace("'cmpok'", "'cmp''ok'"))   # noqa: E731
    con_add, con_esc, abs_ok = ADD1_FULL, IL_FULL % "cmp''ok", r"VALUES \('cmpok'"
    a, b = sql('rq1', b_fn=lambda es: es + [ev(es[0], add1)], reb={'expect_sql_contains': [con_add]})
    expect_case('review 6545da0 3: one added statement, one expect_sql_contains for it -> EXPECTED-DIFF', 0, a, b,
                'logitem', status='EXPECTED-DIFF')
    a, b = sql('rq2', b_fn=lambda es: es + [ev(es[0], add1), ev(es[0], add2)], reb={'expect_sql_contains': [con_add]})
    expect_case('review 6545da0 3: two added statements, one entry -> DIFF (old: EXPECTED-DIFF)', 1, a, b, 'logitem',
                sub='1 added statement(s) without')
    a, b = sql('rq3', b_fn=lambda es: [esc(es[0])], reb={'expect_sql_contains': [con_esc]})
    expect_case('review 6545da0 3: a statement replaced, the new one declared, the old one not declared absent -> DIFF '
                '(old: EXPECTED-DIFF)', 1, a, b, 'logitem', sub='1 removed statement(s) without')
    a, b = sql('rq4', b_fn=lambda es: [esc(es[0])], reb={'expect_sql_contains': [con_esc],
                                                         'expect_sql_absent': [abs_ok]})
    expect_case('review 6545da0 3: same, with an expect_sql_absent for the old one -> EXPECTED-DIFF', 0, a, b, 'logitem',
                status='EXPECTED-DIFF')
    a, b = sql('rq5', a_fn=lambda es: es + es, b_fn=lambda es: [esc(es[0]), esc(es[0])],
               reb={'expect_sql_contains': [con_esc, con_esc], 'expect_sql_absent': [abs_ok]})
    expect_case('review 6545da0 3: two old statements removed, one expect_sql_absent entry -> DIFF (one entry, one '
                'statement; old: EXPECTED-DIFF)', 1, a, b, 'logitem', sub='1 removed statement(s) without')
    cur = ("declare @p1 int\nset @p1=180150003\ndeclare @p3 int\nset @p3=8\nexec sp_cursoropen @p1 output,"
           "N'SELECT a FROM CmpAdded WHERE a=''cmpadded'' ',@p3 output\nselect @p1, @p3")
    a, b = sql('rq6', b_fn=lambda es: es + [ev(es[0], cur), ev(es[0], 'exec sp_cursorfetch 180150003,16,1,1'),
                                            ev(es[0], 'exec sp_cursorclose 180150003')],
               reb={'expect_sql_contains': [CUR_FULL]})
    expect_case('review 6545da0 3: an added cursor statement and its fetch / close, one entry -> EXPECTED-DIFF (the '
                'follow-ups go with their statement)', 0, a, b, 'logitem', status='EXPECTED-DIFF')
    a, b = sql('rq7', b_fn=lambda es: es + [ev(es[0], cur), ev(es[0], 'exec sp_cursorclose 180150003'),
                                            ev(es[0], "exec sp_cursorfetch 180150003,16,1,1 DELETE CT")],
               reb={'expect_sql_contains': [CUR_FULL]})
    expect_case('review 6545da0 3: a "follow-up" that carries more than the handle and numbers is a statement of its '
                'own -> DIFF', 1, a, b, 'logitem', sub='1 added statement(s) without')

    # --- item 3: exact "out" delta (case logon-wrong-password: out args 3 and 6)
    def bufs(t3, t6):
        def f(c):
            for x in c['buffers']:
                x['text'] = {3: t3, 6: t6}.get(x['arg'], x['text'])
        return f
    a, b = run('ro1', 'logon-wrong-password', fb=bufs('PTP-NEW001', '7'),
               spec=all_of(ed(['out']), ps(rebuilt={'expect_buffers': {'3': {'text': 'PTP-NEW001'}}})))
    expect_case('review 6545da0 3: two out args changed, expect_buffers for one -> DIFF (old: EXPECTED-DIFF)', 1, a, b,
                'logon-wrong-password', sub='buffer arg(s) [6] differ')
    a, b = run('ro2', 'logon-wrong-password', fb=bufs('PTP-NEW001', '7'),
               spec=all_of(ed(['out']), ps(rebuilt={'expect_buffers': {'3': {'text': 'PTP-NEW001'},
                                                                        '6': {'text': '7'}}})))
    expect_case('review 6545da0 3: two out args changed, expect_buffers for both -> EXPECTED-DIFF', 0, a, b,
                'logon-wrong-password', status='EXPECTED-DIFF')

    # --- item 4: an "after" anchor that matches no line
    def logs(*lines):
        def f(c):
            hh = time.strftime('%H%M%S', time.localtime(c['t_start']))
            c['log'] = [{'file': 'neg.log', 'lines': [hh + t[6:] for t in lines]}]
        return f
    k1, k2 = '123456|GetGPCode kept line one', '123456|GetGPCode kept line two'
    n = '123456|GetGPCode new line of the fix'
    a, b = run('ra1', 'getgpcode', fa=logs(k1, k2), fb=logs(k1, n, k2),
               spec=all_of(ed(['log']), ps(rebuilt={'expect_log': [
                   {'line': r'<HHMMSS>\|GetGPCode new line of the fix',
                    'after': r'<HHMMSS>\|GetGPCode kept line three'}]})))
    expect_case('review 6545da0 4: an "after" anchor that matches no kept line -> DIFF', 1, a, b, 'getgpcode',
                sub='no anchor match')


def step3c_tool_tests(base):
    """Round 3 additions for the Step 3c predictions: expect_out_unchanged, absolute expect_sql_none with a live
    capture, expect_log {"line_exact": ""}. "(old: refused)" = the 6545da0 tooling did not know the key."""
    def run(name, cid, fa=None, fb=None, spec=None, la='original', lb='rebuilt'):
        a, b = pair(base, name, cid, fa, fb, spec=spec)
        label_sides(a, b, la, lb)
        return a, b

    def all_of(*fns):
        return lambda c: [f(c) for f in fns]

    def hexed(arg, hx, overflow=None):
        def f(c):
            for x in c['buffers']:
                if x['arg'] == arg:
                    x['hex'] = hx
                    if overflow is not None:
                        x['overflow'] = overflow
        return f
    cid = 'logon-wrong-password'   # arg 7: out, 4 bytes, no init, left as zeros by both DLLs in the pilot run
    a, b = run('u1', cid, spec=set_spec(expect_out_unchanged=[7]))
    expect_case('expect_out_unchanged: a 4-byte out buffer left as filled (zeros) -> MATCH (old: refused)', 0, a, b, cid,
                status='MATCH')
    a, b = run('u2', cid, fa=hexed(7, '00000001'), fb=hexed(7, '00000001'), spec=set_spec(expect_out_unchanged=[7]))
    expect_case('expect_out_unchanged: a byte after the text\'s NUL written (same on both sides) -> DIFF', 1, a, b, cid,
                sub='expect_out_unchanged arg 7: byte 3 changed')
    a, b = run('u3', cid, fa=hexed(7, '0000****'), fb=hexed(7, '0000****'), spec=set_spec(expect_out_unchanged=[7]))
    expect_case('expect_out_unchanged: bytes masked in the capture (GUID / secret) -> DIFF', 1, a, b, cid,
                sub='some masked')
    a, b = run('u4', cid, fa=hexed(7, '00000000', True), fb=hexed(7, '00000000', True),
               spec=set_spec(expect_out_unchanged=[7]))
    expect_case('expect_out_unchanged: canary overwritten -> DIFF', 1, a, b, cid, sub='written past its size')
    a, b = run('u5', cid, fa=hexed(3, '7879' + '00' * 62), fb=hexed(3, '7879' + '00' * 62),
               spec=all_of(lambda c: c['args'][3].update(init='xy'), set_spec(expect_out_unchanged=[3])))
    expect_case('expect_out_unchanged: 64-byte buffer with init "xy", captured as filled -> MATCH', 0, a, b, cid,
                status='MATCH')
    a, b = run('u6', cid, fa=hexed(3, '7879' + '00' * 61), fb=hexed(3, '7879' + '00' * 61),
               spec=all_of(lambda c: c['args'][3].update(init='xy'), set_spec(expect_out_unchanged=[3])))
    expect_case('expect_out_unchanged: one byte short of the buffer captured -> DIFF', 1, a, b, cid,
                sub='63 byte(s) captured')
    a, b = run('u7', cid, spec=set_spec(expect_out_unchanged=[1]))
    expect_msg('expect_out_unchanged on an input argument -> tool error', 2, 'is not an out / buf argument', a, b)
    a, b = run('u8', cid, spec=set_spec(expect_out_unchanged=[7], expect_buffers={'7': {'hex': '01020304'}}))
    expect_msg('expect_out_unchanged and expect_buffers on the same argument -> tool error', 2,
               'both in expect_buffers and expect_out_unchanged', a, b)

    # absolute expect_sql_none (self runs): getgpcode sends no SQL; other Database cases of the run do
    a, b = run('n1', 'getgpcode', spec=set_spec(expect_sql_none=True), la='rebuilt')
    expect_case('expect_sql_none (top level, no expect_diff): no SQL in the case, capture live -> MATCH (old: refused)',
                0, a, b, 'getgpcode', status='MATCH')
    a, b = run('n2', 'logitem', spec=set_spec(expect_sql_none=True), la='rebuilt')
    expect_case('expect_sql_none (top level): one SQL event in the case -> DIFF', 1, a, b, 'logitem',
                sub='expect_sql_none: 1 SQL event(s)')
    a, b = run('n3', 'getgpcode', spec=set_spec(per_side={'b': {'expect_sql_none': True}}), la='rebuilt')
    p = os.path.join(b, 'sql.json')
    j = read_json(p)
    for x in read_json(os.path.join(b, 'Database.json'))['cases']:
        j['cases'][x['id']] = [e for e in j['cases'][x['id']] if e.get('event') not in ('sql_batch_completed',
                                                                                         'rpc_completed')]
    write_json(p, j)
    expect_case('expect_sql_none (per_side, absolute): no Database case of the side has a completed event (capture not '
                'proven live) -> DIFF', 1, a, b, 'getgpcode', sub='not proven live')
    a, b = run('n4', 'getgpcode', spec=all_of(set_spec(expect_sql_none=True),
                                              set_spec(expect_diff={'fields': ['return'], 'fix': '009-R3',
                                                                    'pairs': ['original-rebuilt'], 'reason': 'test'})))
    expect_msg('expect_sql_none at the top level with expect_diff -> tool error', 2, 'put it in per_side', a, b)

    # expect_log {"line_exact": ""}: an empty line of a named file
    def logs(*lines):
        def f(c):
            hh = time.strftime('%H%M%S', time.localtime(c['t_start']))
            c['log'] = [{'file': 'neg.log', 'lines': [(hh + t[6:]) if t[:6].isdigit() else t for t in lines]}]
        return f
    k1 = '123456|GetGPCode kept line one'
    nl = '123456|GetGPCode new line of the fix'
    blank = {'line_exact': '', 'file': 'neg.log'}
    new = {'line': r'<HHMMSS>\|GetGPCode new line of the fix', 'file': 'neg.log'}

    def diff(*entries):
        return all_of(set_spec(expect_diff={'fields': ['log'], 'fix': '009-R3', 'pairs': ['original-rebuilt'],
                                            'reason': 'test: the fix prints a bare line'}),
                      set_spec(per_side={'rebuilt': {'expect_log': list(entries)}}))
    a, b = run('e3', 'getgpcode', fa=logs(k1), fb=logs(k1, '', nl), spec=diff(blank, new))
    expect_case('expect_log line_exact "" on the fixed side: one added empty line, one entry -> EXPECTED-DIFF', 0, a, b,
                'getgpcode', status='EXPECTED-DIFF')
    a, b = run('e4', 'getgpcode', fa=logs(k1), fb=logs(k1, '', '', nl), spec=diff(blank, new))
    expect_case('expect_log line_exact "": two added empty lines, one entry -> DIFF (no free empty line after it)', 1,
                a, b, 'getgpcode', sub='neither the next kept line')
    a, b = run('e5', 'getgpcode', fa=logs(k1), fb=logs(k1, '', '', nl), spec=diff(blank, blank, new))
    expect_case('expect_log line_exact "": two added empty lines, two entries -> EXPECTED-DIFF', 0, a, b, 'getgpcode',
                status='EXPECTED-DIFF')
    a, b = run('e2', 'getgpcode', fa=logs(k1), fb=logs(k1, nl), spec=diff(blank, new))
    expect_case('expect_log line_exact "" on the fixed side: no empty line added -> DIFF', 1, a, b, 'getgpcode',
                sub='neither the next kept line')
    a, b = run('e8', 'getgpcode', fa=logs(k1), fb=logs(k1, ''), spec=diff(blank))
    expect_msg('expect_log of empty lines only on the fixed side -> tool error (an empty line asserts nothing; r3: '
               'accepted)', 2, 'has no absolute assertion on it', a, b)
    a, b = run('e6', 'getgpcode', spec=diff({'line_exact': 'x', 'file': 'neg.log'}))
    expect_msg('expect_log line_exact other than "" -> tool error', 2, 'is an empty line of that file', a, b)
    a, b = run('e7', 'getgpcode', spec=diff({'line_exact': ''}))
    expect_msg('expect_log line_exact without "file" -> tool error', 2, 'is an empty line of that file', a, b)


def review_r3_tests(base):
    """Review of r3-round3.patch: out tail after the declared part, line_exact only in a listed-log delta, declaring
    SQL entries (narrow, not matching the other side), GUID format on kept statements and calls, cursor follow-ups,
    fixed-side error counts, the object of an HttpOpenRequestA that never sends. "(r3: X)" = the r3 patch."""
    def run(name, cid, fa=None, fb=None, spec=None, la='original', lb='rebuilt'):
        a, b = pair(base, name, cid, fa, fb, spec=spec)
        label_sides(a, b, la, lb)
        return a, b

    def all_of(*fns):
        return lambda c: [f(c) for f in fns]

    def ed(fields, pairs=('original-rebuilt',)):
        return set_spec(expect_diff={'fields': list(fields), 'fix': '009-R3B', 'pairs': list(pairs),
                                     'reason': 'test: the fix changes this field'})

    def ps(**sides):
        return set_spec(per_side={k.replace('_', '-'): v for k, v in sides.items()})

    # --- 1: out, the rest of a declared buffer (logon-wrong-password arg 3: 64 bytes, no init)
    cid = 'logon-wrong-password'

    def buf(arg, text, hx, overflow=False, i32=None):
        def f(c):
            for x in c['buffers']:
                if x['arg'] == arg:
                    x.update(text=text, hex=hx, overflow=overflow)
                    if i32 is not None:
                        x['i32'] = i32
        return f
    new = 'PTP-NEW001'.encode().hex()
    decl = all_of(ed(['out']), ps(rebuilt={'expect_buffers': {'3': {'text': 'PTP-NEW001'}}}))
    a, b = run('b1a', cid, fb=buf(3, 'PTP-NEW001', new + '00' * 54), spec=decl)
    expect_case('review r3 1: declared out text, rest of the buffer as filled -> EXPECTED-DIFF', 0, a, b, cid,
                status='EXPECTED-DIFF')
    a, b = run('b1b', cid, fb=buf(3, 'PTP-NEW001', new + '00ff' + '00' * 52), spec=decl)
    expect_case('review r3 1: declared out text, a byte after its NUL written -> DIFF (r3: EXPECTED-DIFF)', 1, a, b, cid,
                sub="arg 3 byte 11 (after its declared text and its NUL")
    a, b = run('b1c', cid, fb=buf(3, 'PTP-NEW001', new + '00' * 54, overflow=True), spec=decl)
    expect_case('review r3 1: declared out text, canary overwritten -> DIFF (r3: EXPECTED-DIFF)', 1, a, b, cid,
                sub='written past its size')
    a, b = run('b1d', cid, fa=buf(7, '\x01', '01000000', i32=1), spec=all_of(
        ed(['out']), ps(rebuilt={'expect_out_unchanged': [7]})))
    expect_case('review r3 1: per_side expect_out_unchanged declares the differing arg (original wrote it) -> '
                'EXPECTED-DIFF', 0, a, b, cid, status='EXPECTED-DIFF')
    a, b = run('b1e', cid, fa=buf(7, '\x01', '01000000', i32=1), fb=buf(3, 'PTP-NEW001', new + '00' * 54), spec=all_of(
        ed(['out']), ps(rebuilt={'expect_buffers': {'3': {'text': 'PTP-NEW001'}}})))
    expect_case('review r3 1: arg 7 differs, only arg 3 declared -> DIFF', 1, a, b, cid, sub='buffer arg(s) [7] differ')
    a, b = run('b1f', cid, spec=all_of(lambda c: c['args'][3].update(view='ptr'),
                                       ed(['out']), ps(rebuilt={'expect_out_unchanged': [3]})))
    expect_msg('review r3 1: expect_out_unchanged on a "ptr" out buffer -> tool error', 2, 'a preset or "ptr" buffer',
               a, b)
    a, b = run('b1g', cid, spec=all_of(
        lambda c: c['args'].__setitem__(3, {'type': 'buf', 'preset': 'SYSTEMTIME', 'time': '2000-01-02 03:04:05.006'}),
        ed(['out']), ps(rebuilt={'expect_out_unchanged': [3]})))
    expect_msg('review r3 1: expect_out_unchanged on a preset buffer -> tool error', 2, 'a preset or "ptr" buffer', a, b)

    # --- 2: line_exact "" only in a listed-log delta; an empty line elsewhere on the other side is no refusal
    def logs(*lines):
        def f(c):
            hh = time.strftime('%H%M%S', time.localtime(c['t_start']))
            c['log'] = [{'file': 'neg.log', 'lines': [(hh + t[6:]) if t[:6].isdigit() else t for t in lines]}]
        return f
    k1, k2 = '123456|GetGPCode kept line one', '123456|GetGPCode kept line two'
    blank = {'line_exact': '', 'file': 'neg.log'}
    a, b = run('b2a', 'getgpcode', spec=set_spec(expect_log=[blank]))
    expect_msg('review r3 2: line_exact at the top level (evidence) -> tool error (r3: accepted)', 2,
               '"line_exact" only in the per_side set of the fixed side', a, b)
    a, b = run('b2b', 'getgpcode', spec=all_of(ed(['return']),
                                               ps(rebuilt={'expect_return': 0, 'expect_log': [blank]})))
    expect_msg('review r3 2: line_exact on the fixed side without "log" listed -> tool error (r3: accepted)', 2,
               '"line_exact" only in the per_side set of the fixed side', a, b)
    nl = '123456|GetGPCode new line of the fix'
    a, b = run('b2c', 'getgpcode', fa=logs(k1, '', k2), fb=logs(k1, '', k2, '', nl), spec=all_of(
        ed(['log']), ps(rebuilt={'expect_log': [blank, {'line': r'<HHMMSS>\|GetGPCode new line of the fix',
                                                        'file': 'neg.log'}]})))
    expect_case('review r3 2: an added empty line while the other side has an empty line elsewhere -> EXPECTED-DIFF '
                '(r3: DIFF)', 0, a, b, 'getgpcode', status='EXPECTED-DIFF')

    # --- 3-5: SQL (case logitem: one INSERT INTO IL on both sides)
    def sql(name, a_fn=None, b_fn=None, reb=None, fields=('sql',), extra=None):
        a, b = run(name, 'logitem', spec=all_of(ed(fields), ps(rebuilt=reb), *(extra or [])))
        for side, fn in ((a, a_fn), (b, b_fn)):
            if fn:
                p = os.path.join(side, 'sql.json')
                j = read_json(p)
                j['cases']['logitem'] = fn(j['cases']['logitem'])
                write_json(p, j)
        return a, b

    def ev(e0, text):
        return dict(e0, text=text)
    add1 = "INSERT INTO CmpAdded (a) VALUES ('cmpadded')"
    a, b = sql('b3a', b_fn=lambda es: es + [ev(es[0], add1)], reb={'expect_sql_contains': [IL_FULL % 'cmpok']})
    expect_case('review r3 3: the declaring regex also matches a statement of the other side -> DIFF (r3: '
                'EXPECTED-DIFF)', 1, a, b, 'logitem', sub='also fully match(es) a statement of the other side')
    a, b = sql('b3b', b_fn=lambda es: es + [ev(es[0], add1)], reb={'expect_sql_contains': [r'CmpAdd\w+ \(a']})
    expect_case('review r3 3: the declaring regex has no literal of 8+ characters -> DIFF (r3: EXPECTED-DIFF)', 1, a, b,
                'logitem', sub="too short: ['CmpAdd\\\\w+ \\\\(a']")
    quoted = "INSERT INTO CmpAdded (a) VALUES ('cmp''q')"
    a, b = sql('b3c', b_fn=lambda es: es + [ev(es[0], quoted)], reb={'expect_sql_literal': [{'arg': 0}]},
               extra=[lambda c: c['args'][0].update(value="cmp'q")])
    expect_case('review r3 3: an added statement declared only by {"arg": n} -> DIFF (r3: EXPECTED-DIFF)', 1, a, b,
                'logitem', sub='1 added statement(s) without a declaring entry')
    g1, g2 = "SELECT a FROM CmpGuid WHERE g='<GUID#1:UNLUU>'", "SELECT a FROM CmpGuid WHERE g='<GUID#1:LNLLL>'"
    a, b = sql('b4a', a_fn=lambda es: [ev(es[0], g1)] + es, b_fn=lambda es: [ev(es[0], g2)] + es + [ev(es[0], add1)],
               reb={'expect_sql_contains': [ADD1_FULL]})
    expect_case('review r3 4: a kept statement whose GUID changed letter case -> DIFF (r3: EXPECTED-DIFF)', 1, a, b,
                'logitem', sub='GUID format')
    cur = ("declare @p1 int\nset @p1=180150003\ndeclare @p3 int\nset @p3=8\nexec sp_cursoropen @p1 output,"
           "N'SELECT a FROM CmpAdded WHERE a=''cmpadded'' ',@p3 output\nselect @p1, @p3")
    fetch, close = 'exec sp_cursorfetch 180150003,16,1,1', 'exec sp_cursorclose 180150003'
    con_cur = {'expect_sql_contains': [CUR_BOTH]}
    a, b = sql('b3e', b_fn=lambda es: es + [ev(es[0], cur), ev(es[0], fetch), ev(es[0], close)],
               reb={'expect_sql_contains': [CUR_FULL]})
    expect_case('review r3 3: an added cursor statement declared by its decoded text (quotes undoubled) -> '
                'EXPECTED-DIFF (r3: DIFF, evidence searched the raw text only)', 0, a, b, 'logitem',
                status='EXPECTED-DIFF')
    a, b = sql('b3f', b_fn=lambda es: es + [ev(es[0], cur), ev(es[0], fetch), ev(es[0], close)],
               reb={'expect_sql_contains': [CUR_BOTH],
                    'expect_sql_absent': [r"CmpAdded WHERE a='cmpadded'"]})
    expect_case('review r3 3: expect_sql_absent written as decoded text, present in a cursor statement -> DIFF (r3: '
                'EXPECTED-DIFF, absent searched the raw text only)', 1, a, b, 'logitem', sub='expect_sql_absent')
    a, b = sql('b5a', b_fn=lambda es: es + [ev(es[0], cur), ev(es[0], fetch)], reb=con_cur)
    expect_case('review r3 5: an added cursor opened and never closed -> DIFF (r3: EXPECTED-DIFF)', 1, a, b, 'logitem',
                sub='must end with its sp_cursorclose')
    a, b = sql('b5b', b_fn=lambda es: es + [ev(es[0], add1), ev(es[0], close)],
               reb={'expect_sql_contains': [ADD1_FULL]})
    expect_case('review r3 5: a "follow-up" after a statement that is no sp_cursoropen is a statement of its own -> DIFF '
                '(r3: EXPECTED-DIFF)', 1, a, b, 'logitem', sub='1 added statement(s) without a declaring entry')
    a, b = sql('b5c', a_fn=lambda es: es + [ev(es[0], cur), ev(es[0], fetch), ev(es[0], close)],
               b_fn=lambda es: es + [ev(es[0], cur), ev(es[0], 'exec sp_cursorfetch 180150003,2,1,1'), ev(es[0], close)],
               reb={'expect_sql_absent': [r'INSERT INTO NoSuchTable'], 'expect_return': 0})
    expect_case('review r3 5: a kept cursor whose fetch changed (follow-ups compared with their open) -> DIFF', 1, a, b,
                'logitem', sub='not declarable')
    a, b = sql('b5d', a_fn=lambda es: es + [ev(es[0], cur), dict(ev(es[0], fetch), row_count=1), ev(es[0], close)],
               b_fn=lambda es: es + [ev(es[0], cur), dict(ev(es[0], fetch), row_count=0), ev(es[0], close)],
               reb={'expect_sql_absent': [r'INSERT INTO NoSuchTable'], 'expect_return': 0})
    expect_case('review r3 5: a kept cursor whose fetch returned another row count (same text) -> DIFF', 1, a, b,
                'logitem', sub='not declarable')

    # --- 6: fixed-side SQL errors, number and count (clan-ticket: the old statement replaced by the escaped one)
    err = {'event': 'error_reported', 'db': 'ClanDB', 'error_number': 102, 'severity': 15,
           'message': "Incorrect syntax near 'ok'."}

    def inject(e):
        if e.get('text'):
            e['text'] = e['text'].replace("'cmpok'", "'cmp''ok'")
    for name, errs, n_err, want in (('b6a', [102], 2, 1), ('b6b', [102, 102], 2, 0)):
        reb = {'expect_sql_contains': [CT_FULL], 'expect_sql_absent': [r"values\('cmpok','CmpChar'"],
               'expect_errors': errs}
        a, b = run(name, 'clan-ticket', spec=all_of(ed(['sql']), ps(rebuilt=reb),
                                                    set_spec(reasons={'expect_errors': 'test: the fix raises 102'})))
        edit_sql(b, 'clan-ticket', inject)
        p = os.path.join(b, 'sql.json')
        j = read_json(p)
        j['cases']['clan-ticket'] = [dict(err) for _ in range(n_err)] + j['cases']['clan-ticket']
        write_json(p, j)
        if want:
            expect_case('review r3 6: two 102 errors on the fixed side, expect_errors [102] -> DIFF (r3: EXPECTED-DIFF)',
                        1, a, b, 'clan-ticket', sub='(number and count)')
        else:
            expect_case('review r3 6: two 102 errors on the fixed side, expect_errors [102, 102] -> EXPECTED-DIFF', 0, a,
                        b, 'clan-ticket', status='EXPECTED-DIFF')

    # --- 4 / 7: HTTP (getgpcode given a stub mode)
    def http(calls, wire):
        return lambda c: c.update(http={'mode': '200', 'stub': True, 'calls': list(calls), 'wire': list(wire)})

    def req(line):
        return {'kind': '200', 'request_line': line, 'headers': SOD_HEADERS, 'body_len': 0}

    def stub_log(a, k):
        with open(os.path.join(os.path.dirname(a), 'http-stub-requests.jsonl'), 'w', encoding='utf-8') as f:
            f.write('{"request_line": "test"}\n' * k)
    line7, rx7 = SOD_LINE.replace('sno=6', 'sno=7'), SOD_RX.replace('sno=6', 'sno=7')
    hspec = all_of(set_spec(http='200'), ed(['http']), ps(rebuilt={'expect_http': [rx7]}))
    ha = sod_calls(c3_headers='Accept: text/*\r\nX-Id: <GUID#1:UNLUU>\r\n')
    hb = sod_calls(c3_headers='Accept: text/*\r\nX-Id: <GUID#1:LNLLL>\r\n', c2_object='/Sod/Sod.asp?sno=7')
    a, b = run('b4h', 'getgpcode', fa=http(ha, [req(SOD_LINE)]), fb=http(hb, [req(line7)]), spec=hspec)
    stub_log(a, 2)
    expect_case('review r3 4: a WinInet call argument whose GUID changed letter case -> DIFF (r3: EXPECTED-DIFF)', 1, a,
                b, 'getgpcode', sub='GUID format')
    lone = lambda o: dict(SOD_CALLS[2], object=o)   # noqa: E731
    a, b = run('b7', 'getgpcode', fa=http(SOD_CALLS + [lone('/Sod/A.asp')], [req(SOD_LINE)]),
               fb=http(sod_calls(c2_object='/Sod/Sod.asp?sno=7') + [lone('/Sod/B.asp')], [req(line7)]), spec=hspec)
    stub_log(a, 2)
    expect_case('review r3 7: an HttpOpenRequestA that never sends opens another object -> DIFF (r3: EXPECTED-DIFF)', 1,
                a, b, 'getgpcode', sub='differ from the other side')

    # --- top-level expect_sql_none with a capture not proven live (both sides)
    a, b = run('b8', 'getgpcode', spec=set_spec(expect_sql_none=True), la='rebuilt')
    for side in (a, b):
        p = os.path.join(side, 'sql.json')
        j = read_json(p)
        for x in read_json(os.path.join(side, 'Database.json'))['cases']:
            j['cases'][x['id']] = [e for e in j['cases'][x['id']] if e.get('event') not in ('sql_batch_completed',
                                                                                             'rpc_completed')]
        write_json(p, j)
    expect_case('expect_sql_none (top level): no Database case of the run has a completed event -> DIFF', 1, a, b,
                'getgpcode', sub='not proven live')


def review_r4_gap_tests(base):
    """Round 4 rules the reviewer found without a test of their own. "(HEAD: X)" = the 6545da0 tooling."""
    def run(name, cid, fa=None, fb=None, spec=None, la='original', lb='rebuilt'):
        a, b = pair(base, name, cid, fa, fb, spec=spec)
        label_sides(a, b, la, lb)
        return a, b

    def all_of(*fns):
        return lambda c: [f(c) for f in fns]

    def ed(fields, pairs=('original-rebuilt',)):
        return set_spec(expect_diff={'fields': list(fields), 'fix': '009-R4G', 'pairs': list(pairs),
                                     'reason': 'test: the fix changes this field'})

    def ps(**sides):
        return set_spec(per_side={k.replace('_', '-'): v for k, v in sides.items()})

    def sql(name, a_fn=None, b_fn=None, reb=None, orig=None):
        sides = dict(rebuilt=reb, **({'original': orig} if orig else {}))
        a, b = run(name, 'logitem', spec=all_of(ed(['sql']), ps(**sides)))
        for side, fn in ((a, a_fn), (b, b_fn)):
            if fn:
                p = os.path.join(side, 'sql.json')
                j = read_json(p)
                j['cases']['logitem'] = fn(j['cases']['logitem'])
                write_json(p, j)
        return a, b

    def ev(e0, text):
        return dict(e0, text=text)
    cur = ("declare @p1 int\nset @p1=180150003\ndeclare @p3 int\nset @p3=8\nexec sp_cursoropen @p1 output,"
           "N'SELECT a FROM CmpAdded WHERE a=''cmpadded'' ',@p3 output\nselect @p1, @p3")
    cur0 = cur.replace('set @p1=180150003', 'set @p1=0')
    fetch, close = 'exec sp_cursorfetch 180150003,16,1,1', 'exec sp_cursorclose 180150003'
    # tail rule after a hex prefix (logon-wrong-password arg 3: 64 bytes, zero fill)
    cid = 'logon-wrong-password'

    def buf3(hx):
        def f(c):
            for x in c['buffers']:
                if x['arg'] == 3:
                    x.update(text='PT', hex=hx, overflow=False)
        return f
    a, b = run('g2', cid, fb=buf3('5054' + '000000ff' + '00' * 58), spec=all_of(
        ed(['out']), ps(rebuilt={'expect_buffers': {'3': {'hex': '5054'}}})))
    expect_case('review r4 gap: declared hex prefix, a byte after it written -> DIFF (HEAD: EXPECTED-DIFF)', 1, a, b,
                cid, sub='arg 3 byte 5 (after its declared hex prefix')
    # failed open (handle 0) with a follow-up
    a, b = sql('g4', b_fn=lambda es: es + [ev(es[0], cur0), ev(es[0], 'exec sp_cursorfetch 0,16,1,1')],
               reb={'expect_sql_contains': [CUR_BOTH]})
    expect_case('review r4 gap: an added failed cursor open (handle 0) with a follow-up -> DIFF (HEAD: EXPECTED-DIFF)', 1,
                a, b, 'logitem', sub='a failed open (handle 0) has no follow-up')
    # removed open that never closes
    a, b = sql('g5', a_fn=lambda es: es + [ev(es[0], cur), ev(es[0], fetch)],
               reb={'expect_sql_absent': [r'SELECT a FROM CmpAdded']})
    expect_case('review r4 gap: a removed cursor open without its close -> DIFF (HEAD: EXPECTED-DIFF)', 1, a, b,
                'logitem', sub='must end with its sp_cursorclose')


def review_r5_tests(base):
    """Round 5 of the compare tool (final): added statements fully declared, GUID shapes on declared items,
    expect_sql_absent on the raw decoded text, expect_sql_rows, expect_errors in several sets. "(r4: X)" = the
    round-4 tooling."""
    def run(name, cid, fa=None, fb=None, spec=None, la='original', lb='rebuilt'):
        a, b = pair(base, name, cid, fa, fb, spec=spec)
        label_sides(a, b, la, lb)
        return a, b

    def all_of(*fns):
        return lambda c: [f(c) for f in fns]

    def ed(fields, pairs=('original-rebuilt',)):
        return set_spec(expect_diff={'fields': list(fields), 'fix': '009-R5', 'pairs': list(pairs),
                                     'reason': 'test: the fix changes this field'})

    def ps(**sides):
        return set_spec(per_side={k.replace('_', '-'): v for k, v in sides.items()})

    def sql(name, a_fn=None, b_fn=None, reb=None, orig=None, extra=()):
        sides = dict(rebuilt=reb, **({'original': orig} if orig else {}))
        a, b = run(name, 'logitem', spec=all_of(ed(['sql']), ps(**sides), *extra))
        for side, fn in ((a, a_fn), (b, b_fn)):
            if fn:
                p = os.path.join(side, 'sql.json')
                j = read_json(p)
                j['cases']['logitem'] = fn(j['cases']['logitem'])
                write_json(p, j)
        return a, b

    def ev(e0, text, **kw):
        return dict(e0, text=text, **kw)
    add1 = "INSERT INTO CmpAdded (a) VALUES ('cmpadded')"
    # --- 1: an added statement is declared by a regex fully matching it; a literal declares nothing
    a, b = sql('f1a', b_fn=lambda es: es + [ev(es[0], add1)], reb={'expect_sql_contains': [r'INSERT INTO CmpAdded \(a\)']})
    expect_case('review r5 1: an added statement declared by a fragment regex -> DIFF (r4: EXPECTED-DIFF)', 1, a, b,
                'logitem', sub='matching only a fragment')
    quoted = "INSERT INTO CmpAdded (a) VALUES ('cmp''quoted')"
    a, b = sql('f1b', b_fn=lambda es: es + [ev(es[0], quoted)],
               reb={'expect_sql_literal': [{'text': "cmp'quoted"}]})
    expect_case('review r5 1: an added statement declared only by a {"text"} literal it holds -> DIFF (r4: '
                'EXPECTED-DIFF)', 1, a, b, 'logitem', sub='1 added statement(s) without a declaring entry')
    # --- 2: GUID shapes on declared items
    # raw values as the runner writes them (a number no earlier case uses, so the case renumbers it <GUID#1:...>)
    g_up, g_low, r_up, r_low = '<GUID#1:UNLUU>', '<GUID#1:LNLLL>', '<GUID#97:UNLUU>', '<GUID#97:LNLLL>'
    a, b = run('f2a', 'logon-ok', spec=set_spec(expect_buffers={'6': {'text': '<GUID#1>'}}))
    expect_case('review r5 2: expect_buffers text without the GUID shape -> DIFF (r4: MATCH)', 1, a, b, 'logon-ok',
                sub='expect_buffers arg 6: text')
    a, b = run('f2a2', 'logon-ok', spec=set_spec(expect_buffers={'6': {'text': g_up}}))
    expect_case('review r5 2: expect_buffers text spelling the GUID shape -> MATCH (r4: DIFF)', 0, a, b, 'logon-ok',
                status='MATCH')

    def logs(*lines):
        def f(c):
            hh = time.strftime('%H%M%S', time.localtime(c['t_start']))
            c['log'] = [{'file': 'neg.log', 'lines': [(hh + t[6:]) if t[:6].isdigit() else t for t in lines]}]
        return f
    k1 = '123456|GetGPCode kept line one'
    for name, pat, want in (('f2c', r'<HHMMSS>\|GetGPCode key <GUID\#1>', 1),
                            ('f2c2', r'<HHMMSS>\|GetGPCode key <GUID\#1:UNLUU>', 0)):
        a, b = run(name, 'getgpcode', fa=logs(k1), fb=logs(k1, '123456|GetGPCode key ' + r_up), spec=all_of(
            ed(['log']), ps(rebuilt={'expect_log': [{'line': pat, 'file': 'neg.log'}]})))
        if want:
            expect_case('review r5 2: an added log line with a GUID, entry without its shape -> DIFF (r4: EXPECTED-DIFF)',
                        1, a, b, 'getgpcode', sub='neither the next kept line')
        else:
            expect_case('review r5 2: an added log line with a GUID, entry spelling its shape -> EXPECTED-DIFF (r4: DIFF)',
                        0, a, b, 'getgpcode', status='EXPECTED-DIFF')
    gsql = "INSERT INTO CmpAdded (a) VALUES ('%s')" % r_up
    for name, pat, want in (('f2d', r"INSERT INTO CmpAdded \(a\) VALUES \('<GUID\#1>'\)", 1),
                            ('f2d2', r"INSERT INTO CmpAdded \(a\) VALUES \('<GUID\#1:UNLUU>'\)", 0)):
        a, b = sql(name, b_fn=lambda es: es + [ev(es[0], gsql)], reb={'expect_sql_contains': [pat]})
        if want:
            expect_case('review r5 2: an added statement with a GUID, regex without its shape -> DIFF (r4: EXPECTED-DIFF)',
                        1, a, b, 'logitem', sub='1 added statement(s) without a declaring entry')
        else:
            expect_case('review r5 2: an added statement with a GUID, regex spelling its shape -> EXPECTED-DIFF (r4: '
                        'DIFF)', 0, a, b, 'logitem', status='EXPECTED-DIFF')

    def http(calls, wire):
        return lambda c: c.update(http={'mode': '200', 'stub': True, 'calls': list(calls), 'wire': list(wire)})

    def req(line, headers=SOD_HEADERS):
        return {'kind': '200', 'request_line': line, 'headers': headers, 'body_len': 0}

    def stub_log(a, k):
        with open(os.path.join(os.path.dirname(a), 'http-stub-requests.jsonl'), 'w', encoding='utf-8') as f:
            f.write('{"request_line": "test"}\n' * k)
    line7, rx7 = SOD_LINE.replace('sno=6', 'sno=7'), SOD_RX.replace('sno=6', 'sno=7')
    hdr = 'Accept: text/*\r\nX-Id: %s\r\n'
    cb_ = sod_calls(c3_headers=hdr % r_up, c2_object='/Sod/Sod.asp?sno=7')
    for name, decl_guid, want in (('f2b', '<GUID#1>', 1), ('f2b2', g_up, 0)):
        decl = declared(sod_calls(c3_headers=hdr % decl_guid, c2_object='/Sod/Sod.asp?sno=7'))
        a, b = run(name, 'getgpcode', fa=http(SOD_CALLS, [req(SOD_LINE)]), fb=http(cb_, [req(line7)]), spec=all_of(
            set_spec(http='200'), ed(['http']), ps(rebuilt={'expect_http': [rx7], 'expect_http_calls': decl})))
        stub_log(a, 2)
        if want:
            expect_case('review r5 2: expect_http_calls without the GUID shape of a call argument -> DIFF (r4: '
                        'EXPECTED-DIFF)', 1, a, b, 'getgpcode', sub='must be exactly its per_side expect_http_calls')
        else:
            expect_case('review r5 2: expect_http_calls spelling the GUID shape -> EXPECTED-DIFF (r4: DIFF)', 0, a, b,
                        'getgpcode', status='EXPECTED-DIFF')
    ha = SOD_HEADERS + [['X-Id', r_up]]
    hb = SOD_HEADERS + [['X-Id', r_low]]
    a, b = run('f2e', 'getgpcode', fa=http(SOD_CALLS, [req(SOD_LINE, ha)]),
               fb=http(sod_calls(c2_object='/Sod/Sod.asp?sno=7'), [req(line7, hb)]),
               spec=all_of(set_spec(http='200'), ed(['http']), ps(rebuilt={'expect_http': [rx7]})))
    stub_log(a, 2)
    expect_case('review r5 2: paired requests whose header GUID changed letter case -> DIFF (r4: EXPECTED-DIFF)', 1, a, b,
                'getgpcode', sub='header GUID format')
    # --- 3: expect_sql_absent on the raw decoded statement; the removed-statement predicate on the decoded text
    import re
    date_rx = re.compile(r"'(\d\d-\d\d-\d{4} \d\d:\d\d:\d\d)'")

    def dated(es):
        d = date_rx.search(es[0]['text']).group(1)
        t = ("declare @p1 int\nset @p1=180150003\ndeclare @p3 int\nset @p3=8\nexec sp_cursoropen @p1 output,"
             "N'SELECT a FROM CmpAdded WHERE a=''%s'' ',@p3 output\nselect @p1, @p3" % d)
        return es + [ev(es[0], t), ev(es[0], 'exec sp_cursorfetch 180150003,16,1,1'),
                     ev(es[0], 'exec sp_cursorclose 180150003')]
    a, b = run('f3a-probe', 'logitem')
    d = date_rx.search(read_json(os.path.join(b, 'sql.json'))['cases']['logitem'][0]['text']).group(1)
    a, b = sql('f3a', b_fn=dated, reb={'expect_sql_contains': [r"SELECT a FROM CmpAdded WHERE a='[^']*' "],
                                       'expect_sql_absent': [r"CmpAdded WHERE a='%s'" % re.escape(d)]})
    expect_case('review r5 3: expect_sql_absent found only in the raw decoded statement (the time is normalised '
                'elsewhere) -> DIFF (r4: EXPECTED-DIFF)', 1, a, b, 'logitem', sub='expect_sql_absent')
    cur = ("declare @p1 int\nset @p1=180150003\ndeclare @p3 int\nset @p3=8\nexec sp_cursoropen @p1 output,"
           "N'SELECT a FROM CmpAdded WHERE a=''cmpadded'' ',@p3 output\nselect @p1, @p3")
    fetch, close = 'exec sp_cursorfetch 180150003,16,1,1', 'exec sp_cursorclose 180150003'
    a, b = sql('f3b', a_fn=lambda es: es + [ev(es[0], cur), ev(es[0], fetch), ev(es[0], close)],
               reb={'expect_sql_absent': [r"CmpAdded WHERE a='cmpadded'"]})
    expect_case('review r5 3: a removed cursor statement, expect_sql_absent written as its decoded text -> EXPECTED-DIFF '
                '(r4: DIFF)', 0, a, b, 'logitem', status='EXPECTED-DIFF')
    # --- 4: expect_sql_rows (a kept cursor whose row count changed, as sec-settcode)
    def cur5(rows):
        return cur.replace('set @p3=8', 'set @p3=8\ndeclare @p5 int\nset @p5=%d' % rows)

    def kept(rows, fetches):
        return lambda es: es + [ev(es[0], cur5(rows))] + [ev(es[0], f, row_count=r) for f, r in fetches] + \
            [ev(es[0], close)]
    fa = kept(0, [(fetch, 0)])
    fb = kept(1, [('exec sp_cursorfetch 180150003,16,1,2', 1), (fetch, 0)])
    stmt = r"SELECT a FROM CmpAdded WHERE a='cmpadded' "
    a, b = sql('f4a', a_fn=fa, b_fn=fb, reb={'expect_sql_rows': [{'statement': stmt, 'rows': 1}]},
               orig={'expect_sql_rows': [{'statement': stmt, 'rows': 0}]})
    expect_case('review r5 4: a kept cursor, rows 0 -> 1, expect_sql_rows on both sides -> EXPECTED-DIFF (r4: refused)',
                0, a, b, 'logitem', status='EXPECTED-DIFF')
    a, b = sql('f4b', a_fn=fa, b_fn=fb, reb={'expect_sql_rows': [{'statement': stmt, 'rows': 1}]})
    expect_case('review r5 4: same, expect_sql_rows on the fixed side only -> DIFF (r4: refused)', 1, a, b, 'logitem',
                sub='on the other side')
    a, b = sql('f4c', a_fn=kept(1, [(fetch, 1)]), b_fn=lambda es: kept(1, [(fetch, 1)])(es) + [ev(es[0], add1)],
               reb={'expect_sql_rows': [{'statement': stmt, 'rows': 1}], 'expect_sql_contains': [ADD1_FULL]},
               orig={'expect_sql_rows': [{'statement': stmt, 'rows': 1}]})
    expect_case('review r5 4: expect_sql_rows for a statement whose row count did not change -> DIFF (r4: refused)', 1,
                a, b, 'logitem', sub='account(s) for no kept statement')
    a, b = sql('f4d', a_fn=fa, b_fn=fb, reb={'expect_sql_rows': [{'statement': stmt, 'rows': 2}]},
               orig={'expect_sql_rows': [{'statement': stmt, 'rows': 0}]})
    expect_case('review r5 4: expect_sql_rows with another row count than the fixed side has -> DIFF (r4: refused)', 1,
                a, b, 'logitem', sub='without a fully matching expect_sql_rows entry on the fixed side')
    # --- 5: expect_errors declared in "b" and in the label set: one 102 needs one, not two
    err = {'event': 'error_reported', 'db': 'ClanDB', 'error_number': 102, 'severity': 15,
           'message': "Incorrect syntax near 'ok'."}

    def inject(e):
        if e.get('text'):
            e['text'] = e['text'].replace("'cmpok'", "'cmp''ok'")
    a, b = run('f5', 'clan-ticket', spec=all_of(
        ed(['sql']), set_spec(per_side={
            'rebuilt': {'expect_sql_contains': [CT_FULL], 'expect_sql_absent': [r"values\('cmpok','CmpChar'"],
                        'expect_errors': [102]},
            'b': {'expect_errors': [102]}}),
        set_spec(reasons={'expect_errors': 'test: the fix raises 102'})))
    edit_sql(b, 'clan-ticket', inject)
    p = os.path.join(b, 'sql.json')
    j = read_json(p)
    j['cases']['clan-ticket'] = [dict(err)] + j['cases']['clan-ticket']
    write_json(p, j)
    expect_case('review r5 5: one 102 on the fixed side, expect_errors [102] in "b" and in "rebuilt" -> EXPECTED-DIFF '
                '(r4: DIFF, count doubled)', 0, a, b, 'clan-ticket', status='EXPECTED-DIFF')


def phase009_all(base):
    os.makedirs(WORK, exist_ok=True)
    phase009_compare_tests(base)
    phase009_coverage_tests(base)
    review_b2fffb9_tests(base)
    gaps_g1_g2_tests(base)
    review_d72db58_tests(base)
    review_4810bd3_tests(base)
    sql_none_tests(base)
    review_6545da0_tests(base)
    step3c_tool_tests(base)
    review_r3_tests(base)
    review_r4_gap_tests(base)
    review_r5_tests(base)
    phase009_runner_tests()


def main(argv):
    global TOOLS
    if len(argv) == 5 and argv[1] == '--tools' and argv[3:] == ['--group', '009'] and \
            os.path.isfile(os.path.join(argv[2], 'compare.py')):
        # Review of b2fffb9: the phase 009 compare / coverage groups and the review group, against another tooling
        # folder (compare.py, instance.py, coverage.py, pe_tables.py; two levels below the repo root, because
        # coverage.py finds server/ and build/ from its own folder). FAIL lines show what that tooling let pass.
        TOOLS = os.path.abspath(argv[2])
        print('--- phase 009 and review of b2fffb9 against the tooling in %s ---' % TOOLS)
        os.makedirs(WORK, exist_ok=True)
        phase009_compare_tests(argv[0])
        phase009_coverage_tests(argv[0])
        review_b2fffb9_tests(argv[0])
        gaps_g1_g2_tests(argv[0])
        review_d72db58_tests(argv[0])
        review_4810bd3_tests(argv[0])
        sql_none_tests(argv[0])
        review_6545da0_tests(argv[0])
        step3c_tool_tests(argv[0])
        review_r3_tests(argv[0])
        review_r4_gap_tests(argv[0])
        review_r5_tests(argv[0])
        shutil.rmtree(WORK, ignore_errors=True)
        print('negative tests: %d run, %d failed' % (len(results), results.count(False)))
        return 1 if results.count(False) else 0
    if len(argv) == 3 and argv[1] == '--tools' and os.path.isfile(os.path.join(argv[2], 'compare.py')):
        # Only the review-of-c40cd18 group, against another tooling folder (compare.py + instance.py).
        TOOLS = os.path.abspath(argv[2])
        print('--- review of c40cd18 against the tooling in %s ---' % TOOLS)
        review_c40cd18_tests(argv[0])
        shutil.rmtree(WORK, ignore_errors=True)
        print('negative tests: %d run, %d failed' % (len(results), results.count(False)))
        return 1 if results.count(False) else 0
    if len(argv) == 2 and argv[1] == '--only-009' and os.path.isdir(os.path.join(argv[0], 'A')):
        phase009_all(argv[0])
        shutil.rmtree(WORK, ignore_errors=True)
        print('negative tests: %d run, %d failed' % (len(results), results.count(False)))
        return 1 if results.count(False) else 0
    if len(argv) != 1 or not os.path.isdir(os.path.join(argv[0], 'A')):
        print(__doc__)
        return 2
    print('--- runner (no connection) ---')
    runner_tests()
    print('--- compare.py on edited copies of %s ---' % argv[0])
    compare_tests(argv[0])
    print('--- 006-02: compare.py on edited copies ---')
    new_compare_tests(argv[0])
    print('--- 006-02: runner (no connection) ---')
    new_runner_tests()
    print('--- review fixes: runner ---')
    review_runner_tests()
    print('--- review fixes: compare.py ---')
    review_compare_tests(argv[0])
    print('--- review fixes: coverage.py ---')
    review_coverage_tests(argv[0])
    print('--- 006-02 final round: compare.py (no_sql, unreachable, mask, runner death) ---')
    final_compare_tests(argv[0])
    print('--- 006-02 final round: coverage.py ---')
    final_coverage_tests(argv[0])
    print('--- review of c40cd18: false-pass paths (exemption kinds, mask, return_only, hex, expect_log, range) ---')
    review_c40cd18_tests(argv[0])
    print('--- 006-02 final round: runner killed mid-file, run.sh with a cases file outside the repo ---')
    final_runner_tests()
    print('--- phase 009: DLL pairs, expect_diff, expect_sql_*, per_side, coverage, run.sh --a / --b, PDB ---')
    phase009_all(argv[0])
    print('--- 006-02: run lock ---')
    lock_tests()
    print('--- capture marker checks (instance.py split-test, offline) ---')
    r = subprocess.run(PY + [os.path.join(HERE, 'instance.py'), 'split-test'], capture_output=True, text=True,
                       encoding='utf-8', errors='replace')
    print(r.stdout.rstrip())
    results.append(r.returncode == 0)
    n_fail = results.count(False)
    print('negative tests: %d run, %d failed' % (len(results), n_fail))
    return 1 if n_fail else 0


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main(sys.argv[1:]))
