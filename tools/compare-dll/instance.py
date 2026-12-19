"""Comparison SQL Server instance for phase 006 (compare original and rebuilt DLLs).

Run: python -I -X utf8 tools/compare-dll/instance.py <command> [options]

Commands
  status                      service state of MSSQL$SQLEXPRESS2019
  start                       start the service, wait for RUNNING, check the instance name
  stop                        stop the service, wait for STOPPED (already stopped: OK)
  guard-test                  show that every write path refuses targets other than
                              localhost\\SQLEXPRESS2019 (no SQL connection is made)
  secret                      create build/secrets/sql-compare.txt (random password of the
                              comparison login) if missing; ACL: current user, Administrators, SYSTEM
  restore  [--server S] [--dry-run]
                              restore the 9 game databases from database/bak/ under their
                              original names, WITH REPLACE (comparison instance only)
  grant    [--server S]       create / reset the login zeropt_compare and its users
                              (db_datareader + db_datawriter on the 9 databases)
  fixture  <cases.json> [--server S]
                              run the cases file's "setup_sql" statements (Windows auth); each
                              statement is checked against a deny-list first (setup_sql_problem)
  snapshot <out.json> [--server S]
                              row count of every table of the 9 databases (counts only)
  capture-start <tag> [--server S]
                              start the Extended Events session (batches, RPCs, errors of
                              the comparison login) writing build/compare-dll/xe/cmpdll_<tag>*.xel
  capture-stop <tag> <out.json> --cases <cases.json> --side <A|B>-<original|rebuilt>
               [--guid-map <file>] [--server S]
                              stop it, read the events in order, split them per case by the
                              runner's marker statements (side tag, begin/end pairing, no
                              duplicates, order = runner case list: else abort), number GUIDs
                              (continuing the runner's map; nil and cases-file GUIDs kept), delete
                              the .xel files and the map file
  split-test                  offline self-test of the marker checks and the GUID numbering
  scan-secret [<path>...]     search files (default: the whole repo, without .git and
                              build/secrets/) for the comparison password; prints paths only
  default-baseline <out.txt>  READ ONLY on the default instance: list of databases and the row
                              count of AccountDB..KGameUser (counts only, no rows), for the
                              before / after check. Read only by the content of its two SELECTs:
                              ApplicationIntent=ReadOnly does not enforce it on a standalone instance
  check-cases <cases.json>    offline: validate_cases, setup_sql deny-list and templates, IP
                              allow-list (006-02); run.sh calls it first
  lock <file> --pid P         wait for and take the run lock (run.sh); prints a random token. The file
                              holds pid, process creation time and token; a lock whose process is gone
                              (or whose pid was reused) is cleared through an exclusive handle.
                              start / stop / restore / grant / fixture / schema-dump / capture-start
                              run only under build/compare-dll/run.lock: inside run.sh
                              (CMPDLL_LOCK_TOKEN = the live holder's token) or, by hand, after taking
                              the lock themselves
  unlock <file> --token T     release it (only if it holds token T)
  case-info <cases> http | budget <dll>   for run.sh: number of http cases; outer runner time limit
  schema-dump [<out.txt>]     tables, columns, types, row counts of the 9 game databases on the
                              comparison instance (run.sh --schema-dump starts / restores / stops)

Safety
- Every command that connects to SQL Server for writing or reading game data goes through
  guard_server(): the target must be exactly localhost\\SQLEXPRESS2019. Then, after connecting,
  verify_instance() asks the server for its instance name and refuses unless it is SQLEXPRESS2019.
  The default instance ('.', '(local)', 'localhost', MSSQLSERVER, 127.0.0.1...) is always refused.
- No database named `account` is restored, granted or touched (K001).
- The comparison password is never printed; it reaches SQL Server only as a query parameter.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import string
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..', '..'))
TARGET = 'localhost\\SQLEXPRESS2019'
INSTANCE = 'SQLEXPRESS2019'
SERVICE = 'MSSQL$SQLEXPRESS2019'
SERVICE_SID_NAME = 'NT SERVICE\\MSSQL$SQLEXPRESS2019'
LOGIN = 'zeropt_compare'
DRIVER = '{ODBC Driver 17 for SQL Server}'
SECRET_DIR = os.path.join(ROOT, 'build', 'secrets')   # secrets folder (renamed from its unaccented-Vietnamese name 2026-12-11)
SECRET_FILE = os.path.join(SECRET_DIR, 'sql-compare.txt')
XE_DIR = os.path.join(ROOT, 'build', 'compare-dll', 'xe')
XE_SESSION = 'cmpdll'
BAK_DIR = os.path.join(ROOT, 'database', 'bak')
# Database name on the comparison instance -> backup file (as tools/db/load-db.py).
DATABASES = {
    'AccountDB': 'AccountDB201803250226.bak',
    'BillingDB': 'BillingDb201803250226.bak',
    'BillingLogDB': 'BillingLogDb201803250226.bak',
    'ClanDB': 'ClanDB201803250226.bak',
    'GameLogDB': 'GameLogDB201803250226.bak',
    'ItemLogDB': 'ItemLogDB201803250226.bak',
    'PCRoom': 'PCRoom201803250226.bak',
    'PCRoomLog': 'PCRoomLog201803250226.bak',
    'SoD2DB': 'SoD2DB201803250226.bak',
}
FORBIDDEN_DB = 'account'
GUID_RX = re.compile(r'(?<![0-9A-Fa-f])([0-9A-Fa-f]{8})-([0-9A-Fa-f]{4})-([0-9A-Fa-f]{4})-([0-9A-Fa-f]{4})-([0-9A-Fa-f]{12})(?![0-9A-Fa-f])')
NIL_GUID = '00000000-0000-0000-0000-000000000000'
RUNNER_PROBE = "SELECT CAST(SERVERPROPERTY('InstanceName') AS varchar(128))"   # dll_runner.cpp Marker::Open
ROWS_PROBE_RX = re.compile(   # dll_runner.cpp Marker::Rows, exact shape
    r"^SELECT /\*cmpdll-rows\*/ CAST\(SUM\(p\.rows\) AS varchar\(20\)\) FROM \[\w+\]\.sys\.partitions p WHERE "
    r"p\.object_id = OBJECT_ID\(N'\[\w+\]\.\[\w+\]\.\[\w+\]'\) AND p\.index_id IN \(0, 1\)$")
MARKER_RX = re.compile(r"^\s*SELECT\s+'cmpdll:([A-Za-z0-9._-]+):([A-Za-z0-9._-]+):(begin|end)'\s*$")
CASE_ID_RX = re.compile(r'[A-Za-z0-9._-]{1,64}')
DLL_KINDS = ('Database', 'Clan')   # dll-runner runs Database.dll first, then Clan.dll


class Refused(SystemExit):
    pass


def refuse(msg):
    print('REFUSED: ' + msg, file=sys.stderr)
    raise Refused(3)


class CaseError(ValueError):
    """Invalid cases file or SQL capture that does not match it (tool error, never a MATCH)."""


# ---------------------------------------------------------------------------
# Cases file rules (same in dll_runner.cpp and compare.py, which imports these)
# ---------------------------------------------------------------------------
IGNORE_KEYS = {'return', 'buffers', 'hex', 'log', 'sql', 'http', 'stdout'}
REASON_KEYS = ('ignore', 'low32', 'now_offsets', 'expect_errors')   # each needs a reason (006-02)
HTTP_MODES = ('200', '500', 'refused')
CASE_KEYS = {'id', 'dll', 'export', 'args', 'ret', 'http', 'timeout', 'stdout', 'ignore', 'low32', 'now_offsets',
             'expect_return', 'expect_errors', 'expect_rows', 'expect_range', 'main_path', 'reasons', 'reason',
             'note', 'notes', 'comment',
             # 006-02 final round: main path of an export that sends no SQL, its evidence, partial masks
             'no_sql', 'return_only', 'expect_buffers', 'expect_http', 'expect_stdout', 'expect_log', 'mask',
             # phase 009: intended differences per DLL pair, SQL text assertions, per-side assertions
             'expect_diff', 'expect_sql_contains', 'expect_sql_absent', 'per_side',
             # third review of the compare tool (Step 3c): absolute "no SQL" and "buffer left as filled"
             'expect_sql_none', 'expect_out_unchanged'}
TOP_KEYS = {'comment', 'notes', 'config', 'setup_sql', 'cases', 'main_path_exempt'}
# Phase 009: the DLL builds run.sh can put on a side (--a / --b). "original" = server/<Dll>.dll.goc,
# "baseline-006" = build/dll-006/<Dll>/<Dll>.dll (the 006 rebuild, read-only), "rebuilt" =
# build/dll/<Dll>/<Dll>.dll. A pair is "<label A>-<label B>" in run order; a self run (same label on
# both sides) is not a pair expect_diff can name.
SIDE_LABELS = ('original', 'baseline-006', 'rebuilt')
PAIRS = tuple('%s-%s' % (x, y) for x in SIDE_LABELS for y in SIDE_LABELS if x != y)
PAIR_SIDES = {'%s-%s' % (x, y): (x, y) for x in SIDE_LABELS for y in SIDE_LABELS if x != y}   # labels hold '-'
# Repo-relative DLL path of each label (run.sh dll_path); compare.py checks side.json against it.
SIDE_PATHS = {'original': 'server/{dll}.dll.goc', 'baseline-006': 'build/dll-006/{dll}/{dll}.dll',
              'rebuilt': 'build/dll/{dll}/{dll}.dll'}
# expect_diff fields (compare.py field_diff): "out" = out / buf arguments (text, hex, pointer,
# SYSTEMTIME), "rows" = the row counts of the case's top-level expect_rows tables (change in the case).
EXPECT_DIFF_FIELDS = ('exception', 'return', 'out', 'log', 'stdout', 'http', 'sql', 'rows')
EXPECT_DIFF_IGNORE = {'return': ('return',), 'out': ('buffers', 'hex'), 'log': ('log',), 'stdout': ('stdout',),
                      'http': ('http',), 'sql': ('sql',)}
FIX_ID_RX = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{1,31}')
# "per_side": {"<a | b | label>": {assertions}}: absolute assertions evaluated on that side only.
PER_SIDE_SELECTORS = ('a', 'b') + SIDE_LABELS
PER_SIDE_KEYS = ('expect_return', 'expect_range', 'expect_rows', 'expect_buffers', 'expect_http', 'expect_stdout',
                 'expect_log', 'expect_sql_contains', 'expect_sql_absent',
                 # review of b2fffb9: exception (null = none, or the code), SQL errors allowed on that side
                 # (checked on the fixed side of an EXPECTED-DIFF case), SQL literals of arguments
                 'expect_exception', 'expect_errors', 'expect_sql_literal',
                 # 009 Step 2: relative absence (RELATIVE_KEYS)
                 'expect_log_absent', 'expect_http_none', 'expect_sql_none',
                 # third review of the compare tool: the fixed side's WinInet calls, argument for argument
                 'expect_http_calls', 'expect_out_unchanged',
                 # round 5: a kept statement whose row count changed, declared on both sides of the pair
                 'expect_sql_rows')
# 009 Step 2 (tool gaps G1 / G2): absence on one side of a pair, evaluated by compare.py only on a side of an
# active expect_diff pair and only together with the other side of that pair: expect_log_absent (regexes: no
# log line of this side matches, raw or normalised, and each matches a log line of the other side) and
# expect_http_none (true: this side makes no HTTP call, and the other side's request reached the stub). Outside
# an active pair only expect_http_none's own part ("no call on this side") is evaluated.
# expect_sql_none (true): this side sends no SQL in the case (its capture works and holds zero events for it), and
# the other side of the active pair has at least one completed SQL event.
RELATIVE_KEYS = ('expect_log_absent', 'expect_http_none', 'expect_sql_none')
# Third review of the compare tool: per_side "expect_http_calls" (fixed side of a listed "http" field): the side's
# stub-bound WinInet calls exactly, in order, each with every argument the runner records (dll_runner.cpp NetRecord;
# "action" is the runner's own and not declared). Needed when the fixed side's calls cannot be paired with the other
# side's call for call (e.g. the other side makes no call).
HTTP_CALL_FIELDS = {'InternetOpenA': ('agent', 'access', 'proxy', 'bypass', 'flags'),
                    'InternetConnectA': ('host', 'port', 'user', 'password', 'service', 'flags'),
                    'HttpOpenRequestA': ('verb', 'object', 'version', 'referrer', 'accept', 'flags'),
                    'HttpAddRequestHeadersA': ('headers', 'modifiers'),
                    'HttpSendRequestA': ('headers', 'optional_len')}
EXCEPTION_RX = re.compile(r'0x[0-9A-Fa-f]{8}')   # dll_runner.cpp: "exception": "0x%08lX"
# Review of b2fffb9, finding 2: an expect_diff field counts only if the fixed side (per pair: its second
# label, i.e. run side B) asserts that field absolutely in per_side. Field -> accepted per_side keys
# ("rows" and "exception" have their own rules in validate_expect_diff_assertions).
FIXED_SIDE_KEYS = {'return': ('expect_return', 'expect_range'), 'out': ('expect_buffers', 'expect_out_unchanged'),
                   'log': ('expect_log', 'expect_log_absent'),
                   'stdout': ('expect_stdout',), 'http': ('expect_http', 'expect_http_none'),
                   'sql': ('expect_sql_contains', 'expect_sql_literal', 'expect_sql_absent', 'expect_sql_none',
                           'expect_sql_rows'),
                   'exception': ('expect_exception',), 'rows': ('expect_rows',)}
# expect_sql_contains / expect_sql_absent: a regex searched in the side's normalised SQL text. It must hold a
# literal run of MIN_SQL_LITERAL+ characters and must not be found in any generic SQL probe text below
# (a regex that finds "update", "where", a quote or any statement says nothing about the case).
MIN_SQL_LITERAL = 6
_SQL_PROBES = ("SELECT 1", "select * from T where a = 'x' and b = 1", "select a from t where b = 'x' and c = 1",
               "update t set a = 'x' where b = 'y'","SELECT a, b FROM dbo.T WITH (NOLOCK) WHERE c='y'",
               "update T set a = 'x', b = 2 where c = 'y'", "UPDATE T SET a=a+1 WHERE b=''", "insert into T (a, b) "
               "values ('x', 1)", "INSERT INTO T VALUES('x','y',0)", "insert into T(a,b) values('x',1)",
               "delete from T where a = 'x'",
               "exec sp_cursoropen @p1 output, N'select a from T', 8, 1", "exec sp_cursorfetch <N>, 2, 1, 1",
               "exec sp_cursorclose <N>", "exec P 'x', 1", "declare @p1 int set @p1=<N> exec sp_prepexec @p1 output",
               "SELECT /*cmpdll-rows*/ CAST(SUM(p.rows) AS varchar(20)) FROM [D].sys.partitions p",
               "<NOW:YYYY-MM-DD hh:mm:ss>", "'<NOW:YYYY-MM-DD hh:mm:ss.fff>'", "<TMP>\\Logs", "<GUID#1>",
               "Invalid object name 'T'.", "Incorrect syntax near 'x'.")
MASK_FIELDS = ('sql', 'log')
MIN_REASON = 8
# Probe texts for "this regex matches anything": an evidence regex that fully matches one of them, or a
# mask regex whose group 1 can be its whole match on one of them, is refused as not narrow.
_PROBES = ('', 'x', 'abc', ' ', 'zq9 x/y', 'a\nb', "'", '0123456789', 'GET / HTTP/1.1')
# Review of c40cd18, finding 6: normalised log-line shapes (compare.py turns the "HHMMSS|" prefix into
# "<HHMMSS>|"). An expect_log regex that fully matches one of them matches an arbitrary log line.
_LOG_PROBES = ('<HHMMSS>|', '<HHMMSS>|x', '<HHMMSS>| ', '<HHMMSS>|abc', '<HHMMSS>|zq9 x/y', '<HHMMSS>|0123456789',
               '<HHMMSS>|SomeExport ', '<HHMMSS>|SomeExport x', '<HHMMSS>|DB Error. x', '<HHMMSS>|a\nb')
LOG_PREFIX = '<HHMMSS>|'
MIN_LOG_LITERAL = 6   # expect_log: the export name, or a literal run of this many characters after the prefix
# Main-path exemptions (review of c40cd18, findings 1 and 2): top-level "main_path_exempt":
# {"<Export>": {"kind": <kind>, "reason": "..."}}. Every kind is listed separately by coverage.py.
EXEMPT_KINDS = ('unreachable', 'unobservable', 'undefined_behaviour')
# Finding 4: "return_only" only for an export that takes no argument and whose return value is its
# only output (prototypes: source/SrcDll/Database/Exports_*.h, source/SrcDll/Clan/ClanDll.h). The only
# exports without arguments are Clan.GetTicket, Database.ServerExit and Database.ServerDown; the last
# two are left out on purpose: ServerExit closes a connection, ServerDown inserts a row, and both
# return 0 whatever they did, so their return value is no evidence.
RETURN_ONLY_EXPORTS = {('Clan', 'GetTicket'): 'ClanDll.h:112 int GetTicket(): no argument, returns rand() % 1000'}
# Finding 7: an expect_range at least this wide (hi - lo) says almost nothing about the return value.
# It needs "reasons": {"expect_range": "..."} and is never "return_only" evidence.
WIDE_RANGE = 1 << 31
# Finding 3: a mask's group 1 needs at least this many literal characters directly before and after it,
# and at compare time it may hide at most MASK_CAP bytes (a "&#N;" escape of the runner counts as one).
MASK_CONTEXT = 2
MASK_CAP = 256
# Finding 5: hex evidence shorter than this many bytes needs "reasons": {"expect_buffers": "..."}.
MIN_HEX_BYTES = 2
REASON_TEXT_KEYS = REASON_KEYS + ('expect_range', 'expect_buffers')
CONFIG_KEYS = {'server_name': str, 'CountryCheck': int, 'PCCheck': int}   # dll_runner.cpp kConfInts

# IP allow-list (006-02, item 3): loopback and the three documentation networks (RFC 5737). The
# backdoor (K005) keys on one fixed IP; it is never loaded, it simply cannot pass this list.
ALLOWED_NETS = ('127.0.0.0/8', '192.0.2.0/24', '198.51.100.0/24', '203.0.113.0/24')
IP_RX = re.compile(r'(?<!\d)(\d+)\.(\d+)\.(\d+)\.(\d+)(?!\d)')


def ip_allowed(text):
    import ipaddress
    try:
        ip = ipaddress.ip_address(text)
    except ValueError:
        return False   # 256.1.1.1, leading zeros...: IP-like but invalid, refused too
    return any(ip in ipaddress.ip_network(n) for n in ALLOWED_NETS)


def bad_ips(text):
    """IP-like tokens (four dot-separated digit groups) outside the allow-list."""
    return [m.group(0) for m in IP_RX.finditer(text or '') if not ip_allowed(m.group(0))]


def assembled_bytes(arg):
    """The bytes dll-runner puts in a str / out / buf argument before the call (zero fill, then init or
    value, then the fields in order), as dll_runner.cpp FillBuf does; None for other argument types.
    The IP allow-list is applied to these bytes, so an address cannot be assembled from pieces
    (review fix 1). Any non-digit, non-dot byte (NUL too) separates tokens."""
    import struct
    t = arg.get('type')
    if t not in ('str', 'out', 'buf'):
        return None
    init = str(arg.get('value' if t == 'str' else 'init', '') or '').encode('utf-8')
    size = arg.get('size') if isinstance(arg.get('size'), int) else 0
    if not size:
        size = len(init) + 1 if t == 'str' else 16
    mem = bytearray(max(size, len(init)))
    mem[:len(init)] = init
    for f in arg.get('fields', []) if t == 'buf' and isinstance(arg.get('fields'), list) else []:
        off = f.get('off', -1) if isinstance(f, dict) else -1
        if not isinstance(off, int) or off < 0:
            continue
        if isinstance(f.get('str'), str):
            b = f['str'].encode('utf-8')
        elif isinstance(f.get('i32'), int):
            b = struct.pack('<I', f['i32'] & 0xFFFFFFFF)
        else:
            continue
        if off + len(b) > len(mem):
            mem.extend(bytes(off + len(b) - len(mem)))
        mem[off:off + len(b)] = b
    return bytes(mem)


def _strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, list):
        for x in v:
            yield from _strings(x)
    elif isinstance(v, dict):
        for x in v.values():
            yield from _strings(x)


# Fixture / expect_rows templates (006-02, item 6), filled from the local clock.
TEMPLATES = ('YYMM', 'YY', 'MM', 'YYYYMMDD')
TEMPLATE_RX = re.compile(r'\{([A-Za-z_]+)\}')


def template_values(dt):
    return {'YYMM': dt.strftime('%y%m'), 'YY': dt.strftime('%y'), 'MM': dt.strftime('%m'),
            'YYYYMMDD': dt.strftime('%Y%m%d')}


def unknown_templates(text):
    return [m.group(0) for m in TEMPLATE_RX.finditer(text or '') if m.group(1) not in TEMPLATES]


def fill_templates(text, dt):
    vals = template_values(dt)
    return TEMPLATE_RX.sub(lambda m: vals.get(m.group(1), m.group(0)), text)


def fill_variants(text, now=None):
    """The statement for now and, if the run may cross a month or day boundary (2 hours ahead
    lands in another month or day), for that one too. Duplicates removed, order kept."""
    import datetime
    now = now or datetime.datetime.now()
    out = []
    for dt in (now, now + datetime.timedelta(hours=2)):
        t = fill_templates(text, dt)
        if t not in out:
            out.append(t)
    return out


def _need_int(v, what):
    if not isinstance(v, int) or isinstance(v, bool):
        raise CaseError('%s must be an integer, not %r' % (what, v))


def validate_case_fields(c, cid):
    """006-02 fields. Raises CaseError."""
    extra = set(c) - CASE_KEYS
    if extra:
        raise CaseError('case %r: unknown key(s) %s' % (cid, sorted(extra)))
    if 'ret' in c and c['ret'] not in ('i32', 'i64'):
        raise CaseError('case %r: "ret" must be "i32" or "i64"' % cid)
    if 'http' in c and c['http'] not in HTTP_MODES:
        raise CaseError('case %r: "http" must be one of %s' % (cid, HTTP_MODES))
    if 'timeout' in c:
        _need_int(c['timeout'], 'case %r: "timeout"' % cid)
        if not 1 <= c['timeout'] <= 3600:
            raise CaseError('case %r: "timeout" must be 1..3600 seconds' % cid)
    if 'stdout' in c and not isinstance(c['stdout'], bool):
        raise CaseError('case %r: "stdout" must be true or false' % cid)
    if 'main_path' in c and not isinstance(c['main_path'], bool):
        raise CaseError('case %r: "main_path" must be true or false' % cid)
    ign = c.get('ignore', [])
    if not isinstance(ign, list) or set(ign) - IGNORE_KEYS:
        raise CaseError('case %r: bad "ignore" %r (allowed: %s)' % (cid, ign, sorted(IGNORE_KEYS)))
    for rx in c.get('low32', []):
        try:
            if re.compile(rx).groups < 1:
                raise CaseError('case %r: low32 regex %r has no group' % (cid, rx))
        except re.error as e:
            raise CaseError('case %r: low32 regex %r: %s' % (cid, rx, e))
    offs = c.get('now_offsets', [])
    if not isinstance(offs, list):
        raise CaseError('case %r: "now_offsets" must be a list of seconds' % cid)
    for o in offs:
        _need_int(o, 'case %r: now_offsets entry' % cid)
        if o == 0 or abs(o) > 400 * 86400:
            raise CaseError('case %r: now_offsets entry %r must be non-zero and within 400 days' % (cid, o))
    errs = c.get('expect_errors', [])
    if not isinstance(errs, list):
        raise CaseError('case %r: "expect_errors" must be a list of SQL error numbers' % cid)
    for e in errs:
        _need_int(e, 'case %r: expect_errors entry' % cid)
    if 'expect_return' in c:
        _need_int(c['expect_return'], 'case %r: "expect_return"' % cid)
    if c.get('main_path') and 'expect_return' not in c and not ('return' in (c.get('ignore') or [])
                                                                and 'expect_range' in c):
        raise CaseError('case %r: "main_path": true needs "expect_return", or "ignore": ["return"] with "expect_range" '
                        '(undefined or random return)' % cid)
    if 'expect_sql_none' in c:
        # third review (Step 3c): absolute "no SQL in this case" on both sides; with expect_diff use per_side
        if c['expect_sql_none'] is not True:
            raise CaseError('case %r: "expect_sql_none" must be true' % cid)
        if 'expect_diff' in c:
            raise CaseError('case %r: top-level "expect_sql_none" with "expect_diff": put it in per_side' % cid)
        if c.get('expect_sql_contains') or c.get('expect_rows') and any(c['expect_rows'].values()):
            raise CaseError('case %r: "expect_sql_none" with SQL text or non-zero row expectations' % cid)
    validate_no_sql_fields(c, cid)
    rows = c.get('expect_rows', {})
    if not isinstance(rows, dict):
        raise CaseError('case %r: "expect_rows" must be an object {"DB.Table": change}' % cid)
    for k, v in rows.items():
        if v is not None:   # phase 009: null = counted by the runner, asserted per side (per_side / expect_diff)
            _need_int(v, 'case %r: expect_rows %r' % (cid, k))
        if unknown_templates(k) or not re.fullmatch(r'[A-Za-z0-9_]+(\.[A-Za-z0-9_]+)?\.[A-Za-z0-9_{}]+', k):
            raise CaseError('case %r: expect_rows key %r: expected DB.Table or DB.schema.Table' % (cid, k))
        if k.split('.')[0].lower() == FORBIDDEN_DB:
            raise CaseError('case %r: expect_rows names the database `account` (K001)' % cid)
    reasons = c.get('reasons', {})
    if not isinstance(reasons, dict):
        raise CaseError('case %r: "reasons" must be an object {key: text}' % cid)
    if set(reasons) - set(REASON_TEXT_KEYS):
        raise CaseError('case %r: unknown "reasons" key(s) %s (allowed: %s)'
                        % (cid, sorted(set(reasons) - set(REASON_TEXT_KEYS)), list(REASON_TEXT_KEYS)))
    if 'expect_range' in c:
        r = c['expect_range']
        if not (isinstance(r, list) and len(r) == 2):
            raise CaseError('case %r: "expect_range" must be [low, high]' % cid)
        _need_int(r[0], 'case %r: expect_range' % cid)
        _need_int(r[1], 'case %r: expect_range' % cid)
        if r[0] > r[1]:
            raise CaseError('case %r: "expect_range" must be [low, high]' % cid)
        if wide_range(r):
            # Review of c40cd18, finding 7: a near-full range checks (almost) nothing.
            _need_reason(reasons.get('expect_range'), 'case %r: "expect_range" %r spans %d values (>= 2^31): it'
                         % (cid, r, r[1] - r[0] + 1))
    used = [k for k in REASON_KEYS if c.get(k)]
    for k in used:
        text = reasons.get(k)
        if text is None and len(used) == 1:
            text = c.get('reason')
        if not isinstance(text, str) or len(text.strip()) < 8:
            raise CaseError('case %r: "%s" needs a reason ("reasons": {"%s": "..."})' % (cid, k, k))
    for s in _strings(c.get('args', [])):
        if bad_ips(s):
            raise CaseError('case %r: IP-like argument outside the allow-list %s: refused' % (cid, ', '.join(ALLOWED_NETS)))
    for i, a in enumerate(c.get('args', []) if isinstance(c.get('args'), list) else []):
        if not isinstance(a, dict):
            continue
        if a.get('view') == 'ptr' and (a.get('type') != 'out' or a.get('init') or a.get('fields') or a.get('preset')):
            raise CaseError('case %r: argument %d: view "ptr" only on an out buffer without init / fields / preset' % (cid, i))
        raw = assembled_bytes(a)
        if raw is not None and bad_ips(raw.decode('latin-1')):
            raise CaseError('case %r: argument %d: IP-like value outside the allow-list %s in the assembled buffer: refused'
                            % (cid, i, ', '.join(ALLOWED_NETS)))
    validate_phase009_fields(c, cid)


def _need_reason(v, what):
    if not isinstance(v, str) or len(v.strip()) < MIN_REASON:
        raise CaseError('%s needs a reason of at least %d characters' % (what, MIN_REASON))


# ---------------------------------------------------------------------------
# Phase 009: expect_diff, expect_sql_contains / expect_sql_absent, per_side
# ---------------------------------------------------------------------------
def sql_regex_problem(rx):
    """None if an expect_sql_contains / expect_sql_absent regex is narrow enough, else why not: at least 8
    characters, a top-level literal run of MIN_SQL_LITERAL+ characters, and found in none of the generic
    SQL probe texts (same idea as expect_log: a regex that finds any statement proves nothing)."""
    try:
        r = re.compile(rx)
    except re.error as e:
        return 'not a valid regex (%s)' % e
    if len(rx) < 8:
        return 'shorter than 8 characters'
    try:
        runs = literal_runs(rx)
    except Exception as e:   # compiled already; a parser difference is a refusal, not a crash
        return 'cannot read its literal parts (%s)' % e
    if not any(len(x) >= MIN_SQL_LITERAL for x in runs):
        return 'no top-level literal run of %d+ characters (literal parts %r)' % (MIN_SQL_LITERAL, runs)
    for p in _SQL_PROBES + _PROBES:
        if r.search(p):
            return 'it is found in the generic probe text %r' % p
    return None


def sql_regex_list(v, what):
    """expect_sql_contains / expect_sql_absent value: one regex or a non-empty list of regexes."""
    lst = [v] if isinstance(v, str) else v
    if not isinstance(lst, list) or not lst or not all(isinstance(x, str) and x for x in lst):
        raise CaseError('%s must be a regex string or a non-empty list of regex strings' % what)
    for x in lst:
        why = sql_regex_problem(x)
        if why:
            raise CaseError('%s %r is too wide: %s' % (what, x, why))
    return lst


def _check_range(r, reasons, what):
    if not (isinstance(r, list) and len(r) == 2):
        raise CaseError('%s: "expect_range" must be [low, high]' % what)
    _need_int(r[0], '%s: expect_range' % what)
    _need_int(r[1], '%s: expect_range' % what)
    if r[0] > r[1]:
        raise CaseError('%s: "expect_range" must be [low, high]' % what)
    if wide_range(r):
        _need_reason(reasons.get('expect_range'), '%s: "expect_range" %r spans %d values (>= 2^31): it'
                     % (what, r, r[1] - r[0] + 1))


def validate_expect_diff(c, cid):
    """"expect_diff": {"fields": [...], "fix": "<id>", "reason": "...", "pairs": ["<label>-<label>", ...]}.
    For a listed pair every listed field must differ and every other field must match (compare.py)."""
    ed = c['expect_diff']
    keys = {'fields', 'fix', 'reason', 'pairs'}
    if not isinstance(ed, dict) or set(ed) != keys:
        raise CaseError('case %r: "expect_diff" needs exactly %s' % (cid, sorted(keys)))
    fl = ed['fields']
    if not isinstance(fl, list) or not fl or len(set(map(str, fl))) != len(fl) or \
            not all(isinstance(f, str) and f in EXPECT_DIFF_FIELDS for f in fl):
        raise CaseError('case %r: expect_diff "fields" must be a non-empty list of distinct names from %s, not %r'
                        % (cid, list(EXPECT_DIFF_FIELDS), fl))
    if not isinstance(ed['fix'], str) or not FIX_ID_RX.fullmatch(ed['fix']):
        raise CaseError('case %r: expect_diff "fix" must be a fix id such as "009-S2" (2-32 of A-Z a-z 0-9 . _ -), '
                        'not %r' % (cid, ed['fix']))
    _need_reason(ed['reason'], 'case %r: expect_diff' % cid)
    pl = ed['pairs']
    if not isinstance(pl, list) or not pl or len(set(map(str, pl))) != len(pl) or \
            not all(isinstance(p, str) and p in PAIRS for p in pl):
        raise CaseError('case %r: expect_diff "pairs" must be a non-empty list of distinct pairs from %s, not %r'
                        % (cid, list(PAIRS), pl))
    ign = c.get('ignore') or []
    for f in fl:
        hit = [k for k in EXPECT_DIFF_IGNORE.get(f, ()) if k in ign]
        if hit:
            raise CaseError('case %r: expect_diff field %r is ignored by the case (%s): a difference could never be '
                            'seen' % (cid, f, hit))
    if 'rows' in fl and not c.get('expect_rows'):
        raise CaseError('case %r: expect_diff field "rows" needs the tables in the top-level "expect_rows" (the runner '
                        'counts only those; a null value counts without asserting)' % cid)


def validate_per_side(c, cid):
    """"per_side": {"<a | b | original | baseline-006 | rebuilt>": {assertions}}: absolute assertions
    (PER_SIDE_KEYS) evaluated only on the side that run letter or DLL label names, with the same rules
    as at the top level. A per-side expect_rows key must be a top-level expect_rows key with value null
    (counted by the runner, asserted here)."""
    ps = c['per_side']
    if not isinstance(ps, dict) or not ps:
        raise CaseError('case %r: "per_side" must be {"<side>": {assertions}} with sides from %s'
                        % (cid, list(PER_SIDE_SELECTORS)))
    top_rows = c.get('expect_rows') or {}
    reasons = c.get('reasons') or {}
    for sel, a in ps.items():
        what = 'case %r per_side %r' % (cid, sel)
        if sel not in PER_SIDE_SELECTORS:
            raise CaseError('%s: unknown side (allowed: %s)' % (what, list(PER_SIDE_SELECTORS)))
        if not isinstance(a, dict) or not a or set(a) - set(PER_SIDE_KEYS):
            raise CaseError('%s: must be a non-empty object of %s, not %r' % (what, list(PER_SIDE_KEYS), a))
        if 'expect_return' in a:
            _need_int(a['expect_return'], '%s: "expect_return"' % what)
        if 'expect_range' in a:
            _check_range(a['expect_range'], reasons, what)
        if 'expect_rows' in a:
            er = a['expect_rows']
            if not isinstance(er, dict) or not er:
                raise CaseError('%s: "expect_rows" must be a non-empty object {"DB.Table": change}' % what)
            for k, v in er.items():
                _need_int(v, '%s: expect_rows %r' % (what, k))
                if k not in top_rows or top_rows[k] is not None:
                    raise CaseError('%s: expect_rows key %r must also be a top-level expect_rows key with value null '
                                    '(the runner counts only top-level keys)' % (what, k))
        if 'expect_exception' in a:
            v = a['expect_exception']
            if v is not None and not (isinstance(v, str) and EXCEPTION_RX.fullmatch(v)):
                raise CaseError('%s: "expect_exception" must be null (no exception) or a code such as "0xC0000005", '
                                'not %r' % (what, v))
        if 'expect_errors' in a:
            ee = a['expect_errors']
            if not isinstance(ee, list) or not ee:
                raise CaseError('%s: "expect_errors" must be a non-empty list of SQL error numbers' % what)
            for e in ee:
                _need_int(e, '%s: expect_errors entry' % what)
            _need_reason(reasons.get('expect_errors'), '%s: "expect_errors" ("reasons": {"expect_errors": "..."})' % what)
        if 'expect_sql_literal' in a:
            sql_literal_list(a['expect_sql_literal'], c, what)
        rel = [k for k in RELATIVE_KEYS if k in a]
        if rel:
            validate_relative(c, cid, sel, a, rel, what)
        ed = c.get('expect_diff') if isinstance(c.get('expect_diff'), dict) else {}
        fixed = {'b'} | {PAIR_SIDES[p][1] for p in (ed.get('pairs') or []) if p in PAIR_SIDES}
        if 'expect_log' in a and sel in fixed and 'log' in (ed.get('fields') or []):
            # review of 4810bd3: the fixed side's added lines of a listed log field get no export-name allowance
            for v in (a['expect_log'] if isinstance(a['expect_log'], list) else [a['expect_log']]):
                for rx in ([v.get('line'), v.get('after')] if isinstance(v, dict) else [v]):
                    why = log_literal_problem(rx, None) if isinstance(rx, str) else None
                    if why:
                        raise CaseError('%s: expect_log %r on the fixed side of a listed "log" field is too wide: %s'
                                        % (what, rx, why))
        if 'expect_http_calls' in a:
            validate_http_calls(c, a, sel in fixed and 'http' in (ed.get('fields') or []), what)
        if 'expect_sql_rows' in a:
            validate_sql_rows(a['expect_sql_rows'], 'sql' in (ed.get('fields') or []), what)
        skip = ('expect_rows', 'expect_sql_contains', 'expect_sql_absent', 'expect_exception', 'expect_errors',
                'expect_sql_literal', 'expect_http_calls', 'expect_sql_rows') + RELATIVE_KEYS
        sub = {k: c[k] for k in ('id', 'dll', 'export', 'args', 'http', 'stdout', 'reasons') if k in c}
        sub.update({k: v for k, v in a.items() if k not in skip})
        validate_no_sql_fields(sub, '%s per_side %s' % (cid, sel),
                               blank_ok=sel in fixed and 'log' in (ed.get('fields') or []))
        for k in ('expect_sql_contains', 'expect_sql_absent'):
            if k in a:
                sql_regex_list(a[k], '%s: "%s"' % (what, k))


def validate_sql_rows(v, sql_listed, what):
    """Round 5: per_side "expect_sql_rows": [{"statement": <regex>, "rows": <int>}], only in a case whose expect_diff
    lists "sql": a kept statement (same text on both sides) whose row count (sp_cursoropen @p5, else the event's
    row_count) changed, declared on both sides of the pair (compare.py, sql_change_problem). The regex fully
    matches the decoded, normalised statement and has the width of an expect_sql_contains regex."""
    if not sql_listed:
        raise CaseError('%s: "expect_sql_rows" only in a case whose expect_diff lists "sql"' % what)
    if not isinstance(v, list) or not v:
        raise CaseError('%s: "expect_sql_rows" must be a non-empty list of {"statement": <regex>, "rows": <int>}' % what)
    for i, it in enumerate(v):
        w = '%s: expect_sql_rows %d' % (what, i)
        if not isinstance(it, dict) or set(it) != {'statement', 'rows'} or not isinstance(it['statement'], str):
            raise CaseError('%s must be {"statement": <regex>, "rows": <int>}, not %r' % (w, it))
        _need_int(it['rows'], '%s: "rows"' % w)
        if it['rows'] < 0:
            raise CaseError('%s: "rows" must be 0 or more' % w)
        why = sql_regex_problem(it['statement'])
        if why:
            raise CaseError('%s: "statement" %r is too wide: %s' % (w, it['statement'], why))


def validate_http_calls(c, a, fixed_http, what):
    """Third review of the compare tool: "expect_http_calls" only on the fixed side of a listed "http" field, next to
    its expect_http, in a case with a stub mode ("200" / "500"); a non-empty list of {"fn": <stub-bound WinInet
    function>, <every recorded argument of that function>} (HTTP_CALL_FIELDS), nothing else."""
    if not fixed_http:
        raise CaseError('%s: "expect_http_calls" only on the fixed side of an expect_diff pair with "http" in its '
                        'fields' % what)
    if 'expect_http' not in a:
        raise CaseError('%s: "expect_http_calls" needs "expect_http" in the same set (the request lines)' % what)
    if c.get('http') not in ('200', '500'):
        raise CaseError('%s: "expect_http_calls" needs a stub "http" mode ("200" or "500")' % what)
    v = a['expect_http_calls']
    if not isinstance(v, list) or not v:
        raise CaseError('%s: "expect_http_calls" must be a non-empty list of calls' % what)
    for i, x in enumerate(v):
        want = HTTP_CALL_FIELDS.get(x.get('fn')) if isinstance(x, dict) else None
        if want is None or set(x) != {'fn'} | set(want):
            raise CaseError('%s: expect_http_calls[%d] must be {"fn": one of %s, and exactly its recorded arguments '
                            '(%s)}, not %r' % (what, i, sorted(HTTP_CALL_FIELDS),
                                              HTTP_CALL_FIELDS.get(x.get('fn') if isinstance(x, dict) else None,
                                                                   'per function'), x))


def validate_relative(c, cid, sel, a, keys, what):
    """009 Step 2: expect_log_absent / expect_http_none (RELATIVE_KEYS) only in a case with expect_diff, on a
    side (run letter or label) of one of its pairs; expect_log_absent: a non-empty list of regexes, each as
    narrow as an expect_log regex and, being searched, not found in any probe line; expect_http_none: true,
    in a case with an "http" mode (the runner records the calls; a stub mode lets the other side's request
    be seen). Review of d72db58: each needs its field (log / http) in expect_diff fields, and an absent regex
    gets no export-name allowance (compare.py consumes the entries in order, one removed line each)."""
    ed = c.get('expect_diff')
    if keys == ['expect_sql_none'] and 'expect_diff' not in c:
        # third review (Step 3c): absolute use (e.g. a self run); compare.py needs the capture proven live
        if a['expect_sql_none'] is not True:
            raise CaseError('%s: "expect_sql_none" must be true' % what)
        return
    if not isinstance(ed, dict) or not isinstance(ed.get('pairs'), list):
        raise CaseError('%s: %s only in a case with "expect_diff": absence is asserted against the other side of an '
                        'expect_diff pair' % (what, keys))
    sides = {'a', 'b'} | {s for p in ed['pairs'] if p in PAIR_SIDES for s in PAIR_SIDES[p]}
    if sel not in sides:
        raise CaseError('%s: %s on a side that is in none of the expect_diff pairs %s' % (what, keys, ed['pairs']))
    fields = ed.get('fields') if isinstance(ed.get('fields'), list) else []
    if 'expect_log_absent' in a and 'log' not in fields:
        raise CaseError('%s: "expect_log_absent" needs "log" in expect_diff fields (the removed lines are a log '
                        'difference)' % what)
    if 'expect_http_none' in a and 'http' not in fields:
        raise CaseError('%s: "expect_http_none" needs "http" in expect_diff fields' % what)
    if 'expect_sql_none' in a:
        if a['expect_sql_none'] is not True:
            raise CaseError('%s: "expect_sql_none" must be true' % what)
        if 'sql' not in fields:
            raise CaseError('%s: "expect_sql_none" needs "sql" in expect_diff fields' % what)
    if 'expect_log_absent' in a:
        v = a['expect_log_absent']
        if not isinstance(v, list) or not v:
            raise CaseError('%s: "expect_log_absent" must be a non-empty list of regexes' % what)
        for rx in v:
            r = _regex(rx, '%s: expect_log_absent' % what)
            if len(rx) < 8 or evidence_too_wide(r, log=True) or any(r.search(p) for p in _PROBES + _LOG_PROBES):
                raise CaseError('%s: expect_log_absent %r is too wide (matches arbitrary text)' % (what, rx))
            why = log_literal_problem(rx, None)   # review of d72db58: no export-name allowance for an absent line
            if why:
                raise CaseError('%s: expect_log_absent %r is too wide: %s' % (what, rx, why))
    if 'expect_http_none' in a:
        if a['expect_http_none'] is not True:
            raise CaseError('%s: "expect_http_none" must be true' % what)
        if c.get('http') not in HTTP_MODES:
            raise CaseError('%s: "expect_http_none" needs an "http" mode on the case (the calls are recorded and the '
                            'other side\'s request must reach the stub)' % what)


def sql_escape(s):
    """The T-SQL literal body of s: every quote doubled (SqlSafe.h, D026)."""
    return s.replace("'", "''")


def sql_literal_list(v, c, what):
    """per_side "expect_sql_literal": [{"arg": <index>} | {"text": "..."}, optional "part": true, "plain": true +
    "reason"] (review of b2fffb9). Each item names a string whose escaped form (quotes doubled) must be a
    literal of the side's raw SQL. An item without a quote proves nothing about escaping: refused unless
    "plain": true with a reason. Returns [(escaped, part, description)]."""
    if not isinstance(v, list) or not v:
        raise CaseError('%s: "expect_sql_literal" must be a non-empty list of {"arg": <index>} or {"text": "..."}' % what)
    args = c.get('args') if isinstance(c.get('args'), list) else []
    out = []
    for i, it in enumerate(v):
        w = '%s: expect_sql_literal %d' % (what, i)
        if not isinstance(it, dict) or len({'arg', 'text'} & set(it)) != 1 or \
                set(it) - {'arg', 'text', 'part', 'plain', 'reason'}:
            raise CaseError('%s must be {"arg": <index>} or {"text": "..."} (optional "part", "plain" + "reason"), not %r'
                            % (w, it))
        for k in ('part', 'plain'):
            if k in it and not isinstance(it[k], bool):
                raise CaseError('%s: "%s" must be true or false' % (w, k))
        if 'arg' in it:
            k = it['arg']
            if not isinstance(k, int) or isinstance(k, bool) or not 0 <= k < len(args):
                raise CaseError('%s: "arg" %r is not an argument index of the case' % (w, k))
            a = args[k] if isinstance(args[k], dict) else {}
            if a.get('type') != 'str' or not isinstance(a.get('value'), str):
                raise CaseError('%s: argument %d is %r, not a "str" argument with a string value' % (w, k, a.get('type')))
            val, desc = a['value'], 'arg %d' % k
        else:
            val, desc = it['text'], 'text'
            if not isinstance(val, str):
                raise CaseError('%s: "text" must be a string' % w)
        if not val:
            raise CaseError('%s: an empty string proves nothing' % w)
        esc = sql_escape(val)
        if esc == val:
            if not it.get('plain'):
                raise CaseError('%s: %r has no quote, so its escaped literal equals the unescaped one and proves nothing '
                                'about escaping (set "plain": true with a "reason" if that is intended)' % (w, val))
            _need_reason(it.get('reason'), '%s: "plain": true' % w)
        elif 'plain' in it:
            raise CaseError('%s: "plain" only for a string without a quote' % w)
        if 'reason' in it and not it.get('plain'):
            raise CaseError('%s: "reason" only with "plain": true' % w)
        out.append((esc, bool(it.get('part')), '%s %r' % (desc, val)))
    return out


def validate_expect_diff_assertions(c, cid):
    """Review of b2fffb9, findings 2 and 3: an intended difference is accepted only with an absolute assertion
    of what the fixed side shows. For every pair "<X>-<Y>" in expect_diff "pairs" the fixed side is Y (run
    side B; per_side "b" or "<Y>"), and every listed field needs there (FIXED_SIDE_KEYS):
    return -> expect_return / expect_range, out -> expect_buffers, log -> expect_log, stdout -> expect_stdout,
    http -> expect_http, sql -> expect_sql_contains / expect_sql_literal / expect_sql_absent, exception ->
    expect_exception (null or a code). rows -> every top-level expect_rows key null, and a number for each
    key on both sides of the pair (per_side "a" / "<X>" and "b" / "<Y>"): the run-level row excuse uses only
    declared numbers, never the observed ones."""
    ed = c['expect_diff']
    ps = c.get('per_side') or {}
    top_rows = c.get('expect_rows') or {}
    for pair in ed['pairs']:
        x, y = PAIR_SIDES[pair]
        fixed = [ps[s] for s in ('b', y) if isinstance(ps.get(s), dict)]
        orig = [ps[s] for s in ('a', x) if isinstance(ps.get(s), dict)]
        for f in ed['fields']:
            if f == 'rows':
                if any(v is not None for v in top_rows.values()):
                    raise CaseError('case %r: expect_diff field "rows": every top-level expect_rows key must be null '
                                    '(count only) and get its number per side in per_side' % cid)
                for side, sets, names in (('fixed', fixed, ('b', y)), ('original', orig, ('a', x))):
                    have = {k for s in sets for k in (s.get('expect_rows') or {})}
                    if set(top_rows) - have:
                        raise CaseError('case %r: expect_diff field "rows" for pair %s: the %s side (per_side "%s" or '
                                        '"%s") declares no expect_rows number for %s (the row excuse uses declared '
                                        'numbers only)' % (cid, pair, side, names[0], names[1],
                                                           sorted(set(top_rows) - have)))
                continue
            keys = FIXED_SIDE_KEYS[f]

            def counts(s, k):
                """Review of r3: an expect_log of empty lines only ({"line_exact": ""}) asserts nothing."""
                if k != 'expect_log' or k not in s:
                    return k in s
                v = s[k] if isinstance(s[k], list) else [s[k]]
                return any(not (isinstance(x, dict) and x.get('line_exact') == '') for x in v)
            if not any(counts(s, k) for s in fixed for k in keys):
                raise CaseError('case %r: expect_diff field %r for pair %s: the fixed side (per_side "b" or "%s") has '
                                'no absolute assertion on it (one of %s): a difference alone says nothing about what the '
                                'fix shows' % (cid, f, pair, y, list(keys)))


def validate_phase009_fields(c, cid):
    if 'expect_diff' in c:
        validate_expect_diff(c, cid)
    for k in ('expect_sql_contains', 'expect_sql_absent'):
        if k in c:
            sql_regex_list(c[k], 'case %r: "%s"' % (cid, k))
    if 'per_side' in c:
        validate_per_side(c, cid)
    if c.get('no_sql') and ('expect_sql_contains' in c or any(
            'expect_sql_contains' in a or 'expect_sql_literal' in a
            for a in (c.get('per_side') or {}).values() if isinstance(a, dict))):
        raise CaseError('case %r: "no_sql" with "expect_sql_contains" / "expect_sql_literal": a case without SQL cannot '
                        'contain SQL' % cid)
    # A null (count-only) expect_rows key must be asserted somewhere, else it is a vacuous declaration.
    nulls = {k for k, v in (c.get('expect_rows') or {}).items() if v is None}
    used = {k for a in (c.get('per_side') or {}).values() for k in (a.get('expect_rows') or {})}
    if 'rows' in ((c.get('expect_diff') or {}).get('fields') or []):
        used |= nulls
    if nulls - used:
        raise CaseError('case %r: expect_rows key(s) %s are null (count only) but no per_side expect_rows or expect_diff '
                        '"rows" uses them' % (cid, sorted(nulls - used)))
    if 'expect_diff' in c:
        validate_expect_diff_assertions(c, cid)


def _regex(rx, what, groups=0):
    if not isinstance(rx, str) or not rx:
        raise CaseError('%s must be a non-empty regex string' % what)
    try:
        r = re.compile(rx)
    except re.error as e:
        raise CaseError('%s %r: %s' % (what, rx, e))
    if r.groups < groups:
        raise CaseError('%s %r needs a capture group' % (what, rx))
    return r


def wide_range(r):
    return r[1] - r[0] >= WIDE_RANGE


def _sre():
    try:
        import re._parser as p
        import re._constants as k
    except ImportError:   # Python < 3.11
        import sre_parse as p
        import sre_constants as k
    return p, k


def _top_items(pattern):
    p, k = _sre()
    return list(p.parse(pattern)), k


def _literal_run(items, i, step, k):
    """Characters of the run of LITERAL items starting at index i, walking by step."""
    out = []
    while 0 <= i < len(items) and items[i][0] is k.LITERAL:
        out.append(chr(items[i][1]))
        i += step
    return ''.join(out if step > 0 else reversed(out))


def literal_runs(pattern):
    """The runs of consecutive top-level literal characters of a regex (escapes resolved)."""
    items, k = _top_items(pattern)
    runs, cur = [], []
    for op, av in items:
        if op is k.LITERAL:
            cur.append(chr(av))
        elif cur:
            runs.append(''.join(cur))
            cur = []
    if cur:
        runs.append(''.join(cur))
    return runs


def mask_unbounded(pattern):
    """Review of c40cd18, finding 3: None if group 1 is a top-level group with at least MASK_CONTEXT
    literal characters directly before it and directly after it (a closing literal, not the end of the
    text), else why not. So "exec (.*)", "IP = (.*)", "^.([\\s\\S]*)", "(?s)\\A.(.*)\\Z" are refused."""
    items, k = _top_items(pattern)
    for i, (op, av) in enumerate(items):
        if op is k.SUBPATTERN and av[0] == 1:
            before = _literal_run(items, i - 1, -1, k)
            after = _literal_run(items, i + 1, 1, k)
            if len(before) < MASK_CONTEXT:
                return 'group 1 needs %d+ literal characters directly before it (found %r)' % (MASK_CONTEXT, before)
            if len(after) < MASK_CONTEXT:
                return ('group 1 needs a closing literal of %d+ characters directly after it (found %r): an '
                        'unbounded group would reach the end of the text' % (MASK_CONTEXT, after))
            return None
    return 'group 1 is not a top-level group (inside a repeat, an alternative or a lookaround)'


def mask_too_wide(r):
    """A mask regex is refused if its group 1 is not bounded by literal text on both sides
    (mask_unbounded), or if group 1 can be its whole match on a probe text (e.g. "(.*)",
    "^([\\s\\S]*)$", "(x)"): a mask must keep compared context around the part it hides."""
    if mask_unbounded(r.pattern):
        return True
    for p in _PROBES:
        for m in r.finditer(p):
            if m.group(1) is not None and m.group(0) == m.group(1):
                return True
    return False


def mask_bytes(text):
    """Length of masked text in bytes of the original buffer: the runner writes a control byte as
    "&#N;", which counts as one."""
    return len(re.sub(r'&#\d{1,3};', '.', text))


def evidence_too_wide(r, log=False):
    """An evidence regex that fully matches an arbitrary probe text proves nothing. For expect_log the
    probes include normalised log-line shapes ("<HHMMSS>|x", "<HHMMSS>|SomeExport ")."""
    return any(r.fullmatch(p) for p in _PROBES + (_LOG_PROBES if log else ()))


HTTP_MIN_PATH = 6
HTTP_METHOD_RX = re.compile(r'^(GET|POST|HEAD|PUT|DELETE|OPTIONS) ')
HTTP_VERSION_RX = re.compile(r' ?HTTP/1\.?[01]?$')


def http_literal_problem(pattern):
    """Review of 4810bd3: None if the expect_http regex holds a literal run of HTTP_MIN_PATH+ characters once the
    method ("GET ") and the version (" HTTP/1.1") are taken off, else why not."""
    try:
        runs = literal_runs(pattern)
    except Exception as e:
        return 'cannot read its literal parts (%s)' % e
    rest = [HTTP_VERSION_RX.sub('', HTTP_METHOD_RX.sub('', r)) for r in runs]
    if any(len(r) >= HTTP_MIN_PATH for r in rest):
        return None
    return ('it holds no literal path of %d+ characters beyond the method and the version (literal parts %r)'
            % (HTTP_MIN_PATH, runs))


def log_literal_problem(pattern, export):
    """Finding 6: None if the expect_log regex holds the export name or a literal run of MIN_LOG_LITERAL+
    characters beyond the "<HHMMSS>|" prefix, else why not."""
    try:
        runs = literal_runs(pattern)
    except Exception as e:   # the regex compiled already; a parser difference is a refusal, not a crash
        return 'cannot read its literal parts (%s)' % e
    rest = [r[len(LOG_PREFIX):] if r.startswith(LOG_PREFIX) else r for r in runs]
    if export and any(export in r for r in rest):
        return None
    if any(len(r) >= MIN_LOG_LITERAL for r in rest):
        return None
    return ('it holds neither the export name nor a literal of %d+ characters beyond the "%s" prefix (literal '
            'parts %r)' % (MIN_LOG_LITERAL, LOG_PREFIX, runs))


def arg_types(c):
    return [a.get('type') if isinstance(a, dict) else None for a in (c.get('args') or [])]


def validate_no_sql_fields(c, cid, blank_ok=False):
    """006-02 final round: "no_sql" main path, its evidence (expect_buffers / expect_http / ptr view /
    expect_stdout / expect_log / return_only) and "mask". Raises CaseError."""
    types = arg_types(c)
    if 'no_sql' in c:
        _need_reason(c['no_sql'], 'case %r: "no_sql"' % cid)
        if not c.get('main_path'):
            raise CaseError('case %r: "no_sql" is a main-path rule: it needs "main_path": true' % cid)
        for k in ('expect_rows', 'expect_errors'):
            if c.get(k):
                raise CaseError('case %r: "no_sql" with "%s": a case without SQL has no rows / SQL errors' % (cid, k))
    if 'return_only' in c:
        _need_reason(c['return_only'], 'case %r: "return_only"' % cid)
        if 'no_sql' not in c:
            raise CaseError('case %r: "return_only" is evidence of a "no_sql" main path only' % cid)
        if types:
            raise CaseError('case %r: "return_only" only for an export without arguments (its return is its only '
                            'output)' % cid)
        if (c.get('dll'), c.get('export')) not in RETURN_ONLY_EXPORTS:
            # Review of c40cd18, finding 4: the case passing no argument is not enough; the export's
            # prototype must take none and its return must be its only output.
            raise CaseError('case %r: "return_only" only for %s (prototype without arguments, return value is the '
                            'only output), not %s.%s' % (cid, ', '.join('%s.%s' % k for k in sorted(RETURN_ONLY_EXPORTS)),
                                                         c.get('dll'), c.get('export')))
        if 'expect_return' not in c and 'expect_range' not in c:
            raise CaseError('case %r: "return_only" needs "expect_return" or "expect_range"' % cid)
        if 'expect_return' not in c and isinstance(c.get('expect_range'), list) and len(c['expect_range']) == 2 \
                and all(isinstance(x, int) for x in c['expect_range']) and wide_range(c['expect_range']):
            raise CaseError('case %r: "return_only" with a near-full "expect_range" %r: the return check proves '
                            'nothing' % (cid, c['expect_range']))
    if 'expect_out_unchanged' in c:
        # third review (Step 3c): "left as filled" is asserted explicitly, over the whole buffer
        ou = c['expect_out_unchanged']
        if not isinstance(ou, list) or not ou or len(set(map(str, ou))) != len(ou):
            raise CaseError('case %r: "expect_out_unchanged" must be a non-empty list of distinct argument indexes'
                            % cid)
        for k in ou:
            _need_int(k, 'case %r: expect_out_unchanged entry' % cid)
            if not 0 <= k < len(types) or types[k] not in ('out', 'buf'):
                raise CaseError('case %r: expect_out_unchanged %r is not an out / buf argument' % (cid, k))
            arg = c['args'][k]
            if arg.get('preset') or arg.get('view') == 'ptr':
                raise CaseError('case %r: expect_out_unchanged %d: a preset or "ptr" buffer is not modelled byte for '
                                'byte' % (cid, k))
            if str(k) in (c.get('expect_buffers') or {}):
                raise CaseError('case %r: argument %d both in expect_buffers and expect_out_unchanged' % (cid, k))
    if 'expect_buffers' in c:
        eb = c['expect_buffers']
        if not isinstance(eb, dict) or not eb:
            raise CaseError('case %r: "expect_buffers" must be {"<arg index>": {"text": ...} | {"hex": ...}}' % cid)
        for k, v in eb.items():
            if not re.fullmatch(r'\d{1,2}', k) or int(k) >= len(types):
                raise CaseError('case %r: expect_buffers key %r is not an argument index' % (cid, k))
            if types[int(k)] not in ('out', 'buf'):
                raise CaseError('case %r: expect_buffers argument %s is %r: only out / buf arguments (an input echoed '
                                'back proves nothing)' % (cid, k, types[int(k)]))
            if not isinstance(v, dict) or len(v) != 1 or not (isinstance(v.get('text'), str)
                                                              or isinstance(v.get('hex'), str)):
                raise CaseError('case %r: expect_buffers %s must be {"text": "..."} or {"hex": "..."}' % (cid, k))
            val = v.get('text', v.get('hex'))
            if not val:
                raise CaseError('case %r: expect_buffers %s: an empty expected value proves nothing' % (cid, k))
            if 'hex' in v and (not re.fullmatch(r'[0-9a-f]+', val) or len(val) % 2 or set(val) == {'0'}):
                raise CaseError('case %r: expect_buffers %s: hex must be lower-case byte pairs, not all zero' % (cid, k))
            arg = c['args'][int(k)] if isinstance(c['args'][int(k)], dict) else {}
            init = arg.get('init') or ''
            if 'text' in v and init and v['text'] == init:
                raise CaseError('case %r: expect_buffers %s equals the buffer\'s own init: proves nothing' % (cid, k))
            if 'hex' in v:
                # Review of c40cd18, finding 5: hex is a prefix match, so it must differ from the bytes the
                # runner put there before the call, and be long enough to mean something.
                if arg.get('preset'):
                    raise CaseError('case %r: expect_buffers %s: hex evidence on a preset buffer is refused (the '
                                    'preset bytes are not modelled here)' % (cid, k))
                want = bytes.fromhex(val)
                before = assembled_bytes(arg) or b''
                before = (before + bytes(len(want)))[:len(want)]
                if want == before:
                    raise CaseError('case %r: expect_buffers %s: hex %s equals the buffer\'s own init / fields bytes '
                                    'over its length: proves nothing' % (cid, k, val))
                if len(want) < MIN_HEX_BYTES:
                    _need_reason((c.get('reasons') or {}).get('expect_buffers'),
                                 'case %r: expect_buffers %s: hex of %d byte(s) (< %d)' % (cid, k, len(want),
                                                                                         MIN_HEX_BYTES))
    for key in ('expect_http', 'expect_log'):
        if key in c:
            # 009 Step 2: expect_http / expect_log may be a non-empty list (review of d72db58: on the fixed side of a
            # listed field each entry is exactly one request / added line, in list order); an expect_log entry may
            # be {"line": "<regex>", "file": "<log file, dates as <DATE>>", "after": "<regex>"} ("file" names its
            # log file, "after" the kept line it follows; review of 4810bd3: both optional, "after" as narrow as a log
            # regex). Review of 4810bd3: an expect_http regex needs a literal path of HTTP_MIN_PATH+ characters.
            vals = c[key] if isinstance(c[key], list) else [c[key]]
            if not vals:
                raise CaseError('case %r: "%s" must be a regex or a non-empty list of entries' % (cid, key))
            for v in vals:
                regs = [v]
                if key == 'expect_log' and isinstance(v, dict) and 'line_exact' in v:
                    # third review (Step 3c): an empty log line (a bare "\r\n"), in a named file; review of r3: only
                    # as an added line of a listed "log" field (positional delta), never as evidence on its own
                    if not blank_ok:
                        raise CaseError('case %r: "expect_log" entry %r: "line_exact" only in the per_side set of the '
                                        'fixed side of an expect_diff with "log" in its fields (an empty line is no '
                                        'evidence on its own)' % (cid, v))
                    if v['line_exact'] != '' or 'line' in v or set(v) - {'file', 'line_exact', 'after'} or \
                            not isinstance(v.get('file'), str) or not v['file'].strip() or \
                            ('after' in v and (not isinstance(v['after'], str) or not v['after'].strip())):
                        raise CaseError('case %r: "expect_log" entry %r: {"line_exact": "", "file": "<name>"} '
                                        '("after" optional) is an empty line of that file; other lines use "line"'
                                        % (cid, v))
                    regs = [v['after']] if 'after' in v else []
                elif key == 'expect_log' and isinstance(v, dict):
                    if 'line' not in v or set(v) - {'file', 'line', 'after'} or \
                            any(not isinstance(v[k], str) or not v[k].strip() for k in v):
                        raise CaseError('case %r: "expect_log" entry %r must be a regex or {"line": "<regex>", '
                                        '"file": "<name>", "after": "<regex>"} ("file" and "after" optional)' % (cid, v))
                    regs = [v['line']] + ([v['after']] if 'after' in v else [])
                for v in regs:
                    r = _regex(v, 'case %r: "%s"' % (cid, key))
                    if len(v) < 8 or evidence_too_wide(r, log=key == 'expect_log'):
                        raise CaseError('case %r: "%s" %r is too wide (matches arbitrary text)' % (cid, key, v))
                    why = log_literal_problem(v, c.get('export')) if key == 'expect_log' else http_literal_problem(v)
                    if why:
                        raise CaseError('case %r: "%s" %r is too wide: %s' % (cid, key, v, why))
    if 'expect_http' in c and c.get('http') not in ('200', '500'):
        raise CaseError('case %r: "expect_http" needs "http": "200" or "500" (a request must reach the stub)' % cid)
    if 'expect_stdout' in c:
        if not isinstance(c['expect_stdout'], str) or not c['expect_stdout']:
            raise CaseError('case %r: "expect_stdout" must be a non-empty string' % cid)
        if not c.get('stdout'):
            raise CaseError('case %r: "expect_stdout" needs "stdout": true' % cid)
    if 'mask' in c:
        ms = c['mask']
        if not isinstance(ms, list) or not ms:
            raise CaseError('case %r: "mask" must be a list of {"field", "regex", "reason"}' % cid)
        for i, m in enumerate(ms):
            if not isinstance(m, dict) or set(m) != {'field', 'regex', 'reason'}:
                raise CaseError('case %r: mask %d needs exactly "field", "regex", "reason"' % (cid, i))
            if m['field'] not in MASK_FIELDS:
                raise CaseError('case %r: mask %d field must be one of %s' % (cid, i, MASK_FIELDS))
            _need_reason(m['reason'], 'case %r: mask %d' % (cid, i))
            r = _regex(m['regex'], 'case %r: mask %d regex' % (cid, i), groups=1)
            why = mask_unbounded(m['regex'])
            if why:
                raise CaseError('case %r: mask %d regex %r is not narrow: %s' % (cid, i, m['regex'], why))
            if mask_too_wide(r):
                raise CaseError('case %r: mask %d regex %r is not narrow (group 1 can be the whole match)'
                                % (cid, i, m['regex']))
            if m['field'] in (c.get('ignore') or []):
                raise CaseError('case %r: mask %d on field %r, which the case ignores anyway' % (cid, i, m['field']))


def has_evidence_key(c):
    return any(k in c for k in ('expect_buffers', 'expect_http', 'expect_stdout', 'expect_log', 'return_only')) or any(
        isinstance(a, dict) and a.get('view') == 'ptr' for a in (c.get('args') or []))


def validate_exempt(spec):
    """Top-level "main_path_exempt": {"<Export>": {"kind": <kind>, "reason": "<reason>"}} (review of
    c40cd18, findings 1 and 2; replaces "main_path_unreachable"). kind is one of EXEMPT_KINDS:
    - unreachable: no input reaches the export's success branch (e.g. it throws before any SQL);
    - unobservable: the reachable main path has no effect the runner, the capture or the row counts see;
    - undefined_behaviour: the branch depends on undefined behaviour of the original (e.g. uninitialised
      stack), which the rebuilt replaces by a defined value on purpose.
    The export has cases in this file (of one DLL only), none of them with "main_path": true.
    Returns {(dll, export): (kind, reason)}."""
    if 'main_path_unreachable' in spec:
        raise CaseError('cases file: "main_path_unreachable" is replaced by "main_path_exempt": '
                        '{"<Export>": {"kind": "unreachable", "reason": "..."}}')
    mu = spec.get('main_path_exempt', {})
    if not isinstance(mu, dict):
        raise CaseError('cases file: "main_path_exempt" must be {"<Export>": {"kind": ..., "reason": ...}}')
    out = {}
    for exp, v in mu.items():
        if not isinstance(v, dict) or set(v) != {'kind', 'reason'}:
            raise CaseError('main_path_exempt %r: needs exactly "kind" and "reason"' % exp)
        if v['kind'] not in EXEMPT_KINDS:
            raise CaseError('main_path_exempt %r: kind %r is not one of %s' % (exp, v['kind'], EXEMPT_KINDS))
        _need_reason(v['reason'], 'main_path_exempt %r' % exp)
        mine = [c for c in spec['cases'] if c.get('export') == exp]
        dlls = sorted({c.get('dll') for c in mine})
        if not mine:
            raise CaseError('main_path_exempt %r: no case of this export in the file' % exp)
        if len(dlls) != 1:
            raise CaseError('main_path_exempt %r: cases of this export in both DLLs %s: ambiguous' % (exp, dlls))
        if any(c.get('main_path') for c in mine):
            raise CaseError('main_path_exempt %r: a case of this export declares "main_path": true' % exp)
        out[(dlls[0], exp)] = (v['kind'], v['reason'])
    return out


def validate_cases(spec):
    """At least one case; every id valid and unique across the file; "dll" exactly Database or Clan
    (no default); the 006-02 fields (validate_case_fields), the IP allow-list on arguments and
    setup_sql, the config keys. Returns [(id, dll)] in file order."""
    cases = spec.get('cases') if isinstance(spec, dict) else None
    if not isinstance(cases, list) or not cases:
        raise CaseError('cases file: no cases')
    if 'main_path_unreachable' in spec:
        validate_exempt(spec)   # raises with the replacement key
    extra = set(spec) - TOP_KEYS
    if extra:
        raise CaseError('cases file: unknown top-level key(s) %s' % sorted(extra))
    cfg = spec.get('config', {})
    if not isinstance(cfg, dict):
        raise CaseError('cases file: "config" must be an object')
    for k, v in cfg.items():
        if k not in CONFIG_KEYS:
            raise CaseError('cases file: config key %r is not supported (only %s: the rebuilt reads no other config '
                            'value)' % (k, sorted(CONFIG_KEYS)))
        if CONFIG_KEYS[k] is int:
            _need_int(v, 'config %s' % k)
        elif not isinstance(v, str):
            raise CaseError('config %s must be a string' % k)
    stmts = spec.get('setup_sql', [])
    if not isinstance(stmts, list) or not all(isinstance(s, str) for s in stmts):
        raise CaseError('cases file: "setup_sql" must be a list of strings')
    for i, s in enumerate(stmts, 1):
        if bad_ips(s):
            raise CaseError('setup_sql statement %d: IP-like literal outside the allow-list: refused' % i)
    out, seen = [], set()
    for c in cases:
        cid = c.get('id') if isinstance(c, dict) else None
        if not isinstance(cid, str) or not CASE_ID_RX.fullmatch(cid):
            raise CaseError('cases file: bad case id %r' % (cid,))
        if cid in seen:
            raise CaseError('cases file: duplicate case id %r' % cid)
        seen.add(cid)
        if c.get('dll') not in DLL_KINDS:
            raise CaseError('cases file: case %r: "dll" must be exactly "Database" or "Clan", not %r'
                            % (cid, c.get('dll')))
        validate_case_fields(c, cid)
        if c.get('no_sql') and not has_evidence_key(c):
            raise CaseError('case %r: "no_sql" main path without evidence (expect_buffers, expect_http, a "ptr" view, '
                            'expect_stdout, expect_log or return_only)' % cid)
        out.append((cid, c['dll']))
    validate_exempt(spec)
    return out


def runner_order(spec):
    """Case ids in the order dll-runner calls them: Database.dll cases, then Clan.dll cases."""
    v = validate_cases(spec)
    return [i for k in DLL_KINDS for i, d in v if d == k]


def known_guids(raw_text):
    """GUIDs written in the cases file (inputs, fixture): known test values, kept verbatim."""
    return {m.group(0).lower() for m in GUID_RX.finditer(raw_text)} | {NIL_GUID}


def guid_shape_letters(g):
    out = []
    for part in g.split('-'):
        up = any('A' <= c <= 'F' for c in part)
        lo = any('a' <= c <= 'f' for c in part)
        out.append('M' if up and lo else 'U' if up else 'L' if lo else 'N')
    return ''.join(out)


class GuidNumbering:
    """Same numbering as dll_runner.cpp GuidToken: unknown GUID -> <GUID#n:SHAPE>, n by first
    appearance in the run side. Identity through the map file: one HMAC-SHA256 per line (key =
    comparison password, message = lower-case GUID). The GUID value itself is never stored."""

    def __init__(self, key, map_path=None, known=()):
        self.key = key.encode('ascii')
        self.known = set(known) | {NIL_GUID}
        self.digests = []
        if map_path and os.path.exists(map_path):
            for line in open(map_path, encoding='ascii').read().split():
                if not re.fullmatch(r'[0-9a-f]{64}', line):
                    raise CaseError('GUID map file: bad line')
                self.digests.append(line)

    def token(self, g):
        low = g.lower()
        if low in self.known:
            return g
        d = hmac.new(self.key, low.encode('ascii'), hashlib.sha256).hexdigest()
        if d not in self.digests:
            self.digests.append(d)
        return '<GUID#%d:%s>' % (self.digests.index(d) + 1, guid_shape_letters(g))


# setup_sql runs as sysadmin (Windows auth) on the comparison instance: refuse anything that
# reaches outside it, changes the server, runs dynamic SQL or names the `account` database.
SETUP_SQL_DENY = [
    (re.compile(r'(?i)\bOPEN\s*ROWSET\b'), 'OPENROWSET'),
    (re.compile(r'(?i)\bOPEN\s*DATASOURCE\b'), 'OPENDATASOURCE'),
    (re.compile(r'(?i)\bOPEN\s*QUERY\b'), 'OPENQUERY'),
    (re.compile(r'(?i)\bsp_addlinkedserver\b|\bsp_addlinkedsrvlogin\b|\bsp_serveroption\b'), 'linked server'),
    (re.compile(r'(?i)\bsp_configure\b|\bRECONFIGURE\b'), 'sp_configure / RECONFIGURE'),
    (re.compile(r'(?i)\bxp_\w+'), 'xp_ extended procedure (xp_cmdshell...)'),
    (re.compile(r'(?i)\bsp_executesql\b|\bsp_sqlexec\b'), 'dynamic SQL'),
    (re.compile(r'(?i)\bEXEC(?:UTE)?\s*\('), 'EXEC( dynamic SQL'),
    (re.compile(r'(?i)\bEXEC(?:UTE)?\s+@'), 'EXEC @variable'),
    (re.compile(r'(?i)\bEXEC(?:UTE)?\b.*\bAT\s+\w'), 'EXEC ... AT linked server'),
    # four-part name server.db.schema.object (schema may be empty: server.db..object)
    (re.compile(r'(?i)(?<![\w.])[A-Za-z_#@][\w@#$]*\s*\.\s*[A-Za-z_#@][\w@#$]*\s*\.\s*(?:[A-Za-z_#@][\w@#$]*)?\s*\.\s*'
                r'[A-Za-z_#@][\w@#$]*'), 'four-part (server-qualified) name'),
    (re.compile(r'(?i)(?<![\w])account(?![\w])'), 'the word `account` (K001)'),
]


# Four-part name with any quoting: a part is [bracketed], "quoted" or a plain identifier, so
# [10.0.0.5].db.dbo.t, [SRV-01]..., "a b"... are caught. Server.db..object (empty schema) counts.
_PART = r'(?:\[[^\]]*\]|"[^"]*"|[A-Za-z_#@][\w@#$]*)'
FOUR_PART_QUOTED = re.compile(r'(?<![\w.\]"])%s\s*\.\s*(?:%s)?\s*\.\s*(?:%s)?\s*\.\s*%s' % (_PART, _PART, _PART, _PART))


def setup_sql_problem(stmt, variants=None):
    """Reason the statement is refused, or None. Checked twice: on the raw text and with comments
    removed (so OPEN/**/ROWSET is caught, and '--' inside a string cannot hide the rest). Brackets
    and double quotes are dropped and whitespace collapsed, so [sp_configure], "account",
    OPEN  ROWSET... are caught. String-concatenation tricks inside allowed statements are not
    (see Known limits in 006-01-SUMMARY.md); dynamic SQL itself is refused.
    006-02: only the templates {YYMM} {YY} {MM} {YYYYMMDD} are allowed; the statement is checked as
    written and in every filled form (fill_variants), and IP-like literals must be allow-listed."""
    unk = unknown_templates(stmt)
    if unk:
        return 'unknown template %s (allowed: %s)' % (unk[0], ', '.join('{%s}' % t for t in TEMPLATES))
    if variants is None:
        variants = fill_variants(stmt)
    for f in [stmt] + [x for x in variants if x != stmt]:
        form = '' if f is stmt else ' (filled template form)'
        if bad_ips(f):
            return 'IP-like literal outside the allow-list' + form
        why = _setup_sql_problem_text(f)
        if why:
            return why + form
    return None


def _setup_sql_problem_text(stmt):
    no_block = re.sub(r'/\*.*?\*/', ' ', stmt, flags=re.S)
    no_comments = re.sub(r'--[^\n]*', ' ', no_block)
    for s in (stmt, no_block, no_comments):
        if FOUR_PART_QUOTED.search(s):   # checked before brackets / quotes are dropped
            return 'four-part (server-qualified) name'
        flat = re.sub(r'\s+', ' ', re.sub(r'[\[\]"`]', '', s))
        for rx, why in SETUP_SQL_DENY:
            if rx.search(flat):
                return why
    return None


# ---------------------------------------------------------------------------
# Guards
# ---------------------------------------------------------------------------
def guard_server(server):
    """Only the comparison instance, spelled exactly, is accepted. Checked before any connection."""
    s = (server or '').strip()
    if s.lower() != TARGET.lower():
        refuse("target '%s' is not %s. The default instance (., (local), localhost, MSSQLSERVER, "
               "127.0.0.1) and any other server are never written to." % (s, TARGET))
    return TARGET


def guard_db(name):
    if name.strip().strip('[]').lower() == FORBIDDEN_DB:
        refuse('database `account` belongs to another application (K001): never touched')


def connect(server, database='master'):
    import pyodbc
    guard_server(server)
    cn = pyodbc.connect('Driver=%s;Server=%s;Database=%s;Trusted_Connection=yes;' % (DRIVER, TARGET, database),
                        autocommit=True, timeout=15)
    verify_instance(cn)
    return cn


def verify_instance(cn):
    row = cn.cursor().execute("SELECT CAST(SERVERPROPERTY('InstanceName') AS nvarchar(128)), "
                              "CAST(SERVERPROPERTY('MachineName') AS nvarchar(128))").fetchone()
    if not row or (row[0] or '').upper() != INSTANCE:
        cn.close()
        refuse('connected server reports instance %r, not %s' % (row[0] if row else None, INSTANCE))


def exec_all(cn, sql, params=()):
    """Execute and drain every result set / message (RESTORE reports progress as messages)."""
    cur = cn.cursor()
    cur.execute(sql, *params) if params else cur.execute(sql)
    rows = []
    while True:
        try:
            if cur.description:
                rows.extend(cur.fetchall())
        except Exception:
            pass
        if not cur.nextset():
            break
    return rows


def opt(args, name, default=None):
    if name in args:
        i = args.index(name)
        if i + 1 >= len(args):
            raise SystemExit('%s needs a value' % name)
        return args[i + 1]
    return default


# ---------------------------------------------------------------------------
# Service
# ---------------------------------------------------------------------------
def sc(*a):
    r = subprocess.run(['sc.exe'] + list(a), capture_output=True, text=True, errors='replace')
    return r.returncode, r.stdout + r.stderr


def service_state():
    rc, out = sc('query', SERVICE)
    m = re.search(r'STATE\s*:\s*\d+\s+(\w+)', out)
    ex = re.search(r'WIN32_EXIT_CODE\s*:\s*(\d+)', out)
    return (m.group(1) if m else 'UNKNOWN'), (int(ex.group(1)) if ex else None), out


def wait_state(want, seconds):
    t0 = time.time()
    while time.time() - t0 < seconds:
        st, ex, _ = service_state()
        if st == want:
            return st, ex
        if want == 'RUNNING' and st == 'STOPPED':
            return st, ex       # crashed during start
        time.sleep(1)
    return service_state()[:2]


def cmd_status(args):
    st, ex, _ = service_state()
    print('%s: %s (last exit code %s)' % (SERVICE, st, ex))


def cmd_start(args):
    st, ex, _ = service_state()
    if st != 'RUNNING':
        rc, out = sc('start', SERVICE)
        if rc != 0 and 'already been started' not in out:
            if 'Access is denied' in out or rc == 5:
                raise SystemExit('ACCESS DENIED starting %s (needs elevation). Nothing changed.' % SERVICE)
            print(out.strip())
        st, ex = wait_state('RUNNING', 90)
    if st != 'RUNNING':
        raise SystemExit('%s did not reach RUNNING (state %s, exit code %s). See the instance ERRORLOG and the '
                         'Application event log.' % (SERVICE, st, ex))
    for _ in range(30):   # recovery of master/model may take a moment after RUNNING
        try:
            connect(TARGET).close()
            print('%s: RUNNING, instance name verified' % SERVICE)
            return
        except Refused:
            raise
        except Exception:
            time.sleep(2)
    raise SystemExit('%s is RUNNING but no connection within 60 s' % SERVICE)


def cmd_stop(args):
    st, ex, _ = service_state()
    if st == 'STOPPED':
        print('%s: already STOPPED' % SERVICE)
        return
    rc, out = sc('stop', SERVICE)
    if rc != 0 and 'not been started' not in out:
        if 'Access is denied' in out or rc == 5:
            raise SystemExit('ACCESS DENIED stopping %s (needs elevation): stop it manually' % SERVICE)
        print(out.strip())
    st, ex = wait_state('STOPPED', 90)
    print('%s: %s' % (SERVICE, st))
    if st != 'STOPPED':
        raise SystemExit(1)


# ---------------------------------------------------------------------------
# Secret
# ---------------------------------------------------------------------------
def lock_acl(path, is_dir=False):
    """Current user, Administrators, SYSTEM only (same as lock_acl in tools/deploy-local-test.py)."""
    user = os.environ['USERDOMAIN'] + '\\' + os.environ['USERNAME']
    k = ':(OI)(CI)F' if is_dir else ':F'
    r = subprocess.run(['icacls', path, '/inheritance:r', '/grant:r', user + k, '*S-1-5-32-544' + k, '*S-1-5-18' + k],
                       capture_output=True, text=True, errors='replace')
    if r.returncode:
        raise SystemExit('icacls %s failed rc=%d' % (path, r.returncode))


def new_password(n=28):
    alphabet = string.ascii_letters + string.digits + '-_.'
    while True:
        pw = ''.join(secrets.choice(alphabet) for _ in range(n))
        if any(c.islower() for c in pw) and any(c.isupper() for c in pw) and any(c.isdigit() for c in pw):
            return pw


def read_secret():
    if not os.path.exists(SECRET_FILE):
        raise SystemExit('missing %s: run the "secret" command first' % SECRET_FILE)
    pw = open(SECRET_FILE, encoding='ascii').read().strip()
    if not re.fullmatch(r'[A-Za-z0-9._-]{16,64}', pw):
        raise SystemExit('%s: unexpected content (not printed)' % SECRET_FILE)
    return pw


def cmd_secret(args):
    os.makedirs(SECRET_DIR, exist_ok=True)
    if os.path.exists(SECRET_FILE):
        lock_acl(SECRET_FILE)
        print('comparison login password already exists: kept (%s, not printed)' % SECRET_FILE)
        return
    # Lock the empty file first, then write.
    open(SECRET_FILE, 'w').close()
    lock_acl(SECRET_FILE)
    with open(SECRET_FILE, 'w', encoding='ascii') as f:
        f.write(new_password() + '\n')
    print('created %s (random password of %s, not printed)' % (SECRET_FILE, LOGIN))


# ---------------------------------------------------------------------------
# Restore / grant / fixture / snapshot
# ---------------------------------------------------------------------------
def cmd_guard_test(args):
    bad = ['.', '(local)', 'localhost', '127.0.0.1', 'MSSQLSERVER', '(local)\\MSSQLSERVER', '.\\MSSQLSERVER',
           'localhost\\MSSQLSERVER', 'tcp:127.0.0.1,1433', '', 'localhost\\SQLEXPRESS', '(local)\\SQLEXPRESS2019']
    ok = True
    for s in bad:
        try:
            guard_server(s)
            print('  NOT REFUSED (bug): %r' % s)
            ok = False
        except Refused:
            print('  refused as expected: %r' % s)
    try:
        guard_server(TARGET)
        print('  accepted: %r' % TARGET)
    except Refused:
        ok = False
    for d in ('account', '[account]', 'ACCOUNT'):
        try:
            guard_db(d)
            print('  NOT REFUSED (bug): database %r' % d)
            ok = False
        except Refused:
            print('  refused as expected: database %r' % d)
    # setup_sql deny-list (offline: nothing is executed).
    bad_sql = [
        "SELECT * FROM OPENROWSET('SQLNCLI', 'Server=.;Trusted_Connection=yes;', 'SELECT 1')",
        "select * from openrowset (bulk 'c:\\x', single_blob) x",
        "SELECT * FROM OPENDATASOURCE('SQLNCLI', 'Data Source=.').master.sys.databases",
        "SELECT * FROM OpenQuery(srv, 'SELECT 1')",
        "SELECT * FROM OPEN/**/ROWSET('x','y','z')",
        "EXEC sp_addlinkedserver N'x'",
        "EXEC [sp_configure] 'show advanced options', 1",
        "EXEC master..xp_cmdshell 'dir'",
        "EXEC [master].[dbo].[xp_cmdshell] 'dir'",
        "EXEC ('DROP DATABASE x')",
        "execute(N'select 1')",
        "EXEC sp_executesql N'select 1'",
        "DECLARE @s nvarchar(9) = N'x'; EXEC @s",
        "SELECT * FROM srv.AccountDB.dbo.CGameUser",
        "SELECT * FROM [srv].[AccountDB].[dbo].[CGameUser]",
        "SELECT * FROM srv . AccountDB .. CGameUser",
        "USE account",
        "SELECT * FROM [account].dbo.t",
        'SELECT * FROM "Account".dbo.t',
        "SELECT name FROM sys.databases WHERE name = 'account'",
        "SELECT '--' ; EXEC xp_cmdshell 'dir'",
        "SELECT '--'; EXEC/**/('select 1')",
        "SELECT * FROM [10.0.0.5].AccountDB.dbo.CGameUser",
        "SELECT * FROM [SRV-01].AccountDB.dbo.CGameUser",
        'SELECT * FROM "SRV-01".AccountDB.dbo.CGameUser',
        "SELECT * FROM [a b].[c d].[e f].[g h]",
        "SELECT * FROM [SRV-01].AccountDB..CGameUser",
    ]
    for s in bad_sql:
        why = setup_sql_problem(s)
        if why:
            print('  refused as expected (setup_sql, %s): %r' % (why, s))
        else:
            print('  NOT REFUSED (bug): setup_sql %r' % s)
            ok = False
    # 006-02: template forms of the deny-list, unknown templates, IP literals outside the allow-list.
    bad_tmpl = [
        "SELECT * INTO GameLogDB.dbo.LogonLog{YYMM} FROM OPENROWSET('SQLNCLI', 'Server=.;', 'SELECT 1')",
        "SELECT * FROM OPENDATASOURCE('SQLNCLI', 'Data Source=.').GameLogDB.dbo.LogonLog{YYMM}",
        "SELECT * FROM OPENQUERY(srv, 'SELECT * FROM LogonLog{YYMM}')",
        "EXEC sp_addlinkedserver N'srv{YY}'",
        "EXEC sp_configure 'x{MM}', 1",
        "EXEC master..xp_cmdshell 'dir {YYYYMMDD}'",
        "EXEC ('DROP TABLE GameLogDB.dbo.LogonLog{YYMM}')",
        "EXEC sp_executesql N'SELECT * FROM LogonLog{YYMM}'",
        "DECLARE @s nvarchar(30) = N'LogonLog{YYMM}'; EXEC @s",
        "EXEC p{MM} AT srv",
        "SELECT * FROM srv{YY}.GameLogDB.dbo.LogonLog{YYMM}",
        "SELECT * FROM [10.0.0.{MM}].GameLogDB.dbo.LogonLog{YYMM}",
        "SELECT * INTO account.dbo.t{YYMM} FROM GameLogDB.dbo.LogonLog1803",
        "SELECT TOP 0 * INTO GameLogDB.dbo.LogonLog{YYYY} FROM GameLogDB.dbo.LogonLog1803",
        "SELECT {yymm}",
        "INSERT INTO AccountDB.dbo.t (ip) VALUES ('10.1.2.3')",
        "INSERT INTO AccountDB.dbo.t (ip) VALUES ('1.10.0.0.5')",
        "INSERT INTO AccountDB.dbo.t (ip) VALUES ('256.1.1.1')",
        "INSERT INTO AccountDB.dbo.t (ip) VALUES ('127.0.0.010')",
    ]
    for s in bad_tmpl:
        why = setup_sql_problem(s)
        if why:
            print('  refused as expected (setup_sql, %s): %r' % (why, s))
        else:
            print('  NOT REFUSED (bug): setup_sql %r' % s)
            ok = False
    good_tmpl = ["SELECT TOP 0 * INTO GameLogDB.dbo.LogonLog{YYMM} FROM GameLogDB.dbo.LogonLog1803",
                 "INSERT INTO AccountDB.dbo.t (ip, d) VALUES ('127.0.0.1', '{YYYYMMDD}')",
                 "INSERT INTO AccountDB.dbo.t (ip) VALUES ('192.0.2.7'), ('198.51.100.20'), ('203.0.113.255')"]
    for s in good_tmpl:
        if setup_sql_problem(s):
            print('  REFUSED (bug): %r: %s' % (s, setup_sql_problem(s)))
            ok = False
        else:
            print('  accepted: %r -> %s' % (s, fill_variants(s)))
    # IP allow-list on case arguments (validate_cases).
    def one_case(arg):
        return {'cases': [{'id': 'c1', 'dll': 'Database', 'export': 'X', 'args': [arg]}]}
    for arg, want in ((
            {'type': 'str', 'value': '10.1.2.3'}, False),
            ({'type': 'str', 'value': 'x 172.16.0.1 y'}, False),
            ({'type': 'buf', 'size': 32, 'fields': [{'off': 0, 'str': '8.8.8.8'}]}, False),
            ({'type': 'out', 'size': 32, 'init': '1.2.3.4'}, False),
            ({'type': 'str', 'value': '127.000.0.1'}, False),
            ({'type': 'str', 'value': '127.0.0.1'}, True),
            ({'type': 'str', 'value': '203.0.113.9'}, True),
            ({'type': 'str', 'value': 'PTP-RUD001'}, True)):
        try:
            validate_cases(one_case(arg))
            got = True
        except CaseError:
            got = False
        print('  %s: case argument %r' % ('accepted' if got else 'refused', arg))
        if got != want:
            print('    ^ bug: expected %s' % ('accepted' if want else 'refused'))
            ok = False
    good_sql = json.load(open(os.path.join(HERE, 'cases', 'pilot.json'), encoding='utf-8')).get('setup_sql', [])
    for s in good_sql:
        if setup_sql_problem(s):
            print('  REFUSED (bug): pilot.json setup_sql %r' % s[:60])
            ok = False
    print('  accepted: the %d setup_sql statement(s) of cases/pilot.json' % len(good_sql))
    if '--probe-default' in args:
        # Second layer: even with a connection to the default instance in hand, verify_instance()
        # refuses. Read only: the probe runs one SELECT SERVERPROPERTY and nothing else.
        import pyodbc
        cn = pyodbc.connect('Driver=%s;Server=.;Database=master;Trusted_Connection=yes;ApplicationIntent=ReadOnly;'
                            % DRIVER, autocommit=True, timeout=15)
        try:
            verify_instance(cn)
            print('  NOT REFUSED (bug): verify_instance on the default instance')
            ok = False
        except Refused:
            print('  refused as expected: verify_instance on a live connection to the default instance')
    print('guard-test: %s' % ('PASS' if ok else 'FAIL'))
    if not ok:
        raise SystemExit(1)


def cmd_restore(args):
    server = opt(args, '--server', TARGET)
    guard_server(server)                       # before anything else, also in --dry-run
    dry = '--dry-run' in args
    for db in DATABASES:
        guard_db(db)
    if dry:
        for db, bak in DATABASES.items():
            print("dry-run: RESTORE DATABASE [%s] FROM DISK = N'%s' WITH REPLACE, RECOVERY, MOVE ... (on %s)"
                  % (db, os.path.join(BAK_DIR, bak), TARGET))
        return
    cn = connect(server)
    data_dir = exec_all(cn, "SELECT CAST(SERVERPROPERTY('InstanceDefaultDataPath') AS nvarchar(260))")[0][0].rstrip('\\')
    log_dir = exec_all(cn, "SELECT CAST(SERVERPROPERTY('InstanceDefaultLogPath') AS nvarchar(260))")[0][0].rstrip('\\')
    for db, bak in DATABASES.items():
        path = os.path.join(BAK_DIR, bak)
        if not os.path.exists(path):
            raise SystemExit('missing backup %s' % path)
        files = exec_all(cn, 'RESTORE FILELISTONLY FROM DISK = ?', (path,))
        moves = []
        for i, row in enumerate(files):
            logical, ftype = row[0], row[2]
            ext = '.ldf' if ftype == 'L' else ('.mdf' if i == 0 else '.ndf')
            dest = (log_dir if ftype == 'L' else data_dir) + '\\cmpdll_%s_%s%s' % (db, re.sub(r'[^A-Za-z0-9_]', '_', logical), ext)
            moves.append("MOVE N'%s' TO N'%s'" % (logical.replace("'", "''"), dest.replace("'", "''")))
        if exec_all(cn, 'SELECT COUNT(*) FROM sys.databases WHERE name = ?', (db,))[0][0]:
            exec_all(cn, 'ALTER DATABASE [%s] SET SINGLE_USER WITH ROLLBACK IMMEDIATE' % db)
        t0 = time.time()
        exec_all(cn, "RESTORE DATABASE [%s] FROM DISK = N'%s' WITH REPLACE, RECOVERY, %s"
                 % (db, path.replace("'", "''"), ', '.join(moves)))
        exec_all(cn, 'ALTER DATABASE [%s] SET MULTI_USER' % db)
        print('restored %-13s (%.1f s)' % (db, time.time() - t0))
    cn.close()


def cmd_grant(args):
    server = opt(args, '--server', TARGET)
    guard_server(server)
    pw = read_secret()
    cn = connect(server)
    # The password travels as a query parameter only.
    exec_all(cn, """
