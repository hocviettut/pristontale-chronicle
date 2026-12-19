"""Compare two runs of tools/compare-dll (phases 006-01, 006-02): run A vs run B, case by case.

Run: python -I -X utf8 tools/compare-dll/compare.py <run dir A> <run dir B> [<report dir>]

A run dir holds what run.sh writes for one side:
  cases.json                 copy of the cases file (must be identical in A and B)
  Database.json, Clan.json   dll-runner output (return value, buffers, log lines, http, stdout, rows)
  sql.json                   Extended Events capture split per case     } required when the runner
  rows-before.json, rows-after.json   table row counts                  } ran with markers (DB mode)

Input checks (any failure is a tool error, exit 2, never a MATCH):
- the cases file is valid (instance.validate_cases, incl. the 006-02 fields and the IP allow-list);
  A and B used the same cases file
- each runner output holds exactly the cases of its DLL, in file order, each once
- DB mode (runner "markers": true) on both sides or on neither; in DB mode sql.json and both row
  snapshots exist, sql.json's case order equals the runner's case list and its side tag matches
  the runner's marker side

For every case: MATCH, or DIFF with the first difference found, in this order: runner error
(always a DIFF, even the same error on both sides), timeout (always a DIFF), exception, return
value, buffers (text, GUID format, 4-byte view, pointer NULL / non-NULL, SYSTEMTIME, hex,
overflow), log lines, stdout, HTTP (hook calls and the requests the stub received), SQL events
(event, database, text or message, error number, severity, result, row count), then the case's
expectations on each side ("expectation": expect_return, expect_range, expect_buffers,
expect_http, expect_stdout, expect_log, and for "main_path": true no SQL error outside
expect_errors, expect_rows). Then run-level checks: change of row count per
table (after - before), Extended Events loss, SQL events outside case markers, config values.

Main path (006-02): "main_path": true passes on a side only if the return check passes
(expect_return, or "ignore": ["return"] + expect_range for an undefined / random return), there is
no exception, and the run has the database capture; then either
- a SQL main path: no SQL error outside expect_errors, expect_rows met, and at least one completed
  SQL event or a non-zero expect_rows change (an all-zero expect_rows alone is no evidence), or
- "no_sql": "<reason>": 0 SQL events of any kind in the case, and at least one positive evidence
  that passed: expect_buffers (normalised text or hex of an out / buf argument), expect_http (a
  request line that reached the stub fully matches the regex), a "ptr" view argument reading <PTR>,
  expect_stdout (exact), expect_log (a normalised log line fully matches the regex), or
  return_only (an export without arguments whose return is its only output: the return check).
Rules added after the review of c40cd18 (instance.validate_cases): an expect_range of 2^31 values or
more needs "reasons": {"expect_range"} and is never return_only evidence; return_only only for the
allow-listed exports (instance.RETURN_ONLY_EXPORTS); hex evidence must differ from the buffer's own
init / fields bytes and be 2+ bytes long (else "reasons": {"expect_buffers"}); expect_log must hold the
export name or a 6+ character literal beyond "<HHMMSS>|" and must not match log-shaped probe lines;
an export without a provable main path is declared in "main_path_exempt" with a kind.

Runner process death (006-02 1e): run.sh writes <Dll>.died when dll-runner ended with a non-zero
exit other than a refusal (3) or the outer time limit. The runner writes each case as it finishes,
so its truncated output still holds the finished cases: the case that was running and every later
case of that DLL are a DIFF "runner process ended". A truncated output without the .died file is a
tool error.
Phase 009 (DLL pairs, intended differences, per-side assertions):
- run.sh writes <side>/side.json: the side's DLL label (original | baseline-006 | rebuilt), the runner
  side type, and per DLL its repo path and SHA-256. compare.py checks it against the runner output
  (runner side type, dll_sha256 of the loaded copy) and records both sides in the report. The run's
  pair is "<label A>-<label B>". A cases file that uses expect_diff or a label-keyed per_side needs it
  (tool error without it).
- "expect_diff": {"fields", "fix", "reason", "pairs"}: for a listed pair, each listed field (exception,
  return, out, log, stdout, http, sql, rows) must differ after normalisation and every other field must
  match; then the case is EXPECTED-DIFF (not MATCH, not DIFF; exit 0). A listed field that is equal
  ("expected difference not seen") or an unlisted field that differs is a DIFF. Runner error, timeout
  and runner death stay DIFF. Without a capture (no database) sql / rows never differ, so a listed sql
  or rows is "not seen". For other pairs expect_diff has no effect. "rows" compares the change of the
  case's top-level expect_rows tables; the run-level "row count change per table" DIFF is excused only
  when the per-table A / B difference equals exactly the sum the EXPECTED-DIFF "rows" cases account for
  (and the same tables exist on both sides); a main path never passes on an EXPECTED-DIFF case.
- "expect_sql_contains" / "expect_sql_absent" (regex or list): searched in the side's SQL event texts
  after the same normalisation as the comparison (mask, low32, time / GUID / temp tokens); absent also
  searches error messages. Both fail without a capture.
- "per_side": {"a" | "b" | "<label>": {assertions}}: expect_return, expect_range, expect_rows (keys
  null at the top level: counted, asserted here), expect_buffers, expect_http, expect_stdout,
  expect_log, expect_sql_contains, expect_sql_absent, expect_exception, expect_errors,
  expect_sql_literal, evaluated only on the side named by its run letter or DLL label; their failures
  are expectation DIFFs prefixed "per_side <side>:".
- 009 Step 2 (tool gaps G1 / G2), per_side keys relative to the other side of an active expect_diff pair (not
  evaluated in any other run): "expect_log_absent" (list of regexes): no log line of this side matches (searched
  in the raw and the normalised text), and each regex must match a log line of the other side in the same case,
  else DIFF "absent line never present on the other side"; "expect_http_none": true: this side made no HTTP call
  (no call, no request at the stub; checked in any run whose side the set names, where it replaces the "request
  reached the stub" check of the case's "http" mode) and, inside an active pair, a request of the other side
  reached the stub. Both count as the fixed side's assertion of their field (log / http).
- 009 Step 2 log rule: with "log" listed for the active pair, the fixed side's log (files and normalised lines, as
  compared) must be the other side's log minus the lines its per_side expect_log_absent regexes find, plus lines
  that fully match its per_side expect_log regexes, order otherwise kept; an empty line is allowed only directly
  after such an added line (DefaultLogPrint ends its text with a second "\\r\\n"). Anything else is a DIFF
  "unexpected log change on the fixed side". expect_log may be a list of regexes (each must match a line).
  Tightened after the review of d72db58 (log_change_problem): each expect_log_absent entry removes exactly one
  line and each expect_log entry adds exactly one line, both consumed in list order; an expect_log entry may not
  match a line of the other side; with a log spanning several files every expect_log entry names its file
  ({"file", "line"}); kept lines keep their GUID format; one empty line per added line, same file. With "http"
  listed, the fixed side's stub request lines are exactly its per_side expect_http list, in order
  (http_change_problem), or none with expect_http_none.
- "expect_out_unchanged": [arg indexes] (top level or per_side): each out / buf buffer, as captured after the call,
  is byte for byte the buffer the runner filled before it (zero fill, init, fields; whole size), with no GUID or
  secret masked in it and its canary intact.
- "expect_log" entry {"line_exact": "", "file": "<name>"} ("after" optional): an empty log line of that file (a bare
  "\r\n"), one entry per line like any other entry; only in the per_side set of the fixed side of an expect_diff
  with "log" in its fields (an added line of the log delta), and never counted as evidence on its own.
- "expect_sql_none": true at the top level or per_side without expect_diff (absolute): as below, and the SQL
  capture of the run is proven live for the case's DLL (a case of that DLL on that side has a completed event).
- "expect_sql_none": true (per_side, needs "sql" in expect_diff fields): this side's capture exists and holds zero
  SQL events for the case (checked in any run naming the side; no capture is a failure, never a pass), and inside
  an active pair the other side has at least one completed SQL event. Counts as the fixed side's "sql" assertion.
Review of b2fffb9 (false passes closed):
- expect_sql_absent fails on a side without a completed SQL event (unless the same set also holds
  expect_sql_contains / expect_sql_literal), and it searches the raw texts and messages as well as the
  normalised ones (a mask, low32 or a token never hides the literal).
- expect_diff is valid only if the fixed side of every listed pair (its second label = run side B)
  asserts every listed field absolutely in per_side (instance.validate_expect_diff_assertions); "rows"
  needs numbers on both sides. On an accepted difference the fixed side has no exception unless
  "exception" is listed, and no SQL error outside its own per_side expect_errors.
- "expect_exception": null (no exception) or the code ("0xC00000FD"), compared case-insensitively.
- "expect_sql_literal": [{"arg": i} | {"text": "..."}, "part", "plain" + "reason"]: the string with every
  quote doubled must be a literal (or, "part": true, part of one) of the side's raw SQL texts. In a wrapper
  RPC (exec sp_cursoropen / sp_prepexec / sp_executesql ...) only the literals of the decoded statement
  count, never the wrapper literal's own body.
- The run-level row excuse sums the declared per_side numbers (B - A), never the observed changes.
- A main path fails on a side if a null top-level expect_rows key is not asserted for that side in this
  run (per_side by its letter or its label).
- side.json paths must be the label's build (original server/<Dll>.dll.goc, baseline-006
  build/dll-006/<Dll>/<Dll>.dll, rebuilt build/dll/<Dll>/<Dll>.dll); negative_tests.py may set
  CMPDLL_TEST_SIDE_PATHS=1 to accept negtest/<label>/<Dll>.dll, which the report records. report.json
  carries "report_format": 2 and always "pair" (null without side.json); coverage.py ignores a report of
  this format whose pair is not original-rebuilt.
Writes report.txt and report.json into the report dir (default: parent of run dir A).
Exit code: 0 all MATCH or EXPECTED-DIFF, 1 any DIFF, 2 tool / input error.

Noise normalisation (both sides alike), so the self-tests (A and B the same DLL) give 0 DIFF.
Time values are recognised only inside the case's own window [t_start - 3 s, t_end + 3 s]
(runner clock, local time); anything else stays literal and is compared:
- the runner's temp folder (its exact path, read from the runner output) -> <TMP>; a path in
  front of it is kept
- log line prefix "HHMMSS|" (valid time of day inside the window) -> "<HHMMSS>|"
- date-time literals inside the window -> <NOW:format>, the format kept in the token
- per case "now_offsets": [seconds...]: a date-time or epoch equal to the window shifted by one
  listed offset -> <NOW+Ns:format> / <NOW_EPOCH+Ns> (only those offsets, only that shifted window)
- 10-digit epoch values and 4-byte buffer values inside the window -> <NOW_EPOCH>
- the case's date (YYYYMMDD) in log file names only -> <DATE>
- GUIDs: numbered per run side by the runner (<GUID#n:SHAPE>), renumbered per case before anything is
  compared (localize_guids): within a case the n-th new GUID is <GUID#n>, in the order the case's output
  is read (its runner record with keys sorted, then its SQL events); a GUID first seen in an earlier case
  is <GUID#<that case id>.<its number there>>. The number and the shape are compared. A declared item
  (expect_buffers text, expect_http_calls, an added log line, an added SQL statement, expect_sql_rows) spells the
  shape: <GUID#n:SHAPE> (in a regex the "#" may be escaped)
- ADO server-cursor handles (sp_cursor* first argument, "set @p1=<number>") -> <N>, except 0
  (a failed open) which stays 0
- per case "low32": [regex]: only the low 32 bits of group 1 are compared
- per case "ignore": ["return" | "buffers" | "hex" | "log" | "sql" | "http" | "stdout"]
- per case "mask": [{"field": "sql" | "log", "regex", "reason"}]: in that field only, the text of
  capture group 1 of every match becomes <MASK> on both sides (before the rules above); the rest of
  the field stays compared. A match whose group 1 is the whole field text or the whole match,
  reaches the start or the end of the field, or hides more than 256 bytes ("&#N;" = one byte) is a
  tool error; the regex needs 2+ literal characters directly before and after group 1.
- elapsed time and the DLL load log (D014 config lines) are not compared

Known limits (the tool is frozen after round 5 of its review; these are not checked):
- a preset buffer (SYSTEMTIME) declared by expect_buffers: only its canary is checked after the declared part,
  not the bytes after it (its fill is not modelled), and expect_out_unchanged refuses it;
- an added or removed server cursor: only its consistency is checked (an opened cursor ends with its
  sp_cursorclose, a failed open has no follow-up), not how many fetches it makes, nor whether a follow-up's
  handle is the handle its open returned (follow-ups are grouped by position after the open);
- sp_cursorprepexec / sp_cursorexecute: their follow-ups are not grouped with them (only sp_cursoropen's are);
- which WinInet connection or request handle a stub request was sent through: requests are paired by request
  line and order, and the HttpOpenRequestA that sends is found by call order, not by handle.
"""
import datetime
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I does not add the script folder
sys.dont_write_bytecode = True   # no __pycache__ in tools/ (the password scanner reads every file)
import instance   # noqa: E402  (validate_cases, runner_order, CaseError: one rule for all tools)

SLACK = 3   # seconds around the case's t_start..t_end
GUID_TOKEN = re.compile(r'<GUID#([^:<>#]+):([NULM]{5})>')   # runner: digits; localize_guids: digits or <id>.<n>
RUNNER_GUID = re.compile(r'<GUID#(\d+):([NULM]{5})>')
TIME_PREFIX = re.compile(r'^([01]\d|2[0-3])([0-5]\d)([0-5]\d)\|')
DATETIME_RX = re.compile(r'(?<!\d)(\d{4})-(\d{2})-(\d{2})([ T])(\d{2}):(\d{2}):(\d{2})(\.\d+)?(?!\d)')
DATETIME_MDY_RX = re.compile(r'(?<!\d)(\d{2})-(\d{2})-(\d{4})([ T])(\d{2}):(\d{2}):(\d{2})(\.\d+)?(?!\d)')
EPOCH_RX = re.compile(r'(?<!\d)(1\d{9})(?!\d)')
CURSOR_RX = re.compile(r'(?i)(sp_cursor\w*\s+)(\d+)')
# Only @p1 (the cursor handle of sp_cursoropen) is noise; @p3 / @p4 (scroll / concurrency options)
# and @p5 (row count) are real results and stay compared. 0 = a failed open: kept (nit 10).
SETP_RX = re.compile(r'(?i)(set\s+@p1\s*=\s*)(-?\d+)')
# The RPCs whose @p1 output is a server cursor / prepared statement handle.
HANDLE_RPC_RX = re.compile(r'(?i)\bexec\s+sp_(cursoropen|cursorprepexec|cursorprepare|prepexec|prepare)\b')
COMPLETED_EVENTS = ('sql_batch_completed', 'rpc_completed')
# Review of b2fffb9, finding 6: negative_tests.py sets this to "1" to accept side.json paths
# "negtest/<label>/<Dll>.dll"; the report then says "side_path_override": true and coverage.py ignores it.
TEST_SIDE_PATHS_ENV = 'CMPDLL_TEST_SIDE_PATHS'
REPORT_FORMAT = 2   # report.json "report_format": 2 = always carries "pair" (review of b2fffb9)


class ToolError(Exception):
    pass


class Window:
    """Time window of one case: [t_start - SLACK, t_end + SLACK], epoch seconds, plus the case's
    listed now_offsets (each one a window shifted by that many seconds)."""

    def __init__(self, t_start, t_end, offsets=()):
        if not isinstance(t_start, int) or not isinstance(t_end, int) or t_end < t_start:
            raise ToolError('bad t_start / t_end %r %r' % (t_start, t_end))
        self.lo, self.hi = t_start - SLACK, t_end + SLACK
        self.offsets = list(offsets)

    def contains(self, t):
        return self.lo <= t <= self.hi

    def label(self, t):
        """'' for now, '+Ns' for a listed offset, None otherwise."""
        if self.contains(t):
            return ''
        for off in self.offsets:
            if self.contains(t - off):
                return '%+ds' % off
        return None

    def tod_ok(self, h, m, s):
        """Local time of day h:m:s falls inside the window (window may cross midnight)."""
        for day in {datetime.date.fromtimestamp(self.lo), datetime.date.fromtimestamp(self.hi)}:
            t = datetime.datetime(day.year, day.month, day.day, h, m, s).timestamp()
            if self.contains(t):
                return True
        return False

    def dates(self):
        return {datetime.datetime.fromtimestamp(t).strftime('%Y%m%d') for t in (self.lo, self.hi)}


def norm(s, win, tmps=()):
    if s is None:
        return None
    for t in tmps:   # nit 10: the runner's own temp folder, exact (case-insensitive)
        if t:
            s = re.sub(re.escape(t), '<TMP>', s, flags=re.I)
    m = TIME_PREFIX.match(s)
    if m and win.tod_ok(int(m.group(1)), int(m.group(2)), int(m.group(3))):
        s = '<HHMMSS>|' + s[m.end():]
    s = GUID_TOKEN.sub(lambda m: '<GUID#%s>' % m.group(1), s)

    def fmt_token(m, ymd):
        if ymd:
            y, mo, d, sep, hh, mi, ss, frac = m.groups()
            fmt = 'YYYY-MM-DD%shh:mm:ss' % sep
        else:
            mo, d, y, sep, hh, mi, ss, frac = m.groups()
            fmt = 'MM-DD-YYYY%shh:mm:ss' % sep
        try:
            t = datetime.datetime(int(y), int(mo), int(d), int(hh), int(mi), int(ss)).timestamp()
        except ValueError:
            return m.group(0)
        lab = win.label(t)
        if lab is None:
            return m.group(0)
        if frac:
            fmt += '.' + 'f' * (len(frac) - 1)
        return '<NOW%s:%s>' % (lab, fmt)
    s = DATETIME_RX.sub(lambda m: fmt_token(m, True), s)
    s = DATETIME_MDY_RX.sub(lambda m: fmt_token(m, False), s)

    def epoch(m):
        lab = win.label(int(m.group(1)))
        return m.group(0) if lab is None else '<NOW_EPOCH%s>' % lab
    s = EPOCH_RX.sub(epoch, s)
    s = CURSOR_RX.sub(lambda m: m.group(1) + ('0' if int(m.group(2)) == 0 else '<N>'), s)
    if HANDLE_RPC_RX.search(s):   # review fix 11: only where @p1 is the cursor / statement handle
        s = SETP_RX.sub(lambda m: m.group(1) + ('0' if int(m.group(2)) == 0 else '<N>'), s)
    return s


def norm_file(name, win):
    for d in win.dates():
        name = name.replace(d, '<DATE>')
    return name


def guid_shapes(s):
    return [m.group(2) for m in GUID_TOKEN.finditer(s or '')]


NORM_GUID = re.compile(r'<GUID#([^:<>#]+)>')
PATTERN_GUID = re.compile(r'<GUID\\?#[^<>]*?:([NULM]{5})>')   # a shape spelled in a declared regex or text


def keep_shapes(normed, raw):
    """Round 5: a normalised text with each <GUID#n> given back the shape it has in the raw text
    (<GUID#n:SHAPE>), so a declared item pins the GUID format. Unchanged when the counts differ."""
    shapes = guid_shapes(raw)
    toks = NORM_GUID.findall(normed or '')
    if not shapes or len(toks) != len(shapes):
        return normed
    it = iter(shapes)
    return NORM_GUID.sub(lambda m: '<GUID#%s:%s>' % (m.group(1), next(it)), normed)


def declared_shapes_ok(pattern, raw):
    """Round 5: a declared regex / text spells the shape of every GUID of the item it declares (same count, same
    letter case where it is not a digit)."""
    return shapes_compatible(PATTERN_GUID.findall(pattern or ''), guid_shapes(raw))


def shapes_compatible(a, b):
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        for cx, cy in zip(x, y):
            if 'N' in (cx, cy):
                continue
            if cx != cy:
                return False
    return True


def load_json(path, required=True):
    if not os.path.exists(path):
        if required:
            raise ToolError('missing %s' % path)
        return None
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def load_spec(da, db):
    sa, sb = load_json(os.path.join(da, 'cases.json')), load_json(os.path.join(db, 'cases.json'))
    if sa != sb:
        raise ToolError('A and B used different cases files')
    try:
        listed = instance.validate_cases(sa)
    except instance.CaseError as e:
        raise ToolError(str(e))
    spec = {}
    for c in sa['cases']:
        o = {
            'dll': c['dll'], 'export': c.get('export'), 'ignore': set(c.get('ignore', [])),
            'low32': [re.compile(p) for p in c.get('low32', [])], 'now_offsets': c.get('now_offsets', []),
            'ret': c.get('ret', 'i32'), 'main_path': bool(c.get('main_path')),
            'expect_errors': c.get('expect_errors', []), 'http': c.get('http'),
            'no_sql': bool(c.get('no_sql')), 'return_only': bool(c.get('return_only')),
            'ptr_args': [i for i, a in enumerate(c.get('args') or []) if isinstance(a, dict) and a.get('view') == 'ptr'],
            'mask': {f: [re.compile(m['regex']) for m in c.get('mask', []) if m['field'] == f]
                     for f in instance.MASK_FIELDS},
            'expect_diff': c.get('expect_diff'), 'rows_always': False}
        o.update(assertion_opt(c, c))
        # Phase 009: per-side assertion sets; same case options, only that set's assertions, no main path.
        o['per_side'] = [(sel, dict(o, **assertion_opt(a, c), main_path=False, no_sql=False, return_only=False,
                                    ptr_args=[], http=None, rows_always=True, per_side=[]))
                         for sel, a in (c.get('per_side') or {}).items()]
        spec[c['id']] = o
    return listed, spec, instance.runner_order(sa)


def _rx_list(v):
    return [re.compile(x) for x in ([v] if isinstance(v, str) else (v or []))]


def _log_entries(v):
    """expect_log: a regex, or a list of regexes and {"line": <regex>, "file": <log file, dates as <DATE>>,
    "after": <regex of the kept line the added line follows>} ("file" and "after" optional): [(file, regex, after)]."""
    return [(x.get('file'), re.compile(x['line'] if 'line' in x else re.escape(x['line_exact'])),
             re.compile(x['after']) if x.get('after') else None)
            if isinstance(x, dict) else (None, re.compile(x), None)
            for x in ([v] if isinstance(v, (str, dict)) else (v or []))]


def assertion_opt(src, case):
    """The absolute assertions of a case's top level or of one per_side entry (phase 009; expect_exception,
    expect_sql_literal and the per-side expect_errors since the review of b2fffb9)."""
    lits = src.get('expect_sql_literal')
    return {'expect_return': src.get('expect_return'), 'has_expect_return': 'expect_return' in src,
            'has_expect_exception': 'expect_exception' in src, 'expect_exception': src.get('expect_exception'),
            'expect_sql_literal': instance.sql_literal_list(lits, case, 'case %r' % case.get('id')) if lits else [],
            'side_expect_errors': src.get('expect_errors') if src is not case else None,
            'expect_range': src.get('expect_range'), 'expect_rows': src.get('expect_rows', {}),
            'expect_buffers': {int(k): v for k, v in (src.get('expect_buffers') or {}).items()},
            'expect_http': _rx_list(src.get('expect_http')),   # 009 Step 2: a regex or a list of regexes
            'expect_stdout': src.get('expect_stdout'),
            'expect_log': _log_entries(src.get('expect_log')),   # 009 Step 2: [(file or None, regex)]
            'expect_sql_contains': _rx_list(src.get('expect_sql_contains')),
            'expect_sql_absent': _rx_list(src.get('expect_sql_absent')),
            'expect_sql_rows': [(re.compile(x['statement']), x['rows']) for x in (src.get('expect_sql_rows') or [])],
            'expect_log_absent': _rx_list(src.get('expect_log_absent')),
            'expect_http_none': src.get('expect_http_none') is True,
            'expect_sql_none': src.get('expect_sql_none') is True,
            'expect_http_calls': list(src.get('expect_http_calls') or []),
            'expect_out_unchanged': {k: (instance.assembled_bytes(case['args'][k]) or b'').hex()
                                     for k in (src.get('expect_out_unchanged') or [])},
            'arg_fill': {k: (instance.assembled_bytes(x) or b'').hex() for k, x in enumerate(case.get('args') or [])
                         if isinstance(x, dict) and x.get('type') in ('out', 'buf') and not x.get('preset')
                         and x.get('view') != 'ptr'}}


def load_truncated(path):
    """Runner output of a process that ended early: the header (up to "cases": [) and every case
    object written before the end; no trailer. Returns the data with "stray_wire": [] (the trailer
    was never written). Raises ToolError if the header is incomplete."""
    with open(path, encoding='utf-8', errors='strict') as f:
        text = f.read()
    key = '"cases": [\n'
    i = text.find(key)
    if i < 0:
        raise ToolError('%s: runner output has no complete header: the process ended before any case' % path)
    try:
        data = json.loads(text[:i] + '"cases": []}')
    except ValueError as e:
        raise ToolError('%s: runner output header unreadable: %s' % (path, e))
    dec, pos, cases = json.JSONDecoder(), i + len(key), []
    while True:
        while pos < len(text) and text[pos] in ' \r\n\t,':
            pos += 1
        if pos >= len(text) or text[pos] != '{':
            break
        try:
            obj, pos = dec.raw_decode(text, pos)
        except ValueError:
            break   # a case object cut in the middle: not finished
        cases.append(obj)
    data['cases'] = cases
    data['stray_wire'] = []
    return data


def load_run(d, listed):
    run = {'cases': {}, 'markers': None, 'marker_side': None, 'tmp': {}, 'config': {}, 'stray': {}, 'sha': {},
           'died': {}}
    for kind in instance.DLL_KINDS:
        want = [i for i, k in listed if k == kind]
        died_file = os.path.join(d, kind + '.died')
        out_file = os.path.join(d, kind + '.json')
        if os.path.exists(died_file):
            # 006-02 1e: the runner process ended early (run.sh recorded its exit code).
            with open(died_file, encoding='utf-8') as f:
                why = f.read().strip() or 'exit code unknown'
            if not os.path.exists(out_file):
                raise ToolError('%s: %s runner ended (%s) before writing any output' % (d, kind, why))
            try:
                data = load_json(out_file)
                raise ToolError('%s: %s.died exists but %s.json is complete' % (d, kind, kind))
            except ValueError:
                data = load_truncated(out_file)
        else:
            try:
                data = load_json(out_file, required=bool(want))
            except ValueError as e:
                raise ToolError('%s: unreadable (truncated output without %s.died?): %s' % (out_file, kind, e))
        if data is None:
            continue
        if data.get('dll') != kind:
            raise ToolError('%s/%s.json: dll is %r' % (d, kind, data.get('dll')))
        got = [c.get('id') for c in data.get('cases', [])]
        if len(set(got)) != len(got):
            raise ToolError('%s/%s.json: duplicate case id' % (d, kind))
        if os.path.exists(died_file):
            if got != want[:len(got)] or len(got) >= len(want):
                raise ToolError('%s/%s.json: died runner output holds %s, not a prefix of %s'
                                % (d, kind, got, want))
            run['died'][kind] = {'why': why, 'running': want[len(got)], 'not_run': want[len(got) + 1:]}
        elif got != want:
            raise ToolError('%s/%s.json: cases %s, expected %s (missing %s, unexpected %s)'
                            % (d, kind, got, want, [i for i in want if i not in got], [i for i in got if i not in want]))
        for flag in ('markers', 'marker_side'):
            if run[flag] is None:
                run[flag] = data.get(flag)
            elif run[flag] != data.get(flag):
                raise ToolError('%s: Database.json and Clan.json disagree on %s' % (d, flag))
        run['tmp'][kind] = data.get('tmp_dir') or ''
        if 'stray_wire' not in data or 'dll_sha256' not in data:
            raise ToolError('%s/%s.json: no "stray_wire" / "dll_sha256": made by an older runner, re-run it' % (d, kind))
        run['stray'][kind] = data['stray_wire']
        run['sha'][kind] = data['dll_sha256']
        run.setdefault('runner_side', {})[kind] = data.get('side')
        run['config'][kind] = data.get('config')
        for c in data['cases']:
            c['_dll'] = kind
            run['cases'][c['id']] = c
    if run['markers'] not in (True, False) or not run['marker_side']:
        # Older runner output (before the review fixes): shape-only GUID tokens, unchecked markers.
        raise ToolError('%s: runner output without "markers" / "marker_side": made by an older runner, re-run it' % d)
    load_side(run, d)
    run['sql'] = run['rows_before'] = run['rows_after'] = None
    if run['markers']:
        run['sql'] = load_json(os.path.join(d, 'sql.json'))
        run['rows_before'] = load_json(os.path.join(d, 'rows-before.json'))
        run['rows_after'] = load_json(os.path.join(d, 'rows-after.json'))
    return run