DECLARE @pw nvarchar(128) = ?;
IF SUSER_ID(N'%(l)s') IS NULL
    EXEC (N'CREATE LOGIN [%(l)s] WITH PASSWORD = ' + N'''' + @pw + N'''' + N', DEFAULT_DATABASE = [master], CHECK_POLICY = OFF, CHECK_EXPIRATION = OFF');
ELSE
    EXEC (N'ALTER LOGIN [%(l)s] WITH PASSWORD = ' + N'''' + @pw + N'''' + N', CHECK_POLICY = OFF; ALTER LOGIN [%(l)s] ENABLE');
""" % {'l': LOGIN}, (pw,))
    for db in DATABASES:
        guard_db(db)
        exec_all(cn, """
EXEC [%(d)s].sys.sp_executesql N'
IF USER_ID(N''%(l)s'') IS NOT NULL DROP USER [%(l)s];
CREATE USER [%(l)s] FOR LOGIN [%(l)s];
ALTER ROLE db_datareader ADD MEMBER [%(l)s];
ALTER ROLE db_datawriter ADD MEMBER [%(l)s];'""" % {'d': db, 'l': LOGIN})
    roles = exec_all(cn, "SELECT COUNT(*) FROM sys.server_role_members m JOIN sys.server_principals p "
                         "ON p.principal_id = m.member_principal_id WHERE p.name = ?", (LOGIN,))[0][0]
    cn.close()
    if roles:
        raise SystemExit('%s is member of a server role: remove it' % LOGIN)
    print('login %s ready on %s (db_datareader + db_datawriter on %d databases; password not printed)'
          % (LOGIN, TARGET, len(DATABASES)))


def cmd_fixture(args):
    if not args:
        raise SystemExit('fixture <cases.json>')
    server = opt(args[1:], '--server', TARGET)
    guard_server(server)
    cases = json.load(open(args[0], encoding='utf-8'))
    validate_cases(cases)
    stmts = cases.get('setup_sql', [])
    # Review fix 8: the filled forms are computed once; exactly the list that was checked is executed.
    plan = []
    for i, s in enumerate(stmts, 1):
        variants = fill_variants(s)   # templates: this month / day, and the next one near a boundary
        why = setup_sql_problem(s, variants)
        if why:
            refuse('setup_sql statement %d refused: %s' % (i, why))
        plan.append((s, variants))
    if not stmts:
        print('fixture: no setup_sql')
        return
    cn = connect(server)
    n = nt = 0
    for s, variants in plan:
        for f in variants:
            exec_all(cn, f)
            n += 1
            nt += f != s
    cn.close()
    print('fixture: %d statement(s) run on %s (%d with templates filled)' % (n, TARGET, nt))


def cmd_snapshot(args):
    if not args:
        raise SystemExit('snapshot <out.json>')
    server = opt(args[1:], '--server', TARGET)
    guard_server(server)
    cn = connect(server)
    res = {}
    for db in DATABASES:
        guard_db(db)
        rows = exec_all(cn, """
SELECT s.name + '.' + t.name, SUM(ps.row_count)
FROM [%(d)s].sys.tables t
JOIN [%(d)s].sys.schemas s ON s.schema_id = t.schema_id
JOIN [%(d)s].sys.dm_db_partition_stats ps ON ps.object_id = t.object_id AND ps.index_id IN (0, 1)
GROUP BY s.name, t.name""" % {'d': db})
        res[db] = {r[0]: int(r[1]) for r in rows}
    cn.close()
    json.dump(res, open(args[0], 'w', encoding='utf-8'), indent=1, sort_keys=True)
    print('snapshot: %d tables -> %s' % (sum(len(v) for v in res.values()), args[0]))


# ---------------------------------------------------------------------------
# Extended Events capture
# ---------------------------------------------------------------------------
def redact(text, pw, guids):
    if text is None:
        return None
    if pw:
        text = text.replace(pw, '<SECRET>')
    return GUID_RX.sub(lambda m: guids.token(m.group(0)), text)


def split_events(rows, side, expected, pw, guids, kinds=None, died=()):
    """Split XE rows (ordered by event_sequence) per case by the runner's markers.
    Checks (review finding 7): every marker carries the expected side tag (e.g. A-original);
    begin / end strictly paired, same id; no case twice; the case order equals the runner's case
    list. Raises CaseError on any mismatch. Returns (cases, order, outside).
    died (006-02 1e): DLL kinds whose runner process ended during the run (run.sh saw a non-zero
    exit). For those only: the open case of that DLL may lack its end marker (it is closed by the
    next begin marker or the end of the capture), and its cases may stop early (a prefix of its
    list). Everything else stays strict. kinds: {case id: DLL kind}."""
    kinds = kinds or {}
    died = set(died)
    if died:
        seen = []
        for name, seq, spid, db, batch, stmt, errno, sev, msg, result, nrows in rows:
            m = MARKER_RX.match(batch or '') if name == 'sql_batch_completed' else None
            if m and m.group(3) == 'begin':
                seen.append(m.group(2))
        # Order kept, cases of a died DLL cut after the last one that began.
        exp2 = []
        for k in DLL_KINDS:
            mine = [c for c in expected if kinds.get(c) == k]
            if k in died:
                began = [c for c in mine if c in seen]
                mine = mine[:mine.index(began[-1]) + 1] if began else []
            exp2 += mine
        expected = exp2
    cases, order, outside, current = {}, [], [], None
    for name, seq, spid, db, batch, stmt, errno, sev, msg, result, nrows in rows:
        text = batch if name == 'sql_batch_completed' else stmt
        if name == 'rpc_completed' and text and 'sp_reset_connection' in text:
            continue
        if name == 'sql_batch_completed' and (text or '').strip() == RUNNER_PROBE:
            continue   # dll-runner's own instance check on the marker connection
        if name == 'sql_batch_completed' and current is None and ROWS_PROBE_RX.match(text or ''):
            continue   # dll-runner's expect_rows count, sent outside the case markers (inside: kept)
        m = MARKER_RX.match(text or '') if name == 'sql_batch_completed' else None
        if m:
            mside, cid, what = m.groups()
            if mside != side:
                raise CaseError('marker of side %r in the capture of side %r' % (mside, side))
            if what == 'begin':
                if current is not None and kinds.get(current) in died and kinds.get(cid) != kinds.get(current):
                    current = None   # the died runner's open case ends where the next runner begins
                if current is not None:
                    raise CaseError('marker begin of %r before the end of %r' % (cid, current))
                if cid in cases:
                    raise CaseError('case %r marked twice' % cid)
                cases[cid] = []
                order.append(cid)
                current = cid
            else:
                if current != cid:
                    raise CaseError('marker end of %r while the open case is %r' % (cid, current))
                current = None
            continue
        if name == 'error_reported':
            ev = {'event': name, 'db': db, 'error_number': errno, 'severity': sev, 'message': redact(msg, pw, guids)}
        else:
            ev = {'event': name, 'db': db, 'text': redact(text, pw, guids), 'result': result, 'row_count': nrows}
        (cases[current] if current else outside).append(ev)
    if current is not None and kinds.get(current) not in died:
        raise CaseError('no end marker for case %r' % current)
    if order != expected:
        missing = [c for c in expected if c not in order]
        extra = [c for c in order if c not in expected]
        raise CaseError('marker order differs from the runner case list (missing %s, unexpected %s)'
                        % (missing, extra))
    return cases, order, outside


def xe_file(tag):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,40}', tag):
        raise SystemExit('bad tag')
    return os.path.join(XE_DIR, 'cmpdll_%s.xel' % tag)


def cmd_capture_start(args):
    if not args:
        raise SystemExit('capture-start <tag>')
    server = opt(args[1:], '--server', TARGET)
    guard_server(server)
    os.makedirs(XE_DIR, exist_ok=True)
    # The service account writes the .xel files.
    r = subprocess.run(['icacls', XE_DIR, '/grant', SERVICE_SID_NAME + ':(OI)(CI)M'], capture_output=True, text=True,
                       errors='replace')
    if r.returncode:
        raise SystemExit('icacls on %s failed: %s' % (XE_DIR, (r.stdout + r.stderr).strip()))
    path = xe_file(args[0])
    for old in os.listdir(XE_DIR):
        if old.startswith('cmpdll_%s' % args[0]):
            os.remove(os.path.join(XE_DIR, old))
    cn = connect(server)
    exec_all(cn, "IF EXISTS (SELECT 1 FROM sys.server_event_sessions WHERE name = N'%s') DROP EVENT SESSION [%s] ON SERVER"
             % (XE_SESSION, XE_SESSION))
    who = "[sqlserver].[server_principal_name] = N'%s'" % LOGIN
    acts = 'ACTION (package0.event_sequence, sqlserver.session_id, sqlserver.database_name)'
    exec_all(cn, """
CREATE EVENT SESSION [%(s)s] ON SERVER
ADD EVENT sqlserver.sql_batch_completed (%(a)s WHERE (%(w)s)),
ADD EVENT sqlserver.rpc_completed (%(a)s WHERE (%(w)s)),
ADD EVENT sqlserver.error_reported (%(a)s WHERE ([severity] >= (11) AND %(w)s))
ADD TARGET package0.event_file (SET filename = N'%(f)s', max_file_size = (200))
WITH (EVENT_RETENTION_MODE = ALLOW_SINGLE_EVENT_LOSS, MAX_DISPATCH_LATENCY = 1 SECONDS,
      MAX_MEMORY = 16 MB, STARTUP_STATE = OFF)"""
             % {'s': XE_SESSION, 'a': acts, 'w': who, 'f': path.replace("'", "''")})
    exec_all(cn, 'ALTER EVENT SESSION [%s] ON SERVER STATE = START' % XE_SESSION)
    cn.close()
    print('capture started: %s' % path)


def cmd_capture_stop(args):
    if len(args) < 2:
        raise SystemExit('capture-stop <tag> <out.json> --cases <cases.json> --side <tag>-<original|rebuilt> '
                         '[--guid-map <file>]')
    server = opt(args[2:], '--server', TARGET)
    guard_server(server)
    cases_path = opt(args[2:], '--cases')
    side = opt(args[2:], '--side')
    map_path = opt(args[2:], '--guid-map')
    if not cases_path or not side or not re.fullmatch(r'[AB]-(original|rebuilt)', side):
        raise SystemExit('capture-stop needs --cases <cases.json> and --side A-original|A-rebuilt|B-original|B-rebuilt')
    raw = open(cases_path, encoding='utf-8').read()
    expected = runner_order(json.loads(raw))
    kinds = dict(validate_cases(json.loads(raw)))
    # 006-02 1e: run.sh passes the DLLs whose runner process ended early (comma list).
    died = [k for k in (opt(args[2:], '--died', '') or '').split(',') if k]
    if any(k not in DLL_KINDS for k in died):
        raise SystemExit('capture-stop: --died takes %s' % ','.join(DLL_KINDS))
    pw = read_secret()
    guids = GuidNumbering(pw, map_path, known_guids(raw))
    path = xe_file(args[0])
    try:
        rows, dropped = read_capture(server, path)
        cases, order, outside = split_events(rows, side, expected, pw, guids, kinds, died)
    finally:
        removed = 0
        for f in os.listdir(XE_DIR):
            if f.startswith('cmpdll_%s' % args[0]):
                try:
                    os.remove(os.path.join(XE_DIR, f))   # holds session GUIDs: delete after reading
                    removed += 1
                except OSError as e:
                    print('WARNING: could not delete %s: %s' % (f, e))
        if map_path and os.path.exists(map_path):
            os.remove(map_path)   # numbering of this side is complete
    json.dump({'events': len(rows), 'dropped': dropped, 'side': side, 'order': order, 'cases': cases,
               'outside_markers': outside, 'died': died}, open(args[1], 'w', encoding='utf-8'), indent=1)
    print('capture stopped: %d events, %d case(s), %d outside markers, markers paired and in runner order -> %s '
          '(%d .xel deleted)' % (len(rows), len(order), len(outside), args[1], removed))


def read_capture(server, path):
    """Stop the XE session, read its file target in event order, drop the session."""
    cn = connect(server)
    # error_reported cannot be in a NO_EVENT_LOSS session: the loss counters are recorded instead,
    # and compare.py reports any loss as a run-level DIFF.
    time.sleep(2)   # > MAX_DISPATCH_LATENCY
    lost = exec_all(cn, 'SELECT dropped_event_count, dropped_buffer_count FROM sys.dm_xe_sessions WHERE name = ?',
                    (XE_SESSION,))
    dropped = int(lost[0][0]) + int(lost[0][1]) if lost else -1
    exec_all(cn, 'ALTER EVENT SESSION [%s] ON SERVER STATE = STOP' % XE_SESSION)
    pattern = path[:-4] + '*.xel'
    rows = exec_all(cn, """
SELECT
  x.value('(event/@name)[1]', 'nvarchar(60)'),
  x.value('(event/action[@name="event_sequence"]/value)[1]', 'bigint'),
  x.value('(event/action[@name="session_id"]/value)[1]', 'int'),
  x.value('(event/action[@name="database_name"]/value)[1]', 'nvarchar(128)'),
  x.value('(event/data[@name="batch_text"]/value)[1]', 'nvarchar(max)'),
  x.value('(event/data[@name="statement"]/value)[1]', 'nvarchar(max)'),
  x.value('(event/data[@name="error_number"]/value)[1]', 'int'),
  x.value('(event/data[@name="severity"]/value)[1]', 'int'),
  x.value('(event/data[@name="message"]/value)[1]', 'nvarchar(max)'),
  x.value('(event/data[@name="result"]/text)[1]', 'nvarchar(40)'),
  x.value('(event/data[@name="row_count"]/value)[1]', 'bigint')
FROM (SELECT CAST(event_data AS xml) AS x FROM sys.fn_xe_file_target_read_file(?, NULL, NULL, NULL)) t
ORDER BY 2""", (pattern,))
    exec_all(cn, 'DROP EVENT SESSION [%s] ON SERVER' % XE_SESSION)
    cn.close()
    return rows, dropped


def cmd_split_test(args):
    """Offline self-test of split_events (no SQL Server): good capture accepted, broken ones refused."""
    pw = 'Dummy-key-for-split-test-0'
    exp = ['c1', 'c2']

    def mk(side, cid, what):
        return ('sql_batch_completed', 0, 0, 'master', "SELECT 'cmpdll:%s:%s:%s'" % (side, cid, what), None,
                None, None, None, 'OK', 1)

    def stmt(t):
        return ('rpc_completed', 0, 0, 'AccountDB', None, t, None, None, None, 'OK', 1)
    g1 = '0123ABCD-0000-4000-8000-00000000AAAA'
    good = [mk('A-original', 'c1', 'begin'), stmt('exec p ' + g1), mk('A-original', 'c1', 'end'),
            mk('A-original', 'c2', 'begin'), stmt('exec q ' + g1.lower() + ' ' + NIL_GUID),
            mk('A-original', 'c2', 'end')]
    ok = True
    cases, order, _ = split_events(good, 'A-original', exp, pw, GuidNumbering(pw))
    t1, t2 = cases['c1'][0]['text'], cases['c2'][0]['text']
    if order == exp and t1 == 'exec p <GUID#1:UNNNU>' and t2 == 'exec q <GUID#1:LNNNL> ' + NIL_GUID:
        print('  accepted: well-formed capture; same GUID in two cases -> same number, nil GUID kept')
    else:
        print('  FAIL: well-formed capture gave %r %r %r' % (order, t1, t2))
        ok = False
    bad = {
        'end marker dropped': [good[0], good[1], good[3], good[4], good[5]],
        'begin marker dropped': good[1:],
        'case missing (cases file lists a case without markers)': good[:3],
        'wrong side tag': [mk('B-original', 'c1', 'begin')] + good[1:],
        'case marked twice': good[:3] + good[:3] + good[3:],
        'order differs from the cases file': good[3:] + good[:3],
    }
    probe = ('sql_batch_completed', 0, 0, 'master', "SELECT /*cmpdll-rows*/ CAST(SUM(p.rows) AS varchar(20)) FROM "
             "[GameLogDB].sys.partitions p WHERE p.object_id = OBJECT_ID(N'[GameLogDB].[dbo].[LogonLog2612]') AND "
             "p.index_id IN (0, 1)", None, None, None, None, 'OK', 1)
    cases, _, outside = split_events([probe] + good[:2] + [probe] + good[2:] + [probe], 'A-original', exp, pw,
                                     GuidNumbering(pw))
    if not outside and len(cases['c1']) == 2 and len(cases['c2']) == 1:
        print('  accepted: expect_rows probes outside markers dropped, the one inside a case kept')
    else:
        print('  FAIL: expect_rows probe handling: outside %d, c1 %d events' % (len(outside), len(cases['c1'])))
        ok = False
    for what, rows in bad.items():
        try:
            split_events(rows, 'A-original', exp, pw, GuidNumbering(pw))
            print('  NOT REFUSED (bug): %s' % what)
            ok = False
        except CaseError as e:
            print('  refused as expected: %s (%s)' % (what, e))
    # 006-02 1e: a runner process that ended during case c1 of Database (no end marker, c2 never
    # began); Clan's case k1 ran after it in its own process.
    kinds = {'c1': 'Database', 'c2': 'Database', 'k1': 'Clan'}
    exp3 = ['c1', 'c2', 'k1']
    died_rows = [good[0], good[1], mk('A-original', 'k1', 'begin'), stmt('exec k'), mk('A-original', 'k1', 'end')]
    try:
        cases, order, _ = split_events(died_rows, 'A-original', exp3, pw, GuidNumbering(pw), kinds, ['Database'])
        if order == ['c1', 'k1'] and len(cases['c1']) == 1 and len(cases['k1']) == 1:
            print('  accepted: Database runner died during c1 (open case closed by Clan\'s begin, c2 never began)')
        else:
            print('  FAIL: died runner split gave %r' % (order,))
            ok = False
    except CaseError as e:
        print('  FAIL: died runner capture refused: %s' % e)
        ok = False
    bad_died = {
        'open case of a DLL not listed as died': (died_rows, []),
        'died DLL, a case skipped (c2 began, c1 never did)': (
            [mk('A-original', 'c2', 'begin'), stmt('exec q')] + died_rows[2:], ['Database']),
        'died Database, Clan case missing': (good[:2], ['Database']),
    }
    for what, (rows, dd) in bad_died.items():
        try:
            split_events(rows, 'A-original', exp3, pw, GuidNumbering(pw), kinds, dd)
            print('  NOT REFUSED (bug): %s' % what)
            ok = False
        except CaseError as e:
            print('  refused as expected: %s (%s)' % (what, e))
    # HMAC test vector shared with dll_runner.cpp (dummy key, dummy text).
    vec = hmac.new(b'test-key', b'0123abcd-0000-4000-8000-00000000aaaa', hashlib.sha256).hexdigest()
    print('  hmac test vector: %s' % vec)
    print('split-test: %s' % ('PASS' if ok else 'FAIL'))
    if not ok:
        raise SystemExit(1)


# ---------------------------------------------------------------------------
# Default instance: read-only before / after check
# ---------------------------------------------------------------------------
def cmd_default_baseline(args):
    """Read-only: database names and one row COUNT on the default instance. No other statement."""
    import pyodbc
    if not args:
        raise SystemExit('default-baseline <out.txt>')
    cn = pyodbc.connect('Driver=%s;Server=.;Database=master;Trusted_Connection=yes;ApplicationIntent=ReadOnly;'
                        % DRIVER, autocommit=True, timeout=15)
    cur = cn.cursor()
    names = [r[0] for r in cur.execute('SELECT name FROM sys.databases ORDER BY name').fetchall()]
    n = cur.execute('SELECT COUNT(*) FROM AccountDB.dbo.KGameUser').fetchone()[0]
    cn.close()
    with open(args[0], 'w', encoding='utf-8') as f:
        f.write('databases: %s\nAccountDB.dbo.KGameUser rows: %d\n' % (', '.join(names), n))
    print('default instance: %d databases, KGameUser rows %d -> %s' % (len(names), n, args[0]))


def cmd_scan_secret(args):
    """Search files for the comparison password (also UTF-16LE). Prints only paths, never the value.
    build/secrets/ itself is skipped. Exit 1 on any hit."""
    pw = read_secret().encode('ascii')
    needles = (pw, pw.decode('ascii').encode('utf-16-le'))
    skip = os.path.normcase(os.path.abspath(SECRET_DIR))
    hits = files = 0
    for p in args or [ROOT]:
        for root, dirs, names in os.walk(p) if os.path.isdir(p) else [(os.path.dirname(p), [], [os.path.basename(p)])]:
            dirs[:] = [d for d in dirs if d != '.git' and os.path.normcase(os.path.abspath(os.path.join(root, d))) != skip]
            for n in names:
                f = os.path.join(root, n)
                if os.path.normcase(os.path.abspath(f)).startswith(skip + os.sep):
                    continue
                files += 1
                try:
                    data = open(f, 'rb').read()
                except OSError:
                    continue
                if any(x in data for x in needles):
                    hits += 1
                    print('HIT: %s' % f)
    print('scan-secret: %d file(s) scanned, %d hit(s) (value not printed)' % (files, hits))
    if hits:
        raise SystemExit(1)


def cmd_check_cases(args):
    """Offline: the whole cases file (validate_cases, setup_sql deny-list and templates, IP
    allow-list). run.sh calls this first, in both modes. Exit 0 OK, 2 invalid, 3 refused."""
    if not args:
        raise SystemExit('check-cases <cases.json>')
    try:
        spec = json.load(open(args[0], encoding='utf-8'))
        listed = validate_cases(spec)
    except (CaseError, ValueError) as e:
        print('check-cases: INVALID: %s' % e)
        raise SystemExit(2)
    for i, s in enumerate(spec.get('setup_sql', []), 1):
        why = setup_sql_problem(s)
        if why:
            refuse('setup_sql statement %d refused: %s' % (i, why))
    nhttp = sum(1 for c in spec['cases'] if 'http' in c)
    print('check-cases: %s OK: %d case(s) (%d Database, %d Clan), %d http case(s), %d setup_sql statement(s)'
          % (args[0], len(listed), sum(1 for _, d in listed if d == 'Database'), sum(1 for _, d in listed if d == 'Clan'),
             nhttp, len(spec.get('setup_sql', []))))


def pid_alive(pid):
    import ctypes
    k32 = ctypes.windll.kernel32
    h = k32.OpenProcess(0x1000, False, int(pid))   # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return k32.GetLastError() != 87            # ERROR_INVALID_PARAMETER: no such process
    code = ctypes.c_ulong()
    ok = k32.GetExitCodeProcess(h, ctypes.byref(code))
    k32.CloseHandle(h)
    return not ok or code.value == 259             # STILL_ACTIVE


def process_created(pid):
    """Creation time of a running process (FILETIME as int), or None. With the pid it names one
    process even after the pid is reused (review fix 9)."""
    import ctypes
    k32 = ctypes.windll.kernel32
    k32.OpenProcess.restype = ctypes.c_void_p
    h = k32.OpenProcess(0x1000, False, int(pid))
    if not h:
        return None
    ft = [ctypes.c_ulonglong() for _ in range(4)]
    ok = k32.GetProcessTimes(ctypes.c_void_p(h), *[ctypes.byref(x) for x in ft])
    code = ctypes.c_ulong()
    alive = k32.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code)) and code.value == 259
    k32.CloseHandle(ctypes.c_void_p(h))
    return ft[0].value if ok and alive else None


LOCK_RX = re.compile(r'^pid=(\d+) created=(\d+) token=([0-9a-f]{32}) ')


def parse_lock(text):
    m = LOCK_RX.match(text or '')
    return {'pid': int(m.group(1)), 'created': int(m.group(2)), 'token': m.group(3)} if m else None


def lock_line(pid, token):
    created = process_created(pid)
    if created is None:
        raise SystemExit('lock: process %d is not running' % pid)
    return 'pid=%d created=%d token=%s started=%s\n' % (pid, created, token, time.strftime('%Y-%m-%d %H:%M:%S'))


def holder_alive(info):
    """The process that took the lock still runs (same pid AND same creation time)."""
    return bool(info) and process_created(info['pid']) == info['created']


def read_lock(path):
    """(text, info) of the lock file; text None if it does not exist; info None if unparsable.
    A file held open exclusively by another waiter (being checked) reads as ('', None)."""
    try:
        with open(path, encoding='ascii') as f:
            t = f.read()
        return t, parse_lock(t)
    except FileNotFoundError:
        return None, None
    except OSError:
        return '', None


def _delete_lock_if(path, pred):
    """Open the lock file exclusively (no sharing: nobody can read, replace or delete it meanwhile),
    read it through that handle, and mark it for deletion only if pred(info) holds. Returns True if
    deleted. No rename: what is checked is exactly what is deleted (review fix 9)."""
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.windll.kernel32
    k32.CreateFileW.restype = ctypes.c_void_p
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    GENERIC_READ, DELETE, OPEN_EXISTING = 0x80000000, 0x00010000, 3
    h = k32.CreateFileW(os.path.abspath(path), GENERIC_READ | DELETE, 0, None, OPEN_EXISTING, 0, None)
    if h in (None, ctypes.c_void_p(-1).value):
        return False
    try:
        buf = ctypes.create_string_buffer(512)
        got = wintypes.DWORD()
        k32.ReadFile(ctypes.c_void_p(h), buf, 511, ctypes.byref(got), None)
        info = parse_lock(buf.raw[:got.value].decode('ascii', 'replace'))
        if not pred(info):
            return False
        disp = ctypes.c_ubyte(1)   # FILE_DISPOSITION_INFO.DeleteFile = TRUE
        return bool(k32.SetFileInformationByHandle(ctypes.c_void_p(h), 4, ctypes.byref(disp), 1))
    finally:
        k32.CloseHandle(ctypes.c_void_p(h))