def load_side(run, d):
    """Phase 009: <side dir>/side.json written by run.sh: {"label", "runner_side", "dlls": {"<Dll>":
    {"path", "sha256"}}}. Checked against every runner output of the side: same runner side type and
    the SHA-256 of the DLL copy the runner loaded equal to the recorded file's. Without it (runs made
    before phase 009, or by hand) the label is None and the run has no pair."""
    run['label'], run['side_info'], run['side_path_override'] = None, None, False
    p = os.path.join(d, 'side.json')
    if not os.path.exists(p):
        return
    s = load_json(p)
    label = s.get('label') if isinstance(s, dict) else None
    if label not in instance.SIDE_LABELS:
        raise ToolError('%s: label %r is not one of %s' % (p, label, instance.SIDE_LABELS))
    want_type = 'original' if label == 'original' else 'rebuilt'
    if s.get('runner_side') != want_type:
        raise ToolError('%s: runner_side %r for label %r (expected %r)' % (p, s.get('runner_side'), label, want_type))
    dlls = s.get('dlls')
    if not isinstance(dlls, dict):
        raise ToolError('%s: no "dlls"' % p)
    override = os.environ.get(TEST_SIDE_PATHS_ENV) == '1'
    for kind, sha in sorted(run['sha'].items()):
        rec = dlls.get(kind)
        if not isinstance(rec, dict) or not isinstance(rec.get('sha256'), str) or not rec.get('path'):
            raise ToolError('%s: no path / sha256 for %s' % (p, kind))
        # Review of b2fffb9, finding 6: the recorded path is the one run.sh uses for that label.
        want_path = instance.SIDE_PATHS[label].format(dll=kind)
        got_path = str(rec['path']).replace('\\', '/')
        if got_path != want_path:
            if not (override and got_path == 'negtest/%s/%s.dll' % (label, kind)):
                raise ToolError('%s: %s path %r is not the %s build %r' % (p, kind, rec['path'], label, want_path))
            run['side_path_override'] = True
        if run['runner_side'].get(kind) != want_type:
            raise ToolError('%s/%s.json: runner side %r, side.json says %r (%s)'
                            % (d, kind, run['runner_side'].get(kind), want_type, label))
        if rec['sha256'].lower() != (sha or '').lower():
            raise ToolError('%s: %s %s SHA-256 %s, but the runner loaded %s' % (p, label, rec['path'], rec['sha256'], sha))
    run['label'], run['side_info'] = label, {'label': label, 'runner_side': want_type,
                                             'dlls': {k: {'path': v.get('path'), 'sha256': v.get('sha256')}
                                                      for k, v in sorted(dlls.items()) if isinstance(v, dict)}}


def localize_guids(run, order):
    """Third review of the compare tool: the runner numbers GUIDs per run side, so a GUID that an earlier case
    made on one side only (e.g. a login the fix refuses) shifts every later number on that side. Renumbered per
    case, in place: the n-th GUID first seen in the case -> <GUID#n:SHAPE> (read in a fixed order: the runner
    record with keys sorted, then the case's SQL events), a GUID first seen in an earlier case P where it was
    number k -> <GUID#P.k:SHAPE> (the cross-case relation stays compared)."""
    first = {}

    def walk(x, sub):
        if isinstance(x, str):
            return RUNNER_GUID.sub(sub, x)
        if isinstance(x, list):
            return [walk(y, sub) for y in x]
        if isinstance(x, dict):
            return {k: walk(x[k], sub) for k in sorted(x)}
        return x
    for cid in order:
        local = {}

        def sub(m, cid=cid, local=local):
            n = m.group(1)
            if n not in local:
                if n in first:
                    local[n] = '%s.%s' % first[n]
                else:
                    local[n] = str(1 + sum(1 for v in local.values() if '.' not in v))
            return '<GUID#%s:%s>' % (local[n], m.group(2))
        if cid in run['cases']:
            run['cases'][cid] = walk(run['cases'][cid], sub)
        if run['sql'] is not None and isinstance(run['sql'].get('cases', {}).get(cid), list):
            run['sql']['cases'][cid] = walk(run['sql']['cases'][cid], sub)
        for n, v in local.items():
            if '.' not in v:
                first[n] = (cid, v)


def check_sql(run, d, order):
    s = run['sql']
    if s is None:
        return
    if sorted(s.get('died') or []) != sorted(run['died']):
        raise ToolError('%s/sql.json: died runners %s, runner outputs say %s' % (d, s.get('died'), sorted(run['died'])))
    if run['died']:
        # 1e: a died DLL's cases stop at the running one (which may or may not have begun).
        gone = {c for x in run['died'].values() for c in x['not_run']}
        running = {x['running'] for x in run['died'].values()}
        need = [c for c in order if c not in gone and c not in running]
        got = s.get('order') or []
        ok = ([c for c in got if c not in running] == need and set(got) <= set(need) | running
              and sorted(s.get('cases', {})) == sorted(got) and got == [c for c in order if c in got])
        if not ok:
            raise ToolError('%s/sql.json: case order %s does not fit the runner case list %s with died runners %s'
                            % (d, got, order, run['died']))
    elif s.get('order') != order or sorted(s.get('cases', {})) != sorted(order):
        raise ToolError('%s/sql.json: case order %s differs from the runner case list %s' % (d, s.get('order'), order))
    if s.get('side') != run['marker_side']:
        raise ToolError('%s/sql.json: side %r, runner marker side %r' % (d, s.get('side'), run['marker_side']))
    bad = sorted(c for c, v in (s.get('cases') or {}).items() if not isinstance(v, list))
    if bad:   # third review: a case entry that is not a list would read as "no capture" further on
        raise ToolError('%s/sql.json: case(s) %s: the entry is not a list of events' % (d, bad[:5]))


def apply_low32(rules, s):
    """Cases file "low32": regexes whose group 1 is a decimal number printed from 64 bits of which
    only the low 32 are defined (e.g. %I64d fed a 4-byte int): keep the low 32 bits only."""
    if s is None:
        return s
    for rx in rules:
        s = rx.sub(lambda m: m.group(0)[:m.start(1) - m.start(0)] + '%d<low32>' % (int(m.group(1)) & 0xFFFFFFFF)
                   + m.group(0)[m.end(1) - m.start(0):], s)
    return s


def apply_mask(rules, s):
    """Cases file "mask" for one field: capture group 1 of every match -> <MASK>. Narrow by rule:
    a match whose group 1 is the whole match (no compared context around it) or the whole field
    text is a tool error (validate_cases already refuses regexes that do so on probe texts)."""
    if s is None or not rules:
        return s
    for rx in rules:
        def sub(m, s=s):
            if m.group(1) is None:
                return m.group(0)
            if m.group(1) == s or m.group(1) == m.group(0):
                raise ToolError('mask %r: group 1 is the whole match or the whole field text: not narrow' % rx.pattern)
            # Review of c40cd18, finding 3: group 1 never touches the start or end of the field and hides
            # at most MASK_CAP bytes ("&#N;" escapes count as one byte).
            if m.start(1) == 0 or m.end(1) == len(s):
                raise ToolError('mask %r: group 1 reaches the start or end of the field text: not narrow' % rx.pattern)
            if instance.mask_bytes(m.group(1)) > instance.MASK_CAP:
                raise ToolError('mask %r: group 1 hides %d bytes (> %d): not narrow'
                                % (rx.pattern, instance.mask_bytes(m.group(1)), instance.MASK_CAP))
            return m.group(0)[:m.start(1) - m.start(0)] + '<MASK>' + m.group(0)[m.end(1) - m.start(0):]
        s = rx.sub(sub, s)
    return s


def short(v, n=160):
    s = json.dumps(v, ensure_ascii=True) if not isinstance(v, str) else v
    return s if len(s) <= n else s[:n] + '...(%d chars)' % len(s)


def first_text_diff(a, b):
    n = min(len(a), len(b))
    for i in range(n):
        if a[i] != b[i]:
            return i
    return n


def ctx(s, i, w=70):
    lo = max(0, i - w)
    return ('...' if lo else '') + s[lo:i + w] + ('...' if i + w < len(s) else '')


def first_list_diff(what, la, lb):
    for i in range(max(len(la), len(lb))):
        xa = la[i] if i < len(la) else None
        xb = lb[i] if i < len(lb) else None
        if xa != xb:
            return '%s %d' % (what, i + 1), xa, xb
    return None


def sql_key(e, n):
    return (e.get('event'), e.get('db'), n(e.get('text') if e.get('event') != 'error_reported' else e.get('message')),
            e.get('error_number'), e.get('severity'), e.get('result'), e.get('row_count'))


def ret_value(opt, c):
    return c.get('ret64') if opt['ret'] == 'i64' else c.get('ret')


def sql_errors(sql_case):
    return [e.get('error_number') for e in (sql_case or []) if e.get('event') == 'error_reported']