def _lock_pid(path):
    info = read_lock(path)[1]
    return info['pid'] if info else None


def acquire_lock(path, me):
    """Wait until the lock file can be created (O_CREAT | O_EXCL), write pid, process creation time
    and a fresh random token; return the token. Messages go to stderr. A lock whose holder no longer
    runs (pid gone, or pid reused: other creation time) or that stays unparsable is stale: it is
    deleted through an exclusive handle after re-checking its content (_delete_lock_if), so a lock
    another waiter has just created is never removed. Exits 2 if the caller dies while waiting."""
    import secrets
    token = secrets.token_hex(16)
    line = lock_line(me, token).encode('ascii')
    waited, last_note, bad_since = 0, -999, None
    while True:
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, line)
            os.close(fd)
            print('lock: acquired %s (pid %d)%s' % (path, me, ' after %d s' % waited if waited else ''),
                  file=sys.stderr, flush=True)
            return token
        except (FileExistsError, PermissionError):   # PermissionError: being deleted / checked right now
            pass
        text, info = read_lock(path)
        if text is not None:
            if info and not holder_alive(info):
                if _delete_lock_if(path, lambda i: i == info):
                    print('lock: cleared a stale lock of pid %d (no longer running)' % info['pid'], file=sys.stderr, flush=True)
                continue
            # A half-written or foreign file: stale after 30 s unparsable (a writer needs microseconds).
            bad_since = (bad_since if bad_since is not None else waited) if (text and not info) else None
            if bad_since is not None and waited - bad_since >= 30:
                if _delete_lock_if(path, lambda i: i is None):
                    print('lock: cleared an unparsable lock file', file=sys.stderr, flush=True)
                bad_since = None
                continue
        if process_created(me) is None:
            raise SystemExit(2)
        if waited - last_note >= 60:
            print('lock: waiting for %s, held by pid %s (another run.sh cycle)' % (path, info and info['pid']),
                  file=sys.stderr, flush=True)
            last_note = waited
        time.sleep(2)
        waited += 2


def release_lock(path, token):
    if _delete_lock_if(path, lambda i: bool(i) and i['token'] == token):
        print('lock: released %s' % path, file=sys.stderr)
    else:
        print('lock: WARNING: %s is not held with this token: left alone' % path, file=sys.stderr)


def cmd_case_info(args):
    """case-info <cases.json> http | budget <Database|Clan>: for run.sh, from the parsed JSON (review
    fixes 4 and 10). http: number of cases with an "http" mode. budget: outer time limit in seconds
    for one runner process = sum of that DLL's case timeouts (default 60) + 300."""
    if len(args) < 2:
        raise SystemExit('case-info <cases.json> http | budget <dll>')
    spec = json.load(open(args[0], encoding='utf-8'))
    validate_cases(spec)
    if args[1] == 'http':
        print(sum(1 for c in spec['cases'] if 'http' in c))
    elif args[1] == 'budget' and len(args) > 2:
        print(sum(c.get('timeout', 60) for c in spec['cases'] if c['dll'] == args[2]) + 300)
    else:
        raise SystemExit('case-info <cases.json> http | budget <dll>')


def cmd_lock(args):
    """lock <file> --pid <windows pid of the caller (run.sh)>: wait for and take the lock; prints the
    token (only) on stdout. run.sh exports it as CMPDLL_LOCK_TOKEN."""
    if not args or '--pid' not in args:
        raise SystemExit('lock <file> --pid <pid>')
    print(acquire_lock(args[0], int(opt(args, '--pid'))))