def evidence(opt, c, win, tmp):
    """The positive evidence a case declares, checked on one side: (passed names, failures)."""
    passed, fails = [], []
    n = lambda s: norm(s, win, [tmp])   # noqa: E731
    bufs = {x['arg']: x for x in c.get('buffers', [])}
    for k, want in sorted(opt['expect_buffers'].items()):
        x = bufs.get(k)
        if x is None:
            fails.append('expect_buffers arg %d: no such buffer in the output' % k)
        elif 'text' in want and keep_shapes(n(x.get('text')), x.get('text')) != want['text']:
            # round 5: a GUID in the text keeps its shape (<GUID#n:SHAPE>): the declared text spells it
            fails.append('expect_buffers arg %d: text %r, expected %r' % (k, keep_shapes(n(x.get('text')), x.get('text')),
                                                                      want['text']))
        elif 'hex' in want and not (x.get('hex') or '').startswith(want['hex']):
            fails.append('expect_buffers arg %d: bytes %s..., expected %s' % (k, (x.get('hex') or '')[:40], want['hex']))
        else:
            passed.append('expect_buffers %d' % k)
    for k, want in sorted(opt['expect_out_unchanged'].items()):
        x = bufs.get(k)
        got = (x or {}).get('hex') or ''
        if x is None or 'ptr' in x:
            fails.append('expect_out_unchanged arg %d: buffer not captured as bytes' % k)
        elif len(got) != len(want) or '*' in got:
            fails.append('expect_out_unchanged arg %d: %d byte(s) captured (%s), %d filled before the call'
                         % (k, len(got) // 2, 'some masked' if '*' in got else 'none masked', len(want) // 2))
        elif x.get('overflow'):
            fails.append('expect_out_unchanged arg %d: written past its size (canary)' % k)
        elif got != want:
            i = first_text_diff(want, got)
            fails.append('expect_out_unchanged arg %d: byte %d changed (before %s..., after %s...)'
                         % (k, i // 2, want[i:i + 16], got[i:i + 16]))
        else:
            passed.append('expect_out_unchanged %d' % k)
    for rx in opt['expect_http']:
        lines = [w.get('request_line') or '' for w in (c.get('http') or {}).get('wire', [])]
        if any(rx.fullmatch(l) for l in lines):
            passed.append('expect_http')
        else:
            fails.append('expect_http %r: no stub request line matches (%s)' % (rx.pattern, lines))
    for k in opt['ptr_args']:
        x = bufs.get(k) or {}
        if x.get('ptr') == '<PTR>':
            passed.append('ptr %d' % k)
        elif opt['no_sql']:
            fails.append('ptr arg %d is %r, not <PTR>' % (k, x.get('ptr')))
    if opt['expect_stdout'] is not None:
        if c.get('stdout') == opt['expect_stdout']:
            passed.append('expect_stdout')
        else:
            fails.append('expect_stdout %r, got %r' % (opt['expect_stdout'], c.get('stdout')))
    if opt['expect_log']:
        flines = [(norm_file(x['file'], win), n(l), l) for x in c.get('log', []) for l in x['lines']]
        lines = [l for _, l, _ in flines]
        for fname, rx, _ in opt['expect_log']:
            if any((rx.fullmatch(l) or rx.fullmatch(keep_shapes(l, r))) and fname in (None, f) for f, l, r in flines):
                if rx.pattern != '':   # review of r3: an empty line is no evidence; its place is the log delta's
                    passed.append('expect_log')
            else:
                fails.append('expect_log %r: no log line matches (%s)' % (rx.pattern, short(lines, 200)))
    return passed, fails


def expectation_failures(opt, c, sql_case, db_mode, tmp='', http_none=False):
    """Per side. A case's own expectations (006-02, item 9): expect_return, expect_range and the
    declared evidence always; for "main_path": true also the main-path rules (module docstring).
    http_none (009 Step 2): an applicable per_side expect_http_none of an active pair replaces the "the
    request reached the stub" check of the case's "http" mode on this side (relative_failures asserts
    that this side made no call and the other side's request reached the stub)."""
    fails = []
    if 'error' in c or 'timeout' in c:
        return ['no result (runner error or timeout)'] if (opt['main_path'] or opt['has_expect_return']
                                                             or opt['expect_range'] or opt['rows_always']
                                                             or opt['expect_sql_contains']
                                                             or opt['expect_sql_absent'] or opt['expect_sql_literal']
                                                             or opt['has_expect_exception']) else []
    if opt['has_expect_exception']:
        # Review of b2fffb9, finding 2: what the side shows, not only that it differs from the other side.
        want, got = opt['expect_exception'], c.get('exception')
        if want is None and got:
            fails.append('exception %s, expected none' % got)
        elif want is not None and (got or '').upper() != want.upper():
            fails.append('exception %s, expected %s' % (got, want))
    rv = ret_value(opt, c)
    ret_ok = True
    if opt['has_expect_return'] and rv != opt['expect_return']:
        fails.append('return %r, expected %r' % (rv, opt['expect_return']))
        ret_ok = False
    if opt['expect_range']:
        lo, hi = opt['expect_range']
        if rv is None or not lo <= rv <= hi:
            fails.append('return %r outside expect_range [%d, %d]' % (rv, lo, hi))
            ret_ok = False
    if opt['http'] in ('200', '500') and not http_none:
        # Review fix 4: an expected answer from the stub must really have reached it.
        h = c.get('http') or {}
        if not h.get('stub'):
            fails.append('http %s expected, but the stub was not running' % opt['http'])
        elif not h.get('wire'):
            fails.append('http %s expected, but no request reached the stub' % opt['http'])
    win = Window(c.get('t_start'), c.get('t_end'), opt['now_offsets'])
    passed, efails = evidence(opt, c, win, tmp)
    fails += efails
    if opt['main_path']:
        if c.get('exception'):
            fails.append('exception %s' % c['exception'])
        if not db_mode:
            fails.append('main path needs the database run (SQL errors and rows cannot be checked)')
        elif opt['no_sql']:
            # 1a: an export that sends no SQL: 0 events of any kind, and positive evidence.
            if sql_case:
                fails.append('no_sql main path, but %d SQL event(s) in the case' % len(sql_case))
            if opt['return_only'] and ret_ok and (opt['has_expect_return'] or opt['expect_range']):
                passed.append('return_only')
            if not passed:
                fails.append('no_sql main path without passed evidence')
        else:
            bad = [e for e in sql_errors(sql_case) if e not in opt['expect_errors']]
            if bad:
                fails.append('SQL error(s) %s not in expect_errors %s' % (bad, opt['expect_errors']))
            # Review fix 2: no vacuous pass (e.g. a client-side failure returning the success code).
            # 1a: an all-zero expect_rows is no evidence that anything ran.
            done = sum(1 for e in (sql_case or []) if e.get('event') in COMPLETED_EVENTS)
            if not done and not any(v for v in opt['expect_rows'].values()):
                fails.append('main path with no completed SQL event and no non-zero expect_rows')
    if opt['main_path'] or opt['rows_always']:
        # Top level: only for a main path (as in 006). Per side (phase 009): always. A null value is
        # count-only (asserted per side or by expect_diff "rows").
        rows = c.get('rows') or {}
        for k, want in sorted(opt['expect_rows'].items()):
            if want is None:
                continue
            r = rows.get(k)
            if not r or r.get('before') is None or r.get('after') is None:
                fails.append('expect_rows %s: table %s not counted (missing table or no database)'
                             % (k, (r or {}).get('table')))
            elif r['after'] - r['before'] != want:
                fails.append('expect_rows %s (%s): changed by %d, expected %d'
                             % (k, r.get('table'), r['after'] - r['before'], want))
    if opt['expect_sql_contains'] or opt['expect_sql_absent'] or opt['expect_sql_literal'] or opt['expect_sql_rows']:
        # Phase 009: regexes over this side's own SQL, normalised as in the comparison.
        if not db_mode or sql_case is None:
            fails.append('expect_sql_contains / expect_sql_absent / expect_sql_literal / expect_sql_rows need the '
                         'SQL capture (database mode)')
        else:
            n = lambda s: norm(apply_low32(opt['low32'], apply_mask(opt['mask']['sql'], s)), win, [tmp])  # noqa: E731
            raw = [e['text'] for e in sql_case if e.get('event') != 'error_reported' and e.get('text')]
            texts = [n(t) for t in raw]
            raw_msgs = [e['message'] for e in sql_case if e.get('message')]
            every = texts + [n(m) for m in raw_msgs]
            # review of r3: also the decoded statement of a wrapper RPC (what an entry declaring an added statement
            # must match, sql_change_problem)
            decoded = [n(sql_decoded(t)) for t in raw if WRAPPER_RPC_RX.search(t)]
            # round 5: the raw decoded statement (before mask / normalisation) and the GUID-shape-kept texts
            raw_decoded = [sql_decoded(t) for t in raw if WRAPPER_RPC_RX.search(t)]
            shaped = [keep_shapes(n(t), t) for t in raw] + [keep_shapes(n(t), t) for t in raw_decoded]
            for rx in opt['expect_sql_contains']:
                if not any(rx.search(t) for t in texts + decoded + shaped):
                    fails.append('expect_sql_contains %r: not found in %d SQL text(s)' % (rx.pattern, len(texts)))
            done = sum(1 for e in sql_case if e.get('event') in COMPLETED_EVENTS)
            for rx in opt['expect_sql_absent']:
                # Review of b2fffb9, finding 1: absent on an empty capture proves nothing, and the mask / low32 /
                # normalisation must not hide the literal: the raw texts are searched too.
                if not done and not opt['expect_sql_contains'] and not opt['expect_sql_literal']:
                    fails.append('expect_sql_absent %r: no completed SQL event on this side (absent from nothing '
                                 'proves nothing)' % rx.pattern)
                    continue
                hits = [t for t in every + raw + raw_msgs + decoded + raw_decoded if rx.search(t)]
                if hits:
                    fails.append('expect_sql_absent %r: found in %s' % (rx.pattern, short(hits[0], 200)))
            for rx, rows in opt['expect_sql_rows']:
                # round 5: a statement of this side fully matching, with that row count (statement_rows)
                heads = [e for e in sql_case if e.get('event') in COMPLETED_EVENTS]
                if not any(rx.fullmatch(statement_text(e, n)) and statement_rows(e) == rows for e in heads):
                    fails.append('expect_sql_rows %r rows %d: no statement of this side fully matches with that row '
                                 'count (%s)' % (rx.pattern, rows, short([(statement_text(e, n), statement_rows(e))
                                                                          for e in heads], 200)))
            if opt['expect_sql_literal']:
                lits = [x for t in raw for x in sql_literals(t)]
                for esc, part, desc in opt['expect_sql_literal']:
                    if not any((esc in x) if part else (x == esc) for x in lits):
                        fails.append('expect_sql_literal %s: escaped \'%s\' is not %s any of the %d SQL literal(s) of '
                                     '%d raw SQL text(s)' % (desc, esc, 'part of' if part else 'equal to', len(lits),
                                                             len(raw)))
    return fails


# Review of b2fffb9: SQL literals for expect_sql_literal. A wrapper RPC (ADO sends sp_cursoropen @p1 output,
# N'<statement>', ...) carries the statement as a literal with every quote doubled once more: its own body is
# never matched (an unescaped 'a'b' reads ''a''b'' there, which holds 'a''b'), only the literals of the
# decoded statement are.
WRAPPER_RPC_RX = re.compile(r'(?i)\bexec\s+sp_(cursoropen|cursorprepexec|cursorprepare|prepexec|prepare|executesql)\b')
LITERAL_RX = re.compile(r"'((?:[^']|'')*)'")


def sql_literals(text):
    """Bodies (still escaped: quotes doubled) of the string literals SQL Server reads in one event text."""
    lits = [m.group(1) for m in LITERAL_RX.finditer(text or '')]
    if not WRAPPER_RPC_RX.search(text or ''):
        return lits
    return [m.group(1) for body in lits for m in LITERAL_RX.finditer(body.replace("''", "'"))]


def log_texts(opt, c, tmp):
    """Every log line of one side, raw and as compared (mask, low32, normalisation)."""
    win = Window(c.get('t_start'), c.get('t_end'), opt['now_offsets'])
    raw = [l for x in c.get('log', []) for l in x['lines']]
    return raw + [norm(apply_low32(opt['low32'], apply_mask(opt['mask']['log'], l)), win, [tmp]) for l in raw]


def http_none_failures(sets, c):
    """expect_http_none, this side's own part (any run whose side this set names): no HTTP call was made and no
    request reached the stub. It replaces the case's "request reached the stub" check on this side."""
    h = c.get('http') or {}
    if h.get('calls') or h.get('wire'):
        return ['per_side %s: expect_http_none: %d HTTP call(s), %d request(s) at the stub on this side'
                % (sel, len(h.get('calls') or []), len(h.get('wire') or [])) for sel, so in sets if so['expect_http_none']]
    return []


def sql_none_failures(sets, sql_case, db_mode, capture_lost=False, capture_live=True, active=False):
    """expect_sql_none, this side's own part (any run whose side this set names): the run has the SQL capture, the
    capture lost no event (third review: else zero events prove nothing), and it holds zero SQL events for the case
    (no capture, or a missing case in it, is never a pass). Outside an active expect_diff pair (absolute use, e.g. a
    self run) the capture must also be proven live for the case's DLL (capture_live: a case of that DLL on this side
    has a completed SQL event); inside one the other side's completed event is the proof (relative_failures)."""
    fails = []
    for sel, so in sets:
        if not so['expect_sql_none']:
            continue
        if not db_mode or sql_case is None:
            fails.append('per_side %s: expect_sql_none needs the SQL capture (database mode); none on this side' % sel)
        elif capture_lost:
            fails.append('per_side %s: expect_sql_none: the SQL capture of this run lost events (zero events prove '
                         'nothing)' % sel)
        elif sql_case:
            fails.append('per_side %s: expect_sql_none: %d SQL event(s) on this side (first: %s)'
                         % (sel, len(sql_case), short(sql_case[0].get('text') or sql_case[0].get('message') or
                                                      sql_case[0].get('event'), 120)))
        elif not active and not capture_live:
            fails.append('per_side %s: expect_sql_none: the SQL capture of this run is not proven live for this DLL (no '
                         'case of it on this side has a completed SQL event)' % sel)
    return fails


def relative_failures(opt, sets, c, other, tmp, other_tmp, other_sql=None):
    """009 Step 2 (tool gaps G1 / G2), on one side of an active expect_diff pair: expect_log_absent: no log line of
    this side matches (searched in the raw and the normalised text), and each regex matches a log line of the other
    side of the pair in the same case (else the absence proves nothing); expect_http_none: a request of the other
    side reached the stub (this side's own part: http_none_failures)."""
    fails = []
    for sel, so in sets:
        if so['expect_log_absent']:
            own, oth = log_texts(opt, c, tmp), log_texts(opt, other, other_tmp)
            for rx in so['expect_log_absent']:
                hits = [t for t in own if rx.search(t)]
                if hits:
                    fails.append('per_side %s: expect_log_absent %r: found in %s' % (sel, rx.pattern, short(hits[0], 200)))
                if not any(rx.search(t) for t in oth):
                    fails.append('per_side %s: expect_log_absent %r: absent line never present on the other side '
                                 '(no log line there matches)' % (sel, rx.pattern))
        if so['expect_http_none']:
            ho = other.get('http') or {}
            if not (ho.get('stub') and ho.get('wire')):
                fails.append('per_side %s: expect_http_none: absent request never present on the other side (no '
                             'request of the other side reached the stub)' % sel)
        if so['expect_sql_none']:
            done = sum(1 for e in (other_sql or []) if e.get('event') in COMPLETED_EVENTS)
            if not done:
                fails.append('per_side %s: expect_sql_none: absent SQL never present on the other side (no completed '
                             'SQL event there)' % sel)
    return fails


def side_failures(opt, c, sql_case, db_mode, tmp, letter, label, other=None, other_tmp='', active=False,
                  other_sql=None, capture_lost=False, capture_live=True):
    """Phase 009: the case's top-level expectations plus every per_side set that names this side by its
    run letter ("a" / "b") or its DLL label. 009 Step 2: expect_http_none's own part on any run (it replaces
    the "request reached the stub" check); on a side of an active expect_diff pair (active, with the other
    side's case result `other`) also the parts relative to the other side (relative_failures)."""
    sets = applicable_sets(opt, letter, label)
    rel = [(sel, so) for sel, so in sets if so['expect_log_absent'] or so['expect_http_none'] or so['expect_sql_none']] \
        if active else []
    fails = expectation_failures(opt, c, sql_case, db_mode, tmp,
                                 http_none=any(so['expect_http_none'] for _, so in sets))
    fails += http_none_failures(sets, c)
    fails += sql_none_failures(sets + ([('case', opt)] if opt['expect_sql_none'] else []), sql_case, db_mode,
                               capture_lost, capture_live, active and any(so['expect_sql_none'] for _, so in sets))
    for sel, so in sets:
        fails += ['per_side %s: %s' % (sel, x) for x in expectation_failures(so, c, sql_case, db_mode, tmp)]
    if rel:
        fails += relative_failures(opt, rel, c, other, tmp, other_tmp, other_sql)
    if opt['main_path']:
        # Review of b2fffb9, finding 4: a null (count-only) expect_rows key must be asserted for this side in this
        # run (by its letter or its label), not merely somewhere in the file.
        nulls = sorted(k for k, v in opt['expect_rows'].items() if v is None)
        missing = [k for k in nulls if k not in declared_rows(opt, letter, label)]
        if missing:
            fails.append('main path: expect_rows key(s) %s are null (count only) and no per_side set for side %s%s '
                         'in this run asserts them' % (missing, letter, ' (%s)' % label if label else ''))
    return fails


def applicable_sets(opt, letter, label):
    """The per_side sets that name this side by its run letter or its DLL label."""
    return [(sel, so) for sel, so in opt['per_side'] if sel == letter or (label is not None and sel == label)]


def declared_rows(opt, letter, label):
    """expect_rows numbers declared for this side in this run (per_side by letter or label)."""
    out = {}
    for _, so in applicable_sets(opt, letter, label):
        out.update({k: v for k, v in so['expect_rows'].items() if v is not None})
    return out


def canon(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=True)


FIELD_ORDER = ('exception', 'return', 'out', 'log', 'stdout', 'http', 'sql')   # first-difference order (006)


def out_arg_diff(k, xa, xb, na, nb, wa, wb, ign):
    """The first difference of buffer arg k between the sides (as compared in "out"), or None."""
    if xa is None or xb is None:
        return 'buffer arg %d missing' % k, xa, xb
    ta, tb = na(xa['text']), nb(xb['text'])
    if ta != tb:
        return 'buffer arg %d text' % k, ta, tb
    if not shapes_compatible(guid_shapes(xa['text']), guid_shapes(xb['text'])):
        return 'buffer arg %d GUID format' % k, guid_shapes(xa['text']), guid_shapes(xb['text'])
    ha, hb, off = xa['hex'], xb['hex'], 0
    if 'ptr' in xa or 'ptr' in xb:
        if xa.get('ptr') != xb.get('ptr'):
            return 'buffer arg %d pointer' % k, xa.get('ptr'), xb.get('ptr')
        if xa.get('release_exception') != xb.get('release_exception'):
            return 'buffer arg %d Release()' % k, xa.get('release_exception'), xb.get('release_exception')
        ha, hb, off = ha[8:], hb[8:], 4
    if 'systemtime' in xa or 'systemtime' in xb:
        sa, sb = na(xa.get('systemtime')), nb(xb.get('systemtime'))
        if sa != sb:
            return 'buffer arg %d SYSTEMTIME' % k, sa, sb
        ha, hb, off = ha[32:], hb[32:], 16
    if 'i32' in xa or 'i32' in xb:
        va, vb = xa.get('i32'), xb.get('i32')
        la = wa.label(va) if va is not None else None
        lb = wb.label(vb) if vb is not None else None
        va = '<NOW_EPOCH%s>' % la if la is not None else va
        vb = '<NOW_EPOCH%s>' % lb if lb is not None else vb
        if va != vb:
            return 'buffer arg %d value (4 bytes)' % k, xa.get('i32'), xb.get('i32')
        ha, hb, off = ha[8:], hb[8:], 4   # first 4 bytes: compared as the value above
    if ha != hb and 'hex' not in ign:   # finding 8: hex always compared
        i = first_text_diff(ha, hb)
        return 'buffer arg %d bytes (from offset %d)' % (k, off + i // 2), ctx(ha, i), ctx(hb, i)
    if xa.get('overflow') != xb.get('overflow'):
        return 'buffer arg %d overflow past its size' % k, xa.get('overflow'), xb.get('overflow')
    return None


def compare_case(cid, opt, ca, cb, sql_a, sql_b, tmp_a, tmp_b):
    if 'error' in ca or 'error' in cb:   # finding 1: a runner error is never a MATCH
        return 'runner error', ca.get('error'), cb.get('error')
    if 'timeout' in ca or 'timeout' in cb:   # nit 12: a timeout is never a MATCH
        return 'timeout (s)', ca.get('timeout'), cb.get('timeout')
    for _, d in field_diffs(cid, opt, ca, cb, sql_a, sql_b, tmp_a, tmp_b, FIELD_ORDER):
        return d   # lazy: later fields are not even computed (same as before phase 009)
    return None


def rows_deltas(c):
    """Per-case row counts of the top-level expect_rows tables: {key: (table, change or None)}."""
    out = {}
    for k, r in (c.get('rows') or {}).items():
        b, a = (r or {}).get('before'), (r or {}).get('after')
        out[k] = ((r or {}).get('table') or k, None if b is None or a is None else a - b)
    return out


def field_diffs(cid, opt, ca, cb, sql_a, sql_b, tmp_a, tmp_b, fields):
    """Yields (field, (where, A, B)) for the first difference of each field in `fields`, in that order,
    after the normalisation of the comparison. A field the case ignores never differs. "sql" without a
    capture and "rows" without both counts never differ (phase 009: a listed expect_diff field is then
    "not seen", never a free pass)."""
    ign = opt['ignore']
    wa = Window(ca.get('t_start'), ca.get('t_end'), opt['now_offsets'])
    wb = Window(cb.get('t_start'), cb.get('t_end'), opt['now_offsets'])
    na = lambda s: norm(apply_low32(opt['low32'], s), wa, [tmp_a])   # noqa: E731
    nb = lambda s: norm(apply_low32(opt['low32'], s), wb, [tmp_b])   # noqa: E731
    # 1c: masks per field, applied first (the hidden bytes never reach the other rules)
    nla = lambda s: na(apply_mask(opt['mask']['log'], s))   # noqa: E731
    nlb = lambda s: nb(apply_mask(opt['mask']['log'], s))   # noqa: E731
    nsa = lambda s: na(apply_mask(opt['mask']['sql'], s))   # noqa: E731
    nsb = lambda s: nb(apply_mask(opt['mask']['sql'], s))   # noqa: E731

    def d_exception():
        if ca.get('exception') != cb.get('exception'):
            return 'exception', ca.get('exception'), cb.get('exception')
        return None

    def d_return():
        if 'return' not in ign and ca.get('ret') != cb.get('ret'):
            return 'return value', ca.get('ret'), cb.get('ret')
        if 'return' not in ign and ca.get('ret64') != cb.get('ret64'):
            return 'return value (64 bit)', ca.get('ret64'), cb.get('ret64')
        return None

    def d_out():
        if 'buffers' not in ign:
            ba = {x['arg']: x for x in ca.get('buffers', [])}
            bb = {x['arg']: x for x in cb.get('buffers', [])}
            for k in sorted(set(ba) | set(bb)):
                d = out_arg_diff(k, ba.get(k), bb.get(k), na, nb, wa, wb, ign)
                if d:
                    return d
        return None

    def d_log():
        if 'log' not in ign:
            la = [(norm_file(x['file'], wa), nla(l)) for x in ca.get('log', []) for l in x['lines']]
            lb = [(norm_file(x['file'], wb), nlb(l)) for x in cb.get('log', []) for l in x['lines']]
            d = first_list_diff('log line', la, lb)
            if d:
                return d
            raw_a = [l for x in ca.get('log', []) for l in x['lines']]
            raw_b = [l for x in cb.get('log', []) for l in x['lines']]
            for i, (x, y) in enumerate(zip(raw_a, raw_b)):
                if not shapes_compatible(guid_shapes(x), guid_shapes(y)):
                    return 'log line %d GUID format' % (i + 1), guid_shapes(x), guid_shapes(y)
        return None

    def d_stdout():
        if 'stdout' not in ign:
            for key in ('stdout', 'stdout_error'):
                if na(ca.get(key)) != nb(cb.get(key)):
                    return key, ca.get(key), cb.get(key)
        return None

    def d_http():
        if 'http' not in ign:
            ha, hb = ca.get('http') or {}, cb.get('http') or {}
            if ha.get('mode') != hb.get('mode') or ha.get('stub') != hb.get('stub'):
                return 'HTTP mode / stub', [ha.get('mode'), ha.get('stub')], [hb.get('mode'), hb.get('stub')]
            for part in ('calls', 'wire'):
                d = first_list_diff('HTTP %s' % part, [na(canon(x)) for x in ha.get(part, [])],
                                    [nb(canon(x)) for x in hb.get(part, [])])
                if d:
                    return d
        return None

    def d_sql():
        if 'sql' not in ign and sql_a is not None:
            sa, sb = sql_a['cases'][cid], sql_b['cases'][cid]
            d = first_list_diff('SQL event', [sql_key(e, nsa) for e in sa], [sql_key(e, nsb) for e in sb])
            if d:
                return d
            for i, (x, y) in enumerate(zip(sa, sb)):
                tx, ty = x.get('text') or x.get('message'), y.get('text') or y.get('message')
                if not shapes_compatible(guid_shapes(tx), guid_shapes(ty)):
                    return 'SQL event %d GUID format' % (i + 1), guid_shapes(tx), guid_shapes(ty)
        return None

    def d_rows():
        # Phase 009 (expect_diff "rows" only): the change of each counted table in the case.
        ra, rb = rows_deltas(ca), rows_deltas(cb)
        for k in sorted(set(ra) | set(rb)):
            xa, xb = ra.get(k, (k, None)), rb.get(k, (k, None))
            if xa[1] is not None and xb[1] is not None and xa[1] != xb[1]:
                return 'rows %s (%s) changed by' % (k, xa[0]), xa[1], xb[1]
        return None

    fns = {'exception': d_exception, 'return': d_return, 'out': d_out, 'log': d_log, 'stdout': d_stdout,
           'http': d_http, 'sql': d_sql, 'rows': d_rows}
    for f in fields:
        d = fns[f]()
        if d:
            yield f, d


def fixed_side_problem(opt, active, cb, scb, B):
    """Review of b2fffb9, findings 2 and 5: on an otherwise accepted expected difference, the fixed side (run
    side B) has no exception unless "exception" is listed, and no SQL error outside the expect_errors its own
    per_side sets declare (the top-level expect_errors may cover the original's broken SQL, never the fix's).
    Returns a difference tuple or None."""
    if 'exception' not in active['fields'] and cb.get('exception'):
        return ('expected difference, but the fixed side (B, %s) has exception %s and "exception" is not in expect_diff '
                'fields %s' % (B['label'], cb['exception'], active['fields']), 'ok', cb['exception'])
    # round 5: a number declared in several applicable sets ("b" and the label) counts as often as the largest of
    # them, not their sum
    allowed = []
    for _, so in applicable_sets(opt, 'b', B['label']):
        lst = list(so['side_expect_errors'] or [])
        for e in sorted(set(lst)):
            allowed += [e] * max(0, lst.count(e) - allowed.count(e))
    got = sql_errors(scb)
    bad = [e for e in got if e not in allowed]
    if bad:
        return ('expected difference, but the fixed side (B, %s) has SQL error(s) %s outside its per_side expect_errors '
                '%s' % (B['label'], bad, sorted(allowed)), 'ok', bad)
    if sorted(got) != sorted(allowed):
        # review of r3: per_side expect_errors pin the count of each error number on the fixed side
        return ('expected difference, but the fixed side (B, %s) has SQL error(s) %s where its per_side expect_errors '
                'declare %s (number and count)' % (B['label'], sorted(got), sorted(allowed)), sorted(allowed), sorted(got))
    return None


def log_change_problem(opt, ca, cb, tmp_a, tmp_b, B):
    """009 Step 2 (exact log delta; tightened after the reviews of d72db58 and 4810bd3): with "log" listed for the
    active pair, the fixed side's log must be the other side's log
    - minus one line per per_side expect_log_absent entry: the entries are consumed in order, each removes exactly
      the next line of the other side it finds (searched raw and normalised); an entry that removes no line is a DIFF
      (repeat an entry to remove two lines); one empty line directly after a removed line, in the same file, goes
      with it (DefaultLogPrint);
    - plus one line per per_side expect_log entry: consumed in list order, each accounts for exactly one added line
      (fully matching, normalised as for expect_log); an entry that matches a line of the other side is refused
      (kept lines are compared by equality); when the case's log (both sides) spans more than one file, every entry
      must name its file ({"file", "line"}) and the added line must be in that file;
    - each added line sits where lines were removed: in its file, after as many kept lines as precede a removed
      line of that file (a gap that held a removed line); in a file without a removed line, after the kept line its
      "after" regex fully matches (normalised), else at the end of the file;
    - order otherwise kept, each kept line keeps its GUID format (shapes_compatible); one empty line directly after
      an added line, in the same file.
    Lines are taken file by file in file-name order (normalised name; the runner's own file order is not relied on),
    in written order inside a file. A case window that crosses midnight on a side with log lines is refused: daily
    log file names could not be paired. Anything else is a DIFF "unexpected log change on the fixed side". Returns a
    difference tuple or None."""
    sets = applicable_sets(opt, 'b', B['label'])
    absent = [rx for _, so in sets for rx in so['expect_log_absent']]
    added = [e for _, so in sets for e in so['expect_log']]
    tag = 'unexpected log change on the fixed side (B, %s): ' % B['label']
    crossing = []

    def side(c, tmp, name):
        win = Window(c.get('t_start'), c.get('t_end'), opt['now_offsets'])
        rows = [(norm_file(x['file'], win), l,
                 norm(apply_low32(opt['low32'], apply_mask(opt['mask']['log'], l)), win, [tmp]), norm(l, win, [tmp]))
                for x in c.get('log', []) for l in x['lines']]
        if rows and len(win.dates()) > 1:
            crossing.append(name)
        return sorted(rows, key=lambda r: r[0])   # stable: written order inside a file
    la, lb = side(ca, tmp_a, 'A'), side(cb, tmp_b, 'B')
    if crossing:
        return (tag + 'the case window of side(s) %s crosses midnight: its daily log file names cannot be paired; '
                'rerun the case' % crossing, 'one date', 'two dates')
    kept, p, gaps, nkept, blank_after = [], 0, {}, {}, None
    for f, raw, t, _ in la:
        if p < len(absent) and (absent[p].search(raw) or absent[p].search(t)):
            p += 1
            gaps.setdefault(f, set()).add(nkept.get(f, 0))
            blank_after = f
        elif raw == '' and blank_after == f:
            blank_after = None
        else:
            kept.append((f, raw, t))
            nkept[f] = nkept.get(f, 0) + 1
            blank_after = None
    if p < len(absent):
        return (tag + 'expect_log_absent entry %d %r removes no line of the other side (entries are consumed in list '
                'order, one line each)' % (p + 1, absent[p].pattern), '%d line(s)' % len(la), 'entry unused')
    for k, (fname, rx, _) in enumerate(added):
        if rx.pattern == '':
            continue   # review of r3: an empty-line entry is placed by the positional rule below, not by its text
        hit = [plain for _, r, t, plain in la if rx.fullmatch(plain) or rx.fullmatch(t) or
               rx.fullmatch(keep_shapes(plain, r))]
        if hit:
            return (tag + 'expect_log entry %d %r matches a line of the other side (expect_log declares added lines '
                    'only; kept lines are compared by equality)' % (k + 1, rx.pattern), hit[0], 'refused')
    files = sorted({x[0] for x in la + lb})
    unnamed = [rx.pattern for fname, rx, _ in added if fname is None]
    if len(files) > 1 and unnamed:
        return (tag + 'the case\'s log spans the files %s: expect_log entry %r must name its file ({"file", "line"})'
                % (files, unnamed[0]), files, 'entry without a file')

    def allowed(entry, f):
        fname, rx, after = entry
        if after is not None:
            mine = [t for g, _, t in kept if g == f]
            idx = [n for n, t in enumerate(mine) if after.fullmatch(t)]
            return {idx[0] + 1} if idx else set()
        return gaps.get(f) or {nkept.get(f, 0)}
    i, q, blank_file, seen = 0, 0, None, {}
    for j, (f, raw, t, plain) in enumerate(lb):
        if i < len(kept) and (f, t) == (kept[i][0], kept[i][2]):
            if not shapes_compatible(guid_shapes(kept[i][1]), guid_shapes(raw)):
                return (tag + 'kept line %d GUID format' % (j + 1), guid_shapes(kept[i][1]), guid_shapes(raw))
            i, blank_file = i + 1, None
            seen[f] = seen.get(f, 0) + 1
        elif q < len(added) and added[q][0] in (None, f) and (
                (added[q][1].fullmatch(plain) and not guid_shapes(raw)) or
                (added[q][1].fullmatch(keep_shapes(plain, raw)) and declared_shapes_ok(added[q][1].pattern, raw))):
            # round 5: an added line with a GUID is declared with its shape spelled (<GUID#n:SHAPE>)
            where, ok = seen.get(f, 0), allowed(added[q], f)
            if where not in ok:
                return (tag + 'expect_log entry %d %r: its line (%d in %s) is after %d kept line(s) of that file, not where '
                        'lines were removed or its "after" anchor points (allowed: after %s kept line(s))'
                        % (q + 1, added[q][1].pattern, j + 1, f, where, sorted(ok) or 'no anchor match'),
                        sorted(ok), where)
            # an empty-line entry ({"line_exact": ""}) is the whole bare "\r\n": no further empty line goes with it
            q, blank_file = q + 1, (None if added[q][1].pattern == '' else f)
        elif raw == '' and blank_file == f:
            blank_file = None
        else:
            want = ('kept line %r' % kept[i][2] if i < len(kept) else 'no more kept lines') + \
                   (', or expect_log entry %d %r' % (q + 1, added[q][1].pattern) if q < len(added) else '')
            return (tag + 'line %d (%s) is neither the next kept line of the other side nor the next per_side '
                    'expect_log entry' % (j + 1, f), want, t)
    if i < len(kept):
        return (tag + 'a line of the other side is missing and no expect_log_absent entry removed it', kept[i][2],
                'missing')
    if q < len(added):
        return (tag + 'expect_log entry %d %r has no added line (each entry accounts for exactly one added line, in '
                'list order)' % (q + 1, added[q][1].pattern), 'one added line', 'none')
    return None


STUB_CALLS = ('InternetOpenA', 'InternetConnectA', 'HttpOpenRequestA', 'HttpAddRequestHeadersA', 'HttpSendRequestA')


def http_change_problem(opt, ca, cb, tmp_a, tmp_b, B):
    """With "http" listed for the active pair (reviews of d72db58 and 4810bd3), the whole fixed side is pinned:
    - its stub request lines are exactly its per_side expect_http list (same count, same order, each fully matching);
    - every call it made is a stub-bound WinInet call (STUB_CALLS, not refused): a refused connect, DNS lookup,
      sendto or InternetOpenUrlA attempt is a DIFF;
    - with an "http" mode of "200" / "500", one stub request per HttpSendRequestA call;
    - third review: its calls argument for argument (the runner sends every InternetConnectA to the stub, so the
      requested host and port exist only in the recorded call): with per_side expect_http_calls exactly those calls
      (every recorded argument, in order); else call for call the other side's calls (same count and functions,
      every argument equal except the HttpOpenRequestA object, which its request line pins). A call that never
      sends counts too. Each request line carries the verb and object of the HttpOpenRequestA it was sent from;
    - requests paired with the other side's (by the same request line, in order; third review: the requests left
      on both sides n-th with n-th when as many are left) have the same headers and body length (normalised as in
      the comparison); a request without a counterpart has no body.
    InternetSetOptionA / ExA calls are recorded by the runner only when refused (proxy options), so other options
    are not compared. With expect_http_none the side has no call at all (side_failures). Returns a difference
    tuple or None."""
    sets = applicable_sets(opt, 'b', B['label'])
    if any(so['expect_http_none'] for _, so in sets):
        return None
    tag = 'unexpected HTTP change on the fixed side (B, %s): ' % B['label']
    ha, hb = ca.get('http') or {}, cb.get('http') or {}
    calls, wire = hb.get('calls') or [], hb.get('wire') or []
    want = [rx for _, so in sets for rx in so['expect_http']]
    got = [w.get('request_line') or '' for w in wire]
    if len(got) != len(want) or not all(rx.fullmatch(g) for rx, g in zip(want, got)):
        return (tag + 'its stub request lines must be exactly its per_side expect_http list, in order',
                [rx.pattern for rx in want], got)
    bad = [x for x in calls if x.get('fn') not in STUB_CALLS or str(x.get('action') or '').startswith('refused')]
    if bad:
        return (tag + '%d call(s) that do not reach the stub (refused or not a stub-bound WinInet call)' % len(bad),
                'stub-bound calls only', bad[0])
    sends = sum(1 for x in calls if x.get('fn') == 'HttpSendRequestA')
    if opt['http'] in ('200', '500') and sends != len(wire):
        return (tag + '%d HttpSendRequestA call(s) but %d request(s) at the stub' % (sends, len(wire)), sends, len(wire))
    wa = Window(ca.get('t_start'), ca.get('t_end'), opt['now_offsets'])
    wb = Window(cb.get('t_start'), cb.get('t_end'), opt['now_offsets'])

    def args(x, n, keep_object=True):
        d = {k: v for k, v in x.items() if k != 'action' and (keep_object or k != 'object' or
                                                               x.get('fn') != 'HttpOpenRequestA')}
        return n(canon(d))
    nwa = lambda s: norm(s, wa, [tmp_a])   # noqa: E731
    nwb = lambda s: norm(s, wb, [tmp_b])   # noqa: E731
    declared = [x for _, so in sets for x in so['expect_http_calls']]
    if declared:
        # round 5: a GUID in a declared call keeps its shape (<GUID#n:SHAPE>)
        got = [keep_shapes(args(x, nwb), canon({k: v for k, v in x.items() if k != 'action'})) for x in calls]
        exp = [canon(x) for x in declared]
        if got != exp:
            i = next((i for i, (p, q) in enumerate(zip(exp, got)) if p != q), min(len(exp), len(got)))
            return (tag + 'its WinInet calls must be exactly its per_side expect_http_calls (%d declared, %d made; '
                    'first difference at call %d)' % (len(exp), len(got), i + 1),
                    exp[i] if i < len(exp) else None, got[i] if i < len(got) else None)
    else:
        oth = ha.get('calls') or []

        def sending(cs):
            """Indexes of the HttpOpenRequestA calls followed by a send before the next open (review of r3: only
            their object is pinned by a request line; any other open keeps its object compared)."""
            out, last = set(), None
            for i, x in enumerate(cs):
                if x.get('fn') == 'HttpOpenRequestA':
                    last = i
                elif x.get('fn') == 'HttpSendRequestA' and last is not None:
                    out.add(last)
            return out
        sa_, sb_ = sending(oth), sending(calls)
        ga = [args(x, nwa, i not in sa_) for i, x in enumerate(oth)]
        gb = [args(x, nwb, i not in sb_) for i, x in enumerate(calls)]
        if ga == gb:
            def shapes(x, keep_object):
                return guid_shapes(canon({k: v for k, v in x.items() if k != 'action' and (keep_object or k != 'object')}))
            for i, (x, y) in enumerate(zip(oth, calls)):
                if not shapes_compatible(shapes(x, i not in sa_), shapes(y, i not in sb_)):
                    return (tag + 'WinInet call %d GUID format' % (i + 1), shapes(x, i not in sa_),
                            shapes(y, i not in sb_))
        if ga != gb:
            i = next((i for i, (p, q) in enumerate(zip(ga, gb)) if p != q), min(len(ga), len(gb)))
            return (tag + 'its WinInet calls differ from the other side\'s, call for call (%d vs %d calls; first '
                    'difference at call %d; only the object of an HttpOpenRequestA that sends may differ: declare per_side '
                    'expect_http_calls when the calls cannot be paired)' % (len(gb), len(ga), i + 1),
                    ga[i] if i < len(ga) else None, gb[i] if i < len(gb) else None)
    if opt['http'] in ('200', '500'):
        opened, last = [], None
        for x in calls:
            if x.get('fn') == 'HttpOpenRequestA':
                last = x
            elif x.get('fn') == 'HttpSendRequestA':
                opened.append(last)
        for k, (o, w) in enumerate(zip(opened, wire)):
            parts = (w.get('request_line') or '').split(' ')
            if o is None or len(parts) != 3 or parts[0] != o.get('verb') or parts[1] != o.get('object'):
                return (tag + 'request %d line %r does not carry the verb and object of its HttpOpenRequestA'
                        % (k + 1, w.get('request_line')), [None if o is None else o.get('verb'),
                                                          None if o is None else o.get('object')], parts[:2])
    pool = list(ha.get('wire') or [])
    mate, how = {}, {}
    for k, w in enumerate(wire):   # first the same request line (in order) ...
        same = [x for x in pool if x.get('request_line') == w.get('request_line')]
        if same:
            mate[k], how[k] = same[0], 'by request line'
            pool.remove(same[0])
    rest = [k for k in range(len(wire)) if k not in mate]
    if len(rest) == len(pool):   # ... then (third review) the changed ones n-th with n-th, when as many are left
        for k, x in zip(rest, pool):
            mate[k], how[k] = x, 'by order of the requests left'
    for k, w in enumerate(wire):
        x = mate.get(k)
        if x is not None:
            xa, xb = norm(canon(x.get('headers')), wa, [tmp_a]), norm(canon(w.get('headers')), wb, [tmp_b])
            if xa == xb and not shapes_compatible(guid_shapes(canon(x.get('headers'))), guid_shapes(canon(w.get('headers')))):
                return (tag + 'request %d %r: header GUID format differs from the other side\'s request %r (paired %s)'
                        % (k + 1, w.get('request_line'), x.get('request_line'), how[k]),
                        guid_shapes(canon(x.get('headers'))), guid_shapes(canon(w.get('headers'))))
            if xa != xb or x.get('body_len') != w.get('body_len'):
                return (tag + 'request %d %r: headers / body length differ from the other side\'s request %r (paired '
                        '%s)' % (k + 1, w.get('request_line'), x.get('request_line'), how[k]),
                        [xa, x.get('body_len')], [xb, w.get('body_len')])
        elif w.get('body_len'):
            return (tag + 'request %d %r has a body of %s byte(s) and the other side sent no such request (a body is '
                    'never declared)' % (k + 1, w.get('request_line'), w.get('body_len')), 0, w.get('body_len'))
    return None


CURSOR_FOLLOW_UP_RX = re.compile(r'(?i)exec sp_cursor(fetch|close|option) (<N>|0)(,\s*-?\d+)*')


def lcs_pairs(ka, kb):
    """Index pairs of a longest common subsequence of two key lists (identical items, same order)."""
    n, m = len(ka), len(kb)
    t = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            t[i][j] = t[i + 1][j + 1] + 1 if ka[i] == kb[j] else max(t[i + 1][j], t[i][j + 1])
    out, i, j = [], 0, 0
    while i < n and j < m:
        if ka[i] == kb[j]:
            out.append((i, j))
            i, j = i + 1, j + 1
        elif t[i + 1][j] >= t[i][j + 1]:
            i += 1
        else:
            j += 1
    return out


def unmatched(items, entries):
    """items: indexes; entries: predicates over an index. A maximum one-to-one matching (one entry consumes one
    item); returns the items left without an entry."""
    owner = {}

    def take(i, seen):
        for e, ok in enumerate(entries):
            if e not in seen and ok(i):
                seen.add(e)
                if e not in owner or take(owner[e], seen):
                    owner[e] = i
                    return True
        return False
    return [i for i in items if not take(i, set())]


CURSOR_OPEN_RX = re.compile(r'(?i)\bexec\s+sp_cursoropen\b')
CURSOR_HANDLE_RX = re.compile(r'set @p1=(<N>|-?\d+)')
CURSOR_ROWS_RX = re.compile(r'(?i)(set @p5=)(-?\d+)')   # sp_cursoropen's @p5 output: the rows in the cursor
MIN_DECLARED_SQL_LITERAL = 8   # review of r3: an entry that declares an added statement holds a literal this long


def sql_decoded(text):
    """The statement SQL Server runs: a wrapper RPC's statement literal(s) with their quotes undoubled once (as
    sql_literals does), else the text itself."""
    if not WRAPPER_RPC_RX.search(text or ''):
        return text or ''
    return ' '.join(m.group(1).replace("''", "'") for m in LITERAL_RX.finditer(text or ''))


def statement_text(e, n):
    """Round 5: the text a declared SQL statement fully matches: the decoded statement (sql_decoded), normalised by
    n, with each GUID keeping its shape (<GUID#n:SHAPE>, keep_shapes)."""
    dec = sql_decoded(e.get('text'))
    return keep_shapes(n(dec) or '', dec)


def statement_rows(e):
    """Round 5: the row count of a statement: an sp_cursoropen's @p5 output (the rows in the cursor), else the
    event's row_count."""
    t = e.get('text') or ''
    if CURSOR_OPEN_RX.search(t):
        m = CURSOR_ROWS_RX.search(t)
        if m:
            return int(m.group(2))
    return e.get('row_count')


def sql_change_problem(opt, ca, cb, sca, scb, tmp_a, tmp_b, A, B):
    """Third review of the compare tool (tightened in rounds 4 and 5): with "sql" listed for the active pair the
    fixed side's statements (completed events) are the other side's, exactly, except the declared ones.
    - A server-cursor follow-up that carries only the handle and numbers (sp_cursorfetch / sp_cursorclose /
      sp_cursoroption) after an sp_cursoropen belongs to that open.
    - The two lists are aligned (longest common subsequence) on the statement as sent: event, database, normalised
      text with an sp_cursoropen's @p5 (its row count) left out, error, result. Each aligned pair keeps its GUID
      format, and its row counts (row_count, @p5) and follow-ups (text and row count) are equal, unless the row
      count changed and both sides declare it: per_side expect_sql_rows {"statement": <regex fully matching the
      statement_text>, "rows": <that side's row count>} on the fixed side and on the other side, one entry per
      changed statement; the follow-ups of a declared cursor are then free (fetch counts follow the rows) but an
      opened cursor still ends with its sp_cursorclose. A changed follow-up or row_count under an unchanged row
      count cannot be declared. An expect_sql_rows entry that accounts for no changed statement is a DIFF.
    - Every fixed-side statement outside the alignment needs an expect_sql_contains entry of the fixed side of its
      own that FULLY matches its statement_text (decoded, normalised, GUID shapes kept, the regex spelling each
      shape) and holds a literal run of MIN_DECLARED_SQL_LITERAL+ characters; an entry that also fully matches a
      statement of the other side is refused. expect_sql_literal asserts escaping only and declares nothing.
    - Every other-side statement outside the alignment needs an expect_sql_absent entry of its own, searched in its
      raw text, its normalised text and its decoded statement (raw and normalised).
    - An added or removed sp_cursoropen is consistent: an opened cursor (handle not 0) ends with its
      sp_cursorclose, a failed open (handle 0) has no follow-up.
    error_reported events are not statements: the fixed side's errors are pinned, by number and count, by its
    per_side expect_errors (fixed_side_problem). With expect_sql_none the fixed side has no SQL at all
    (side_failures). Returns a difference tuple or None."""
    sets = applicable_sets(opt, 'b', B['label'])
    if sca is None or scb is None or any(so['expect_sql_none'] for _, so in sets):
        return None
    sets_a = applicable_sets(opt, 'a', A['label'])
    tag = 'unexpected SQL change on the fixed side (B, %s): ' % B['label']
    wa = Window(ca.get('t_start'), ca.get('t_end'), opt['now_offsets'])
    wb = Window(cb.get('t_start'), cb.get('t_end'), opt['now_offsets'])
    na = lambda s: norm(apply_low32(opt['low32'], apply_mask(opt['mask']['sql'], s)), wa, [tmp_a])   # noqa: E731
    nb = lambda s: norm(apply_low32(opt['low32'], apply_mask(opt['mask']['sql'], s)), wb, [tmp_b])   # noqa: E731

    def statements(sc, n):
        """Completed events grouped: [(head event, [follow-up events])]."""
        groups = []
        for e in sc:
            if e.get('event') not in COMPLETED_EVENTS:
                continue
            if groups and CURSOR_OPEN_RX.search(groups[-1][0].get('text') or '') and \
                    CURSOR_FOLLOW_UP_RX.fullmatch((sql_key(e, n)[2] or '').strip()):
                groups[-1][1].append(e)
            else:
                groups.append((e, []))
        return groups

    def ident(g, n):
        k = sql_key(g[0], n)
        return (k[0], k[1], CURSOR_ROWS_RX.sub(r'\1<ROWS>', k[2] or ''), k[3], k[4], k[5])

    def rowsig(g, n):
        return (g[0].get('row_count'), statement_rows(g[0]), tuple(sql_key(f, n) for f in g[1]))

    def closes(g, n):
        """None if the cursor group is consistent, else why not."""
        head, follow = g
        if not CURSOR_OPEN_RX.search(head.get('text') or ''):
            return None
        h = CURSOR_HANDLE_RX.search(n(head.get('text') or '') or '')
        opened = h is not None and h.group(1) != '0'
        last = (n(follow[-1].get('text') or '') or '').strip() if follow else ''
        if opened and not re.match(r'(?i)exec sp_cursorclose\b', last):
            return 'opened cursor without its sp_cursorclose'
        if not opened and follow:
            return 'failed open (handle 0) with follow-ups'
        return None
    ga, gb = statements(sca, na), statements(scb, nb)
    common = lcs_pairs([ident(g, na) for g in ga], [ident(g, nb) for g in gb])
    rows_b = [(rx, r) for _, so in sets for rx, r in so['expect_sql_rows']]
    rows_a = [(rx, r) for _, so in sets_a for rx, r in so['expect_sql_rows']]
    used_a, used_b, probs = set(), set(), []

    def take(entries, used, text, rows):
        for x, (rx, r) in enumerate(entries):
            if x not in used and r == rows and rx.fullmatch(text) and declared_shapes_ok(rx.pattern, text):
                used.add(x)
                return True
        return False
    for i, j in common:
        ra = [e.get('text') or '' for e in [ga[i][0]] + ga[i][1]]
        rb = [e.get('text') or '' for e in [gb[j][0]] + gb[j][1]]
        if not all(shapes_compatible(guid_shapes(x), guid_shapes(y)) for x, y in zip(ra, rb)):
            return (tag + 'kept statement %d / %d GUID format' % (i + 1, j + 1),
                    [guid_shapes(x) for x in ra], [guid_shapes(y) for y in rb])
        if rowsig(ga[i], na) == rowsig(gb[j], nb):
            continue
        n_a, n_b = statement_rows(ga[i][0]), statement_rows(gb[j][0])
        if n_a == n_b:
            probs.append('kept statement %d / %d: its follow-ups or row counts differ while its row count stays %s '
                         '(not declarable)' % (i + 1, j + 1, n_a))
            continue
        ok_b = take(rows_b, used_b, statement_text(gb[j][0], nb), n_b)
        ok_a = take(rows_a, used_a, statement_text(ga[i][0], na), n_a)
        if not (ok_a and ok_b):
            probs.append('kept statement %d / %d: row count %s -> %s without a fully matching expect_sql_rows entry '
                         'on %s' % (i + 1, j + 1, n_a, n_b, 'either side' if not (ok_a or ok_b) else
                                    ('the other side' if ok_b else 'the fixed side')))
        elif closes(gb[j], nb):
            probs.append('kept statement %d / %d: %s' % (i + 1, j + 1, closes(gb[j], nb)))
    spare = ['fixed side %r rows %d' % (rx.pattern, r) for x, (rx, r) in enumerate(rows_b) if x not in used_b] + \
            ['other side %r rows %d' % (rx.pattern, r) for x, (rx, r) in enumerate(rows_a) if x not in used_a]
    if spare:
        probs.append('expect_sql_rows %s account(s) for no kept statement whose row count changed to that number'
                     % '; '.join(spare))
    only_a = sorted(set(range(len(ga))) - {i for i, _ in common})
    only_b = sorted(set(range(len(gb))) - {j for _, j in common})
    bad_a = [i for i in only_a if closes(ga[i], na)]
    bad_b = [j for j in only_b if closes(gb[j], nb)]
    if bad_a or bad_b:
        return (tag + 'cursor statement(s) %s (other side) / %s (fixed side) outside the common statements: an opened '
                'cursor must end with its sp_cursorclose and a failed open (handle 0) has no follow-up'
                % ([i + 1 for i in bad_a], [j + 1 for j in bad_b]),
                [short(na(ga[i][0].get('text')), 200) for i in bad_a], [short(nb(gb[j][0].get('text')), 200) for j in bad_b])
    texts_a = [statement_text(g[0], na) for g in ga] + [na(g[0].get('text')) or '' for g in ga]
    added, weak, refused, frag = [], [], [], []
    for _, so in sets:
        for rx in so['expect_sql_contains']:
            if any(rx.fullmatch(t) for t in texts_a):
                refused.append('expect_sql_contains %r' % rx.pattern)
                continue
            if max((len(r) for r in instance.literal_runs(rx.pattern)), default=0) < MIN_DECLARED_SQL_LITERAL:
                weak.append(rx.pattern)
                continue
            added.append(lambda j, rx=rx: bool(rx.fullmatch(statement_text(gb[j][0], nb))) and
                         declared_shapes_ok(rx.pattern, statement_text(gb[j][0], nb)))
            frag.append(rx)

    def removed_hit(rx, e):
        raw = e.get('text') or ''
        dec = sql_decoded(raw)
        return any(rx.search(t or '') for t in (raw, na(raw), dec, na(dec)))
    removed = [(lambda i, rx=rx: removed_hit(rx, ga[i][0])) for _, so in sets for rx in so['expect_sql_absent']]
    miss_b, miss_a = unmatched(only_b, added), unmatched(only_a, removed)
    if miss_a or miss_b or refused:
        msg = []
        if refused:
            msg.append('%s also fully match(es) a statement of the other side (per_side entries of the fixed side '
                       'declare added statements only)' % ', '.join(refused))
        if miss_a or miss_b:
            parts = [rx.pattern for rx in frag if any(rx.search(statement_text(gb[j][0], nb)) and
                                                      not rx.fullmatch(statement_text(gb[j][0], nb)) for j in miss_b)]
            msg.append('%d added statement(s) without a declaring entry of their own (expect_sql_contains fully '
                       'matching the decoded statement, GUID shapes spelled, with a literal of %d+ characters; '
                       'expect_sql_literal declares none%s%s), %d removed statement(s) without an expect_sql_absent '
                       'entry of their own' % (len(miss_b), MIN_DECLARED_SQL_LITERAL,
                                               '; too short: %s' % weak if weak else '',
                                               '; matching only a fragment: %s' % parts if parts else '', len(miss_a)))
        probs = msg + probs
    if not probs:
        return None
    return (tag + '; '.join(probs),
            ['removed %d: %s || decoded: %s' % (i + 1, short(na(ga[i][0].get('text')), 300),
                                                short(statement_text(ga[i][0], na), 300)) for i in miss_a],
            ['added %d: %s || decoded: %s' % (j + 1, short(nb(gb[j][0].get('text')), 300),
                                              short(statement_text(gb[j][0], nb), 300)) for j in miss_b])


def out_change_problem(opt, ca, cb, tmp_a, tmp_b, B):
    """Third review of the compare tool: with "out" listed for the active pair every buffer arg that differs
    between the sides (as compared in "out") has a per_side expect_buffers or expect_out_unchanged entry for that arg
    on the fixed side. Review of r3: for an arg declared by expect_buffers (text up to its NUL, or a hex prefix) the
    rest of the buffer is pinned too: every byte after the declared part (after the text's NUL, or after the hex
    prefix) is the runner's fill (the bytes it put there before the call: zero fill, init, fields), no byte is masked
    there, and the canary is intact (a preset or "ptr" buffer: canary only, its fill is not modelled). Every such
    buffer is reported at once. Returns a difference tuple or None."""
    if 'buffers' in opt['ignore']:
        return None
    sets = applicable_sets(opt, 'b', B['label'])
    decl_buf = {}
    for _, so in sets:
        decl_buf.update(so['expect_buffers'])
    declared = set(decl_buf) | {k for _, so in sets for k in so['expect_out_unchanged']}
    wa = Window(ca.get('t_start'), ca.get('t_end'), opt['now_offsets'])
    wb = Window(cb.get('t_start'), cb.get('t_end'), opt['now_offsets'])
    na = lambda s: norm(apply_low32(opt['low32'], s), wa, [tmp_a])   # noqa: E731
    nb = lambda s: norm(apply_low32(opt['low32'], s), wb, [tmp_b])   # noqa: E731
    ba = {x['arg']: x for x in ca.get('buffers', [])}
    bb = {x['arg']: x for x in cb.get('buffers', [])}
    miss, tails = [], []
    for k in sorted(set(ba) | set(bb)):
        d = out_arg_diff(k, ba.get(k), bb.get(k), na, nb, wa, wb, opt['ignore'])
        if d and k not in declared:
            miss.append((k, d))
        elif d and k in decl_buf and bb.get(k) is not None:
            x, want = bb[k], decl_buf[k]
            if x.get('overflow'):
                tails.append((k, 'arg %d written past its size (canary)' % k, 'canary intact', 'overwritten'))
                continue
            if k not in opt['arg_fill']:
                continue   # a preset / "ptr" buffer: its bytes before the call are not modelled (no tail rule)
            hx, fill = x.get('hex') or '', opt['arg_fill'][k]
            if 'hex' in want:
                start = len(want['hex']) // 2
            else:
                nul = next((p for p in range(0, len(hx), 2) if hx[p:p + 2] == '00'), None)
                start = len(hx) // 2 if nul is None else nul // 2 + 1
            tail, ftail = hx[2 * start:], fill[2 * start:len(hx)]
            if tail != ftail:
                p = first_text_diff(ftail, tail)
                tails.append((k, 'arg %d byte %d (after its declared %s; buffer %s)'
                              % (k, start + p // 2, 'hex prefix' if 'hex' in want else 'text and its NUL', hx[:96]),
                              ftail[p:p + 32], tail[p:p + 32]))
    if tails:
        return ('unexpected out change on the fixed side (B, %s): declared buffer(s) with bytes after the declared part '
                'that are not the runner\'s fill: %s' % (B['label'], '; '.join(t[1] for t in tails)), tails[0][2],
                tails[0][3])
    if not miss:
        return None
    return ('unexpected out change on the fixed side (B, %s): buffer arg(s) %s differ without a per_side '
            'expect_buffers / expect_out_unchanged entry for that arg on the fixed side (first: %s)'
            % (B['label'], [k for k, _ in miss], miss[0][1][0]), miss[0][1][1], miss[0][1][2])


def row_deltas(run):
    b, a = run['rows_before'], run['rows_after']
    out = {}
    for db in sorted(set(a) | set(b)):
        for t in sorted(set(a.get(db, {})) | set(b.get(db, {}))):
            d = a.get(db, {}).get(t, 0) - b.get(db, {}).get(t, 0)
            if d or t not in a.get(db, {}) or t not in b.get(db, {}):
                out['%s.%s' % (db, t)] = d
    return out


def row_missing(run):
    """Tables (lower case) missing from the before or the after snapshot of a run: created or dropped."""
    b, a = run['rows_before'], run['rows_after']
    return {('%s.%s' % (db, t)).lower() for db in set(a) | set(b) for t in set(a.get(db, {})) | set(b.get(db, {}))
            if t not in a.get(db, {}) or t not in b.get(db, {})}


def run_compare(da, db, rep_dir):
    listed, spec, order = load_spec(da, db)
    A, B = load_run(da, listed), load_run(db, listed)
    if A['markers'] != B['markers']:
        raise ToolError('one side ran with SQL markers (DB mode), the other without')
    check_sql(A, da, order)
    check_sql(B, db, order)
    localize_guids(A, order)
    localize_guids(B, order)
    sql_a, sql_b = A['sql'], B['sql']
    results = []
    # Phase 009: the DLL pair of this run, from side.json (None for runs without it).
    pair = '%s-%s' % (A['label'], B['label']) if A['label'] and B['label'] else None
    need = sorted(cid for cid, o in spec.items()
                  if o['expect_diff'] or any(sel in instance.SIDE_LABELS for sel, _ in o['per_side']))
    if need and pair is None:
        raise ToolError('case(s) %s use expect_diff or a label-keyed per_side, but the run has no side labels '
                        '(<side>/side.json, written by run.sh): which DLL ran on each side is unknown' % need[:5])

    def death(R, cid, kind):
        """1e: why case cid has no result on this side (its runner process ended), else None."""
        x = R['died'].get(kind)
        if not x:
            return None
        if cid == x['running']:
            return 'runner process ended during this case (%s)' % x['why']
        if cid in x['not_run']:
            return 'not run: runner process ended during case %s (%s)' % (x['running'], x['why'])
        return None
    for cid, _ in listed:
        opt = spec[cid]
        kind = opt['dll']
        da_, db_ = death(A, cid, kind), death(B, cid, kind)
        if da_ or db_:
            ca, cb = A['cases'].get(cid, {}), B['cases'].get(cid, {})
            results.append({'id': cid, 'dll': kind, 'export': opt['export'], 'status': 'DIFF',
                            'ret_a': ret_value(opt, ca), 'ret_b': ret_value(opt, cb), 'sql_a': None, 'sql_b': None,
                            'sql_errors_a': None, 'sql_errors_b': None, 'http_calls_a': 0, 'http_wire_a': 0,
                            'http_wire_b': 0, 'main_path': opt['main_path'], 'main_path_ok': False,
                            'expect_fail_a': [], 'expect_fail_b': [], 'where': 'runner process ended',
                            'a': da_ or 'ok', 'b': db_ or 'ok'})
            continue
        ca, cb = A['cases'][cid], B['cases'][cid]
        ed = opt['expect_diff']
        active = ed if ed and pair in ed['pairs'] else None
        expected = None
        no_result = any(k in x for k in ('error', 'timeout') for x in (ca, cb))
        if active and not no_result:
            # Phase 009: every field compared; listed ones must differ, the others must match.
            diffs = dict(field_diffs(cid, opt, ca, cb, sql_a, sql_b, A['tmp'].get(kind), B['tmp'].get(kind),
                                     instance.EXPECT_DIFF_FIELDS))
            unlisted = [f for f in instance.EXPECT_DIFF_FIELDS if f in diffs and f not in active['fields']]
            unseen = [f for f in active['fields'] if f not in diffs]
            if unlisted:
                w, xa, xb = diffs[unlisted[0]]
                d = ('%s (field "%s" differs but is not in expect_diff fields %s)' % (w, unlisted[0], active['fields']),
                     xa, xb)
            elif unseen:
                d = ('expected difference not seen: field(s) %s equal on both sides (expect_diff fix %s, pair %s)'
                     % (unseen, active['fix'], pair), 'equal', 'equal')
            else:
                d, expected = fixed_side_problem(opt, active, cb, sql_b['cases'][cid] if sql_b else None, B), diffs
                if d is None:
                    # Third review: every exact-delta rule of a listed field, all reported together.
                    ta, tb, f = A['tmp'].get(kind), B['tmp'].get(kind), active['fields']
                    probs = [p for p in (
                        log_change_problem(opt, ca, cb, ta, tb, B) if 'log' in f else None,
                        http_change_problem(opt, ca, cb, ta, tb, B) if 'http' in f else None,
                        sql_change_problem(opt, ca, cb, sql_a['cases'][cid] if sql_a else None,
                                           sql_b['cases'][cid] if sql_b else None, ta, tb, A, B) if 'sql' in f else None,
                        out_change_problem(opt, ca, cb, ta, tb, B) if 'out' in f else None) if p]
                    if len(probs) == 1:
                        d = probs[0]
                    elif probs:
                        d = (' | '.join(p[0] for p in probs), [p[1] for p in probs], [p[2] for p in probs])
        else:
            d = compare_case(cid, opt, ca, cb, sql_a, sql_b, A['tmp'].get(kind), B['tmp'].get(kind))
        sca = sql_a['cases'][cid] if sql_a else None
        scb = sql_b['cases'][cid] if sql_b else None
        rel = bool(active and not no_result)   # 009 Step 2: relative absence only inside an active pair
        live_a = any(e.get('event') in COMPLETED_EVENTS for x, evs in (sql_a or {}).get('cases', {}).items()
                     if (A['cases'].get(x) or {}).get('_dll') == kind for e in evs)
        live_b = any(e.get('event') in COMPLETED_EVENTS for x, evs in (sql_b or {}).get('cases', {}).items()
                     if (B['cases'].get(x) or {}).get('_dll') == kind for e in evs)
        fa = side_failures(opt, ca, sca, A['markers'], A['tmp'].get(kind), 'a', A['label'],
                           other=cb, other_tmp=B['tmp'].get(kind), active=rel, other_sql=scb,
                           capture_lost=bool(sql_a and sql_a.get('dropped', -1) != 0), capture_live=live_a)
        fb = side_failures(opt, cb, scb, B['markers'], B['tmp'].get(kind), 'b', B['label'],
                           other=ca, other_tmp=A['tmp'].get(kind), active=rel, other_sql=sca,
                           capture_lost=bool(sql_b and sql_b.get('dropped', -1) != 0), capture_live=live_b)
        if d is None and (fa or fb):
            d = ('expectation', fa or 'ok', fb or 'ok')
        status = 'DIFF' if d else 'EXPECTED-DIFF' if expected else 'MATCH'
        r = {'id': cid, 'dll': kind, 'export': ca.get('export'), 'status': status,
             'ret_a': ret_value(opt, ca), 'ret_b': ret_value(opt, cb),
             'sql_a': len(sca) if sca is not None else None, 'sql_b': len(scb) if scb is not None else None,
             'sql_errors_a': sql_errors(sca) if sca is not None else None,
             'sql_errors_b': sql_errors(scb) if scb is not None else None,
             'http_calls_a': len((ca.get('http') or {}).get('calls', [])),
             'http_wire_a': len((ca.get('http') or {}).get('wire', [])),
             'http_wire_b': len((cb.get('http') or {}).get('wire', [])),
             'main_path': opt['main_path'], 'expect_fail_a': fa, 'expect_fail_b': fb}
        r['main_path_ok'] = bool(opt['main_path'] and status == 'MATCH')   # never on an EXPECTED-DIFF
        if d:
            r.update(where=d[0], a=d[1], b=d[2])
        elif expected:
            first = active['fields'][0]
            r.update(where='expected difference (fix %s): fields %s; first: %s' % (active['fix'], active['fields'],
                                                                                expected[first][0]),
                     a=expected[first][1], b=expected[first][2],
                     expect_diff={'fix': active['fix'], 'fields': active['fields'], 'pair': pair,
                                  'reason': active['reason']})
            if 'rows' in active['fields']:
                da_r, db_r = rows_deltas(ca), rows_deltas(cb)
                r['rows_delta'] = {da_r[k][0]: [da_r[k][1], (db_r.get(k) or (None, None))[1]] for k in sorted(da_r)}
                # Review of b2fffb9, finding 3: the run-level excuse uses the declared numbers of both sides
                # (validated to exist; compared with the observed ones by the per_side checks above).
                dec_a, dec_b = declared_rows(opt, 'a', A['label']), declared_rows(opt, 'b', B['label'])
                r['rows_declared'] = {da_r[k][0]: [dec_a.get(k), dec_b.get(k)] for k in sorted(da_r)}
        results.append(r)
    run_level = []
    for kind in instance.DLL_KINDS:
        ca_, cb_ = A['config'].get(kind), B['config'].get(kind)
        if ca_ is not None and cb_ is not None:
            common = sorted(set(ca_) & set(cb_))
            if any(ca_[k] != cb_[k] for k in common) or not common:
                run_level.append({'where': 'config values of %s (A vs B, each measured in its loaded image)' % kind,
                                  'diff': {k: [ca_.get(k), cb_.get(k)] for k in sorted(set(ca_) | set(cb_))}})
    rows_excused = None
    if A['markers']:
        ra, rb = row_deltas(A), row_deltas(B)
        # Phase 009: the per-table B - A difference the EXPECTED-DIFF "rows" cases account for.
        owed, undeclared = {}, []
        for r in results:
            if r['status'] == 'EXPECTED-DIFF' and 'rows' in r['expect_diff']['fields']:
                for t, (x, y) in r['rows_declared'].items():
                    if x is None or y is None:
                        undeclared.append('%s %s' % (r['id'], t))
                    else:
                        owed[t.lower()] = owed.get(t.lower(), 0) + (y - x)
        owed = {t: v for t, v in owed.items() if v}
        if undeclared:   # validation requires the numbers; never excuse from observed values
            run_level.append({'where': 'row count change per table: EXPECTED-DIFF "rows" case(s) without declared '
                                       'numbers on both sides', 'diff': undeclared})
            owed = {}
        if ra != rb or owed:
            seen = {}
            for k in set(ra) | set(rb):
                v = rb.get(k, 0) - ra.get(k, 0)
                if v:
                    seen[k.lower()] = seen.get(k.lower(), 0) + v
            if owed and seen == owed and row_missing(A) == row_missing(B):
                rows_excused = {t: v for t, v in sorted(owed.items())}
            else:
                keys = sorted(set(ra) | set(rb))
                x = {'where': 'row count change per table',
                     'diff': {k: [ra.get(k, 0), rb.get(k, 0)] for k in keys if ra.get(k, 0) != rb.get(k, 0)}}
                if owed:
                    x['where'] += ' (not equal to the B - A difference the EXPECTED-DIFF "rows" cases account for)'
                    x['expected'] = owed
                run_level.append(x)
        for name, s in (('A', sql_a), ('B', sql_b)):
            if s.get('dropped', -1) != 0:
                run_level.append({'where': 'Extended Events lost events in run %s (capture incomplete)' % name,
                                  'count': s.get('dropped')})
            if s.get('outside_markers'):
                run_level.append({'where': 'SQL events outside case markers in run %s' % name,
                                  'count': len(s['outside_markers'])})
    # Review fix 4: every stub request belongs to a case. Late / early requests (stray_wire) are a DIFF,
    # and the stub's own log (one file for both sides) must hold exactly the requests the cases recorded.
    n_wire = 0
    for name, R in (('A', A), ('B', B)):
        for kind, stray in sorted(R['stray'].items()):
            if stray:
                run_level.append({'where': 'stub requests outside any case in run %s (%s)' % (name, kind),
                                  'count': len(stray)})
            n_wire += len(stray)
        n_wire += sum(len((c.get('http') or {}).get('wire', [])) for c in R['cases'].values())
    stub_log = os.path.join(os.path.dirname(os.path.abspath(da)), 'http-stub-requests.jsonl')
    stub_on = any(c.get('http', {}).get('stub') for R in (A, B) for c in R['cases'].values() if c.get('http'))
    if os.path.exists(stub_log) or stub_on:
        n_log = 0
        if os.path.exists(stub_log):
            with open(stub_log, encoding='utf-8') as f:
                n_log = sum(1 for line in f if line.strip())
        if n_log != n_wire or not os.path.exists(stub_log):
            run_level.append({'where': 'stub log requests vs requests recorded by the cases (A + B)',
                              'diff': {'stub_log': n_log if os.path.exists(stub_log) else 'missing', 'cases': n_wire}})
    if run_level:   # review fix 2: no main path passes in a run with any run-level difference
        for r in results:
            r['main_path_ok'] = False
    ndiff = sum(1 for r in results if r['status'] == 'DIFF') + len(run_level)
    nexp = sum(1 for r in results if r['status'] == 'EXPECTED-DIFF')
    sides = {'A': A['side_info'], 'B': B['side_info']}
    lines = ['compare: A=%s' % da, '         B=%s' % db,
             'mode: %s' % ('database (SQL capture, row counts)' if A['markers'] else 'no database')]
    for name, R in (('A', A), ('B', B)):
        # Phase 009: which DLL build ran on each side, and the SHA-256 of the copy the runner loaded.
        lines.append('side %s: %s' % (name, R['label'] or 'unlabelled (no side.json: run made before phase 009 or by '
                                                         'hand)'))
        for kind, sha in sorted(R['sha'].items()):
            path = ((R['side_info'] or {}).get('dlls', {}).get(kind) or {}).get('path', '?')
            lines.append('  %s %s.dll sha256 %s (%s)' % (name, kind, sha, path))
    lines.append('pair: %s' % (pair or 'unknown (expect_diff has no effect)'))
    if A['side_path_override'] or B['side_path_override']:
        lines.append('side paths: test override (%s=1): this report never counts for coverage' % TEST_SIDE_PATHS_ENV)
    lines += ['', '%-28s %-9s %-22s %-13s %8s %8s %6s %6s %5s' % ('case', 'dll', 'export', 'result', 'ret A', 'ret B',
                                                                 'sql A', 'sql B', 'main')]
    for r in results:
        lines.append('%-28s %-9s %-22s %-13s %8s %8s %6s %6s %5s' % (
            r['id'], r.get('dll', ''), r.get('export', ''), r['status'], r.get('ret_a'), r.get('ret_b'),
            '-' if r.get('sql_a') is None else r['sql_a'], '-' if r.get('sql_b') is None else r['sql_b'],
            ('ok' if r['main_path_ok'] else 'FAIL') if r['main_path'] else '-'))
    lines.append('')
    for r in results:
        if r['status'] == 'EXPECTED-DIFF':
            lines.append('EXPECTED-DIFF %s: %s' % (r['id'], r['where']))
            lines.append('    reason: %s' % r['expect_diff']['reason'])
            lines.append('    A: %s' % short(r.get('a'), 400))
            lines.append('    B: %s' % short(r.get('b'), 400))
    if rows_excused:
        lines.append('EXPECTED-DIFF (run level): row count change per table, B - A %s, equal to the sum of the '
                     'EXPECTED-DIFF "rows" cases' % short(rows_excused, 400))
    for r in results:
        if r['status'] == 'DIFF':
            lines.append('DIFF %s: %s' % (r['id'], r['where']))
            lines.append('    A: %s' % short(r.get('a'), 400))
            lines.append('    B: %s' % short(r.get('b'), 400))
    for x in run_level:
        lines.append('DIFF (run level): %s: %s' % (x['where'], short(x.get('diff', x.get('count')), 800)))
    lines.append('')
    lines.append('total: %d case(s), %d MATCH, %d EXPECTED-DIFF, %d DIFF (incl. %d run-level); main path: %d declared, '
                 '%d passed' % (len(results), sum(1 for r in results if r['status'] == 'MATCH'), nexp, ndiff,
                                len(run_level), sum(1 for r in results if r['main_path']),
                                sum(1 for r in results if r['main_path_ok'])))
    text = '\n'.join(lines)
    print(text)
    os.makedirs(rep_dir, exist_ok=True)
    with open(os.path.join(rep_dir, 'report.txt'), 'w', encoding='utf-8') as f:
        f.write(text + '\n')
    with open(os.path.join(rep_dir, 'report.json'), 'w', encoding='utf-8') as f:
        json.dump({'report_format': REPORT_FORMAT, 'a': da, 'b': db, 'markers': A['markers'],
                   'dll_sha256': {'A': A['sha'], 'B': B['sha']}, 'sides': sides, 'pair': pair,
                   'side_path_override': bool(A['side_path_override'] or B['side_path_override']),
                   'died': {'A': A['died'], 'B': B['died']}, 'cases': results,
                   'run_level': run_level, 'run_level_expected': {'rows': rows_excused} if rows_excused else {},
                   'diff_count': ndiff, 'expected_diff_count': nexp}, f, indent=1)
    return 1 if ndiff else 0


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    da, db = argv[0], argv[1]
    rep_dir = argv[2] if len(argv) > 2 else os.path.dirname(os.path.abspath(da))
    try:
        return run_compare(da, db, rep_dir)
    except ToolError as e:
        print('compare: TOOL ERROR (no verdict): %s' % e)
    except Exception as e:   # any other failure is a tool error too, never a MATCH or a DIFF
        print('compare: TOOL ERROR (no verdict): %s: %s' % (type(e).__name__, e))
    return 2


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    sys.exit(main(sys.argv[1:]))