def cmd_unlock(args):
    """unlock <file> --token T: delete the lock only if it holds token T."""
    if not args or '--token' not in args:
        raise SystemExit('unlock <file> --token <token>')
    release_lock(args[0], opt(args, '--token'))


def cmd_schema_dump(args):
    """schema-dump [out.txt]: tables, columns (type, length, nullability, identity) and row counts of
    the 9 game databases on the comparison instance (read only). Default build/compare-dll/schema.txt."""
    out = args[0] if args else os.path.join(ROOT, 'build', 'compare-dll', 'schema.txt')
    cn = connect(TARGET)
    lines = ['# schema of the 9 game databases on %s, restored from database/bak/ (instance.py schema-dump, %s)'
             % (TARGET, time.strftime('%Y-%m-%d %H:%M:%S')),
             '# per table: name, row count; per column: name, type(length / precision,scale), NULL / NOT NULL, identity', '']
    nt = 0
    for db in DATABASES:
        guard_db(db)
        counts = {r[0]: int(r[1]) for r in exec_all(cn, """
SELECT s.name + '.' + t.name, SUM(ps.row_count)
FROM [%(d)s].sys.tables t JOIN [%(d)s].sys.schemas s ON s.schema_id = t.schema_id
JOIN [%(d)s].sys.dm_db_partition_stats ps ON ps.object_id = t.object_id AND ps.index_id IN (0, 1)
GROUP BY s.name, t.name""" % {'d': db})}
        cols = exec_all(cn, """
SELECT s.name + '.' + t.name, c.column_id, c.name, ty.name, c.max_length, c.precision, c.scale, c.is_nullable, c.is_identity
FROM [%(d)s].sys.tables t JOIN [%(d)s].sys.schemas s ON s.schema_id = t.schema_id
JOIN [%(d)s].sys.columns c ON c.object_id = t.object_id
JOIN [%(d)s].sys.types ty ON ty.user_type_id = c.user_type_id
ORDER BY 1, 2""" % {'d': db})
        lines.append('## %s (%d tables)' % (db, len(counts)))
        cur = None
        for tname, _, cname, ty, ln, prec, sc, nul, ident in cols:
            if tname != cur:
                cur = tname
                nt += 1
                lines.append('%s.%s  rows=%d' % (db, tname, counts.get(tname, 0)))
            if ty in ('varchar', 'char', 'varbinary', 'binary'):
                t = '%s(%s)' % (ty, 'max' if ln == -1 else ln)
            elif ty in ('nvarchar', 'nchar'):
                t = '%s(%s)' % (ty, 'max' if ln == -1 else ln // 2)
            elif ty in ('decimal', 'numeric'):
                t = '%s(%d,%d)' % (ty, prec, sc)
            else:
                t = ty
            lines.append('    %-32s %-18s %s%s' % (cname, t, 'NULL' if nul else 'NOT NULL', ' IDENTITY' if ident else ''))
        lines.append('')
    cn.close()
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines) + '\n')
    print('schema-dump: %d tables of %d databases -> %s' % (nt, len(DATABASES), out))


COMMANDS = {
    'check-cases': cmd_check_cases, 'lock': cmd_lock, 'unlock': cmd_unlock, 'schema-dump': cmd_schema_dump,
    'case-info': cmd_case_info,
    'scan-secret': cmd_scan_secret,
    'status': cmd_status, 'start': cmd_start, 'stop': cmd_stop, 'guard-test': cmd_guard_test,
    'secret': cmd_secret, 'restore': cmd_restore, 'grant': cmd_grant, 'fixture': cmd_fixture,
    'snapshot': cmd_snapshot, 'capture-start': cmd_capture_start, 'capture-stop': cmd_capture_stop,
    'default-baseline': cmd_default_baseline, 'split-test': cmd_split_test,
}

# Commands that start, stop or write the comparison instance run only under the run lock
# (006-02 item 8, review fix 9): either inside a run.sh cycle (run.sh exports CMPDLL_LOCK_TOKEN, the
# random token it got with the lock; the lock file must hold that token and its holder must still run),
# or, called by hand, after taking the lock themselves (waiting for any running cycle, e.g. a --no-db
# run that needs the instance STOPPED throughout).
LOCKED_COMMANDS = {'start', 'stop', 'restore', 'grant', 'fixture', 'schema-dump', 'capture-start'}
RUN_LOCK = os.path.join(ROOT, 'build', 'compare-dll', 'run.lock')


def run_locked(name, args):
    env_token = os.environ.get('CMPDLL_LOCK_TOKEN')
    if env_token:
        info = read_lock(RUN_LOCK)[1]
        if not info or info['token'] != env_token or not holder_alive(info):
            refuse('%s: CMPDLL_LOCK_TOKEN does not match the live holder of %s: not inside that run.sh cycle'
                   % (name, RUN_LOCK))
        COMMANDS[name](args)
        return
    token = acquire_lock(RUN_LOCK, os.getpid())
    try:
        COMMANDS[name](args)
    finally:
        release_lock(RUN_LOCK, token)


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) < 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(2)
    if sys.argv[1] in LOCKED_COMMANDS:
        run_locked(sys.argv[1], sys.argv[2:])
    else:
        COMMANDS[sys.argv[1]](sys.argv[2:])
