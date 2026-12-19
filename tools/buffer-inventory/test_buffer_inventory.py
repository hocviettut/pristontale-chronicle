#!/usr/bin/env python3
"""Self-tests for buffer_inventory.py on small synthetic C snippets, plus one smoke run on the real tree.

Run: python -I tools/buffer-inventory/test_buffer_inventory.py
"""
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

sys.dont_write_bytecode = True                                   # no __pycache__ next to the tool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I drops the script directory
import buffer_inventory as bi   # noqa: E402

HEAD = '#define DLLEXPORT extern "C" __declspec(dllexport)\n'
ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def run(src, name="T.cpp", unit="Database", others=None, out_sizes=None):
    """Analyse synthetic files; return the report. others: {name: src} in the same unit."""
    texts = {}
    paths = []
    p = os.path.join("synthetic", unit, name)
    texts[p] = HEAD + src if isinstance(src, str) else HEAD.encode() + src
    paths.append(p)
    for n2, s2 in (others or {}).items():
        u2, _, base = n2.rpartition("/")
        q = os.path.join("synthetic", u2 or unit, base)
        texts[q] = HEAD + s2
        paths.append(q)
    ctx = bi.analyse(paths, texts=texts)
    rows, used = bi.collect_rows(ctx, out_sizes or {})
    return bi.build_report(ctx, rows, out_sizes or {}, used, [])


def at(rep, line):
    """Row at snippet line 'line' (the line after the opening quotes is 1; HEAD adds one more)."""
    line += 1
    rs = [r for r in rep["rows"] if r["line"] == line]
    assert len(rs) == 1, "expected one row at line %d, got %r" % (line, [(r["line"], r["writer"]) for r in rep["rows"]])
    return rs[0]


def status(rep, line):
    return at(rep, line)["status"]


class Literals(unittest.TestCase):
    def test_literal_fits_and_too_long(self):
        rep = run('''
DLLEXPORT int F(int n)
{
    char a[4] = "";
    char b[3];
    strcpy(a, "abc");
    strcpy(b, "abc");
    return 0;
}
''')
        self.assertEqual(status(rep, 6), "SAFE-CONST")
        r = at(rep, 7)
        self.assertEqual((r["status"], r["src_max"], r["dest_size"]), ("OVERFLOW", 3, 3))
        self.assertTrue(r["fail"])

    def test_non_ascii_literal_counts_bytes(self):
        # three UTF-8 characters = 6 bytes: does not fit char[6] (needs 7)
        src = ('''
DLLEXPORT int F(int n)
{
    char a[6];
    strcpy(a, "''' + "àáâ" + '''");
    return 0;
}
''').encode("utf-8")
        r = at(run(src), 5)
        self.assertEqual((r["src_max"], r["status"]), (6, "OVERFLOW"))

    def test_define_sizes_and_string_macros(self):
        rep = run('''
#define NAME_LEN 8
#define TAG "abcdefgh"
DLLEXPORT int F(int n)
{
    char a[NAME_LEN + 1];
    char b[NAME_LEN];
    strcpy(a, TAG);
    strcpy(b, TAG);
    return 0;
}
''')
        self.assertEqual(status(rep, 8), "SAFE-CONST")
        self.assertEqual(status(rep, 9), "OVERFLOW")


class Sources(unittest.TestCase):
    def test_sized_array_and_export_param_and_db_column(self):
        rep = run('''
DLLEXPORT int F(char *lpszUser, int n)
{
    char small[10] = "";
    char big[20] = "";
    char out[12] = "";
    _bstr_t bstrName = pRs->Fields->GetItem("Name")->Value;
    strcpy(small, "123456789");
    strcpy(big, small);
    strcpy(out, lpszUser);
    strcpy(out, (const char *)bstrName);
    strcpy(small, big);
    return 0;
}
''')
        self.assertEqual(status(rep, 9), "SAFE-SIZE")
        r = at(rep, 10)
        self.assertEqual((r["src_kind"], r["status"]), ("export-param", "UNBOUNDED-SOURCE"))
        r = at(rep, 11)
        self.assertEqual((r["src_kind"], r["status"]), ("db-column", "UNBOUNDED-SOURCE"))
        # big holds at most 9 characters (copied from small): fits small[10]
        r = at(rep, 12)
        self.assertEqual((r["src_max"], r["status"]), (9, "SAFE-SIZE"))

    def test_config_global_and_pointer_into_array(self):
        rep = run('''
char g_szName[32];
DLLEXPORT int F(int n)
{
    char a[32] = "";
    char b[16] = "";
    char t[64] = "";
    strcpy(a, g_szName);
    strcpy(b, g_szName);
    char *p = strstr(a, "x");
    strcpy(t, p);
    strcpy(t, strtok(a, ","));
    strcpy(t, strtok(NULL, ","));
    return 0;
}
''')
        r = at(rep, 8)
        self.assertEqual((r["src_kind"], r["src_max"], r["status"]), ("config", 31, "SAFE-SIZE"))
        self.assertEqual(status(rep, 9), "OVERFLOW")
        self.assertEqual(status(rep, 11), "SAFE-SIZE")
        self.assertEqual(status(rep, 12), "SAFE-SIZE")
        r = at(rep, 13)
        self.assertEqual((r["status"], r["src_max"]), ("SAFE-SIZE", 31))

    def test_struct_member_from_export_is_unbounded(self):
        rep = run('''
struct LogITEM { int a; char UserID[32]; char CharName[24]; };
typedef LogITEM LOGITEM;
DLLEXPORT int F(char *lpszPID, LOGITEM *lpLogItem)
{
    char szName[64] = "";
    strcpy(szName, lpLogItem->CharName);
    strcpy(lpLogItem->CharName, "short");
    strcpy(lpLogItem->CharName, "a name longer than 24 bytes");
    return 0;
}
''')
        r = at(rep, 7)
        self.assertEqual((r["src_kind"], r["status"]), ("export-member", "UNBOUNDED-SOURCE"))
        r = at(rep, 8)
        self.assertEqual((r["dest_kind"], r["dest_size"], r["status"]), ("param-member-array", 24, "SAFE-CONST"))
        self.assertEqual(status(rep, 9), "OVERFLOW")

    def test_helper_parameters_resolved_through_callers(self):
        rep = run('''
static void Fill(char *out, const char *src)
{
    strcpy(out, src);
}
DLLEXPORT int F(int n)
{
    char a[8] = "";
    char b[16] = "";
    Fill(a, "1234567");
    Fill(b, "1234567");
    return 0;
}
static void Orphan(char *out)
{
    strcpy(out, "x");
}
''')
        r = at(rep, 4)            # every caller passes a literal: the helper's source is a literal
        self.assertEqual((r["dest_size"], r["src_max"], r["src_kind"], r["status"]), (8, 7, "literal", "SAFE-CONST"))
        self.assertTrue(any("min over 2 in-tree caller" in n for n in r["notes"]))
        r = at(rep, 16)
        self.assertEqual((r["status"], r["out_key"]), ("OUT-PARAM", "Orphan:out"))


class Formats(unittest.TestCase):
    def test_format_bounds(self):
        rep = run('''
DLLEXPORT int F(int n, __int64 big, char *lpszUser)
{
    char a[12];
    char b[11];
    char c[21];
    char d[8];
    char s[4] = "abc";
    char e[64];
    sprintf(a, "%d", n);
    sprintf(b, "%d", n);
    sprintf(c, "%I64d", big);
    sprintf(d, "%02d:%02d", n, n);
    sprintf(e, "[%s] %c %u %x", s, n, n, n);
    sprintf(e, "%.5s", lpszUser);
    sprintf(e, "%s", lpszUser);
    sprintf(e, "%f", 1.0);
    sprintf(e, "%d %d", n);
    sprintf(e, "%*d", n, n);
    return 0;
}
''')
        self.assertEqual(status(rep, 10), "SAFE-SIZE")
        r = at(rep, 11)
        self.assertEqual((r["status"], r["src_max"]), ("OVERFLOW", 11))
        self.assertTrue(any("integer conversions only" in x for x in r["notes"]))
        self.assertEqual(status(rep, 12), "SAFE-SIZE")
        self.assertEqual(status(rep, 13), "OVERFLOW")         # 11 + 1 + 11 > 7
        r = at(rep, 14)
        # "[" + s(3) + "] " + %c(1) + " " + %u(10) + " " + %x(8)
        self.assertEqual((r["status"], r["src_max"]), ("SAFE-SIZE", 1 + 3 + 2 + 1 + 1 + 10 + 1 + 8))
        r = at(rep, 15)
        self.assertEqual((r["status"], r["src_max"]), ("SAFE-SIZE", 5))
        r = at(rep, 16)
        self.assertEqual((r["status"], r["src_kind"]), ("UNBOUNDED-SOURCE", "format[export-param]"))
        self.assertEqual(status(rep, 17), "UNKNOWN-FORMAT")
        self.assertEqual(status(rep, 18), "UNKNOWN-FORMAT")
        self.assertEqual(status(rep, 19), "UNKNOWN-FORMAT")

    def test_multiline_comments_and_punctuation_in_strings(self):
        rep = run('''
DLLEXPORT int F(int n)
{
    char a[40];
    sprintf(a,                 /* dest, (comment) */
            "x(%d), y, \\"%%\\"",  // "q, (r)"
            n);
    strcpy(a,
           "a, (b)");
    return 0;
}
''')
        r = at(rep, 5)
        self.assertEqual((r["status"], r["src_max"]), ("SAFE-SIZE", 2 + 11 + 9))
        self.assertEqual(status(rep, 8), "SAFE-CONST")
        self.assertEqual(rep["summary"]["rows"], rep["summary"]["writer_tokens"])

    def test_non_literal_format_derived_from_returns(self):
        rep = run('''
const char FMT_A[] = "A=%s;B=%s";
const char FMT_B[] = "Longer=%s;Other=%s";
const char *PickFmt(int k)
{
    if (k)
        return FMT_A;
    return FMT_B;
}
char g_szIP[16];
char g_szDB[16];
const char *Unknown(int k);
DLLEXPORT int F(int n)
{
    char conn[64];
    char tiny[30];
    sprintf(conn, PickFmt(n), g_szDB, g_szIP);
    sprintf(tiny, PickFmt(n), g_szDB, g_szIP);
    sprintf(conn, Unknown(n), g_szDB);
    return 0;
}
''')
        r = at(rep, 17)
        self.assertEqual((r["status"], r["src_max"]), ("SAFE-SIZE", 14 + 15 + 15))
        self.assertEqual(status(rep, 18), "OVERFLOW")
        self.assertEqual(status(rep, 19), "UNKNOWN-FORMAT")
        self.assertIn("PickFmt", rep["derived_formats"])


class Appends(unittest.TestCase):
    def test_strcat_chain_branches_and_loops(self):
        rep = run('''
DLLEXPORT int F(int n, char *lpszUser)
{
    char q[16] = "";
    char r[8];
    char u[64] = "";
    strcpy(q, "abc");
    if (n)
        strcpy(q, "abcdefgh");
    else
        strcpy(q, "a");
    strcat(q, "1234");
    strcat(q, "xyz");
    strcat(q, "!");
    strcat(r, "x");
    for (int i = 0; i < n; i++)
        strcat(u, "ab");
    strcpy(u, lpszUser);
    strcat(u, "x");
    return 0;
}
''')
        self.assertEqual(status(rep, 12), "SAFE-CONST")     # 8 + 4 + 1 <= 16
        self.assertEqual(status(rep, 13), "SAFE-CONST")     # 12 + 3 + 1 <= 16
        self.assertEqual(status(rep, 14), "OVERFLOW")       # 15 + 1 + 1 > 16
        self.assertEqual(status(rep, 15), "APPEND-UNKNOWN")  # uninitialised
        self.assertEqual(status(rep, 17), "APPEND-UNKNOWN")  # in a loop
        self.assertEqual(status(rep, 19), "APPEND-UNKNOWN")  # after an unbounded copy

    def test_unknown_callee_invalidates_length(self):
        rep = run('''
DLLEXPORT int F(int n)
{
    char q[16] = "";
    Mystery(q);
    strcat(q, "x");
    char w[16] = "";
    strlen(w);
    strcat(w, "x");
    return 0;
}
''')
        self.assertEqual(status(rep, 6), "APPEND-UNKNOWN")
        self.assertEqual(status(rep, 9), "SAFE-CONST")

    def test_strncat_space_left_is_truncating(self):
        rep = run('''
DLLEXPORT int F(char *lpszUser)
{
    char q[16] = "";
    strncat(q, lpszUser, sizeof(q) - strlen(q) - 1);
    return 0;
}
''')
        self.assertEqual(status(rep, 5), "TRUNCATING")
        self.assertTrue(at(rep, 5)["fail"])


class FlowHoles(unittest.TestCase):
    def test_read_in_loop_sees_later_write_in_loop(self):
        rep = run('''
DLLEXPORT int F(int n, char *lpszUser)
{
    char a[32] = "";
    char b[8] = "";
    strcpy(a, "x");
    while (n--)
    {
        strcpy(b, a);
        strcpy(a, "a string well over eight");
    }
    return 0;
}
''')
        r = at(rep, 9)            # the second iteration reads the 24-byte literal written below
        self.assertEqual((r["src_max"], r["status"]), (24, "OVERFLOW"))

    def test_shadowed_declaration_does_not_reset_outer_length(self):
        rep = run('''
DLLEXPORT int F(int n, char *lpszUser)
{
    char a[32] = "";
    char b[8] = "";
    strcpy(a, lpszUser);
    if (n)
    {
        char a[4] = "";
        strcpy(a, "x");
    }
    strcpy(b, a);
    return 0;
}
''')
        self.assertEqual(status(rep, 12), "OVERFLOW")       # a is bounded only by the larger size - 1

    def test_sizeof_through_pointer_alias_is_not_a_bound(self):
        rep = run('''
DLLEXPORT int F(char *lpszUser)
{
    char buf[64] = "";
    char *p = buf;
    bool ok = SafeCopy(p, sizeof(p), lpszUser);
    strncpy(p, lpszUser, sizeof(p));
    ok = SafeCopy(buf, sizeof(buf), lpszUser);
    return ok;
}
''')
        self.assertEqual(status(rep, 6), "BAD-BOUND")
        self.assertEqual(status(rep, 7), "UNKNOWN-COUNT")
        self.assertEqual(status(rep, 8), "BOUNDED")

    def test_no_flow_switch_bounds_by_size(self):
        src = '''
DLLEXPORT int F(int n)
{
    char a[32] = "";
    char b[8] = "";
    strcpy(a, "abc");
    strcpy(b, a);
    return 0;
}
'''
        self.assertEqual(status(run(src), 7), "SAFE-SIZE")
        bi.FLOW["on"] = False
        try:
            self.assertEqual(status(run(src), 7), "OVERFLOW")
        finally:
            bi.FLOW["on"] = True

    def test_name_conflict_is_reported(self):
        rep = run('''
#define LEN 8
#define LEN 16
DLLEXPORT int F(int n)
{
    char a[LEN] = "";
    strcpy(a, "x");
    return 0;
}
''')
        self.assertTrue(any("LEN" in c for c in rep["summary"]["name_conflicts"]))


class OtherWriters(unittest.TestCase):
    def test_writers_not_used_in_the_tree(self):
        rep = run('''
DLLEXPORT int F(int n, char *lpszUser, va_list ap)
{
    char a[16] = "";
    char b[8] = "";
    lstrcpyA(a, "abc");
    lstrcatA(a, "def");
    wsprintfA(b, "%d", n);
    _snprintf(a, sizeof(a), "%d", n);
    _snprintf(b, sizeof(b), "%d", n);
    bool ok = SqlFormatV(a, sizeof(a), "%s", ap);
    vsprintf(a, "%s", ap);
    lstrcpynA(b, lpszUser, sizeof(b));
    lstrcpynA(b, "ab", sizeof(b));
    return ok;
}
''')
        self.assertEqual(status(rep, 6), "SAFE-CONST")
        self.assertEqual(status(rep, 7), "SAFE-CONST")
        self.assertEqual(status(rep, 8), "OVERFLOW")
        self.assertEqual(status(rep, 9), "SAFE-SIZE")
        self.assertEqual(status(rep, 10), "MISSING-TERMINATOR")   # _snprintf leaves no NUL when it truncates
        self.assertEqual(status(rep, 11), "BOUNDED")
        self.assertEqual(status(rep, 12), "UNKNOWN-FORMAT")
        self.assertEqual(status(rep, 13), "TRUNCATING")
        self.assertEqual(status(rep, 14), "SAFE-SIZE")


class Strncpy(unittest.TestCase):
    def test_terminator_rules(self):
        rep = run('''
DLLEXPORT int F(char *lpszIn)
{
    char y[10] = "";
    char a[10];
    char b[10];
    char c[10] = "";
    char d[10];
    static char s[10];
    char e[2];
    strncpy(a, lpszIn, 2);
    char unrelated[4] = "";
    a[2] = 0;
    strncpy(b, lpszIn, 2);
    b[3] = 0;
    strncpy(c, lpszIn, 2);
    strcpy(d, "x");
    strncpy(d, lpszIn, 2);
    strncpy(s, lpszIn, 2);
    strncpy(e, lpszIn, 3);
    strncpy(y, "ab", 5);
    strncpy(d, lpszIn, n);
    memcpy(b, lpszIn + 7, 3);
    b[3] = '\\0';
    return 0;
}
''')
        self.assertEqual(status(rep, 11), "STRNCPY-TERMINATED")   # next statement touching a: a[2] = 0
        self.assertEqual(status(rep, 14), "MISSING-TERMINATOR")   # b[3] > count 2
        self.assertEqual(status(rep, 16), "STRNCPY-TERMINATED")   # zero-initialised, not written before
        self.assertEqual(status(rep, 18), "MISSING-TERMINATOR")   # written before, no init
        self.assertEqual(status(rep, 19), "MISSING-TERMINATOR")   # static: zero-init does not count
        self.assertEqual(status(rep, 20), "OVERFLOW")             # count 3 > size 2
        self.assertEqual(status(rep, 21), "STRNCPY-TERMINATED")   # source shorter than count
        self.assertEqual(status(rep, 22), "UNKNOWN-COUNT")
        self.assertEqual(status(rep, 23), "STRNCPY-TERMINATED")   # memcpy + b[3] = '\\0'


class Bounded(unittest.TestCase):
    def test_bounded_helpers(self):
        rep = run('''
DLLEXPORT int F(char *lpszUser, char *lpszOut)
{
    char q[64] = "";
    bool bOk = true;
    if (!SqlFormat(q, sizeof(q), "SELECT '%s'", SqlLit(lpszUser)))
        return 0;
    SafeCopy(q, sizeof(q), lpszUser);
    bOk = bOk && SafeCopy(q + strlen(q), sizeof(q) - strlen(q), lpszUser);
    bOk = bOk && SafeCopy(q + strlen(q), sizeof(lpszUser) - strlen(q), lpszUser);
    bOk = SafeCopy(q, 32, lpszUser);
    bOk = SafeCopy(q, 65, lpszUser);
    bOk = SafeCopy(lpszOut, sizeof(lpszOut), lpszUser);
    bOk = SafeCopy(lpszOut, 16, lpszUser);
    return bOk;
}
''')
        self.assertEqual(status(rep, 6), "BOUNDED")
        self.assertEqual(status(rep, 8), "UNCHECKED-RESULT")
        self.assertEqual(status(rep, 9), "BOUNDED")
        self.assertEqual(status(rep, 10), "BAD-BOUND")
        self.assertEqual(status(rep, 11), "BOUNDED")             # constant cap <= size
        self.assertEqual(status(rep, 12), "BAD-BOUND")           # constant cap > size
        self.assertEqual(status(rep, 13), "OUT-PARAM")           # sizeof of a pointer, caller size unknown
        self.assertEqual(status(rep, 14), "OUT-PARAM")
        sized = run('''
DLLEXPORT int F(char *lpszUser, char *lpszOut)
{
    bool bOk = SafeCopy(lpszOut, 16, lpszUser);
    bOk = SafeCopy(lpszOut, 17, lpszUser);
    bOk = SafeCopy(lpszOut, sizeof(lpszOut), lpszUser);
    return bOk;
}
''', out_sizes={"F:lpszOut": 16})
        self.assertEqual(status(sized, 4), "BOUNDED")
        self.assertEqual(status(sized, 5), "BAD-BOUND")
        self.assertEqual(status(sized, 6), "BAD-BOUND")

    def test_helper_size_pair(self):
        rep = run('''
static void Put(char *out, size_t outSize, const char *s)
{
    bool ok = SafeCopy(out, outSize, s);
    strncpy(out, "Error", outSize - 1);
}
DLLEXPORT int F(int n)
{
    char a[8];
    char b[32];
    Put(a, sizeof(a), "x");
    Put(b, sizeof(b), "y");
    return 0;
}
''')
        self.assertEqual(status(rep, 4), "BOUNDED")
        r = at(rep, 5)
        self.assertEqual(r["status"], "STRNCPY-TERMINATED")


class Destinations(unittest.TestCase):
    def test_heap_unknown_and_offsets(self):
        rep = run('''
DLLEXPORT int F(int n)
{
    char *h = (char *)malloc(10);
    char a[10] = "";
    strcpy(h, "x");
    strcpy(GetBuf(), "x");
    strcpy(a + 4, "12345");
    strcpy(a + 4, "123456");
    strcpy(&a[n], "1");
    return 0;
}
''')
        self.assertEqual(status(rep, 6), "HEAP-DEST")
        self.assertEqual(status(rep, 7), "UNKNOWN-DEST")
        self.assertEqual(status(rep, 8), "SAFE-CONST")
        self.assertEqual(status(rep, 9), "OVERFLOW")
        self.assertEqual(status(rep, 10), "UNKNOWN-DEST")

    def test_duplicate_declarations_use_smallest_dest(self):
        rep = run('''
DLLEXPORT int F(int n)
{
    if (n) {
        char a[4] = "";
        strcpy(a, "abc");
    } else {
        char a[64] = "";
        strcpy(a, "abcdef");
    }
    return 0;
}
''')
        self.assertEqual(status(rep, 6), "SAFE-CONST")
        self.assertEqual(status(rep, 9), "OVERFLOW")             # conservative: smallest a


class OutSizes(unittest.TestCase):
    SRC = '''
DLLEXPORT int GetName(char *lpszOut, int n)
{
    strcpy(lpszOut, "abcdef");
    return 0;
}
'''

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="bufinv-")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def write(self, rel, src):
        p = os.path.join(self.dir, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(HEAD + src)
        return p

    def main(self, paths, sizes):
        js = os.path.join(self.dir, "out_sizes.json")
        with open(js, "w", encoding="utf-8") as fh:
            json.dump(sizes, fh)
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = bi.main(["--paths"] + paths + ["--out", self.dir, "--root", self.dir, "--out-sizes", js])
        with open(os.path.join(self.dir, "inventory.json"), encoding="utf-8") as fh:
            rep = json.load(fh) if code != 2 else None
        return code, rep, err.getvalue()

    def test_without_size_is_out_param(self):
        p = self.write("Database/A.cpp", self.SRC)
        code, rep, _ = self.main([p], {})
        self.assertEqual(code, 1)
        self.assertEqual(rep["rows"][0]["status"], "OUT-PARAM")
        self.assertIn("Database/GetName:lpszOut", rep["out_params"])

    def test_size_classifies(self):
        p = self.write("Database/A.cpp", self.SRC)
        code, rep, _ = self.main([p], {"GetName:lpszOut": 7})
        self.assertEqual((code, rep["rows"][0]["status"]), (0, "SAFE-CONST"))
        code, rep, _ = self.main([p], {"GetName:lpszOut": 6})
        self.assertEqual((code, rep["rows"][0]["status"]), (1, "OVERFLOW"))

    def test_stale_bad_and_ambiguous_keys(self):
        p = self.write("Database/A.cpp", self.SRC)
        self.assertEqual(self.main([p], {"Nope:lpszOut": 7})[0], 2)
        self.assertEqual(self.main([p], {"GetName:n": 7})[0], 2)            # not a pointer
        self.assertEqual(self.main([p], {"GetName:lpszOut": 0})[0], 2)
        self.assertEqual(self.main([p], {"GetName": 7})[0], 2)
        q = self.write("Clan/B.cpp", self.SRC)
        code, _, err = self.main([p, q], {"GetName:lpszOut": 7})
        self.assertEqual(code, 2)
        self.assertIn("qualify", err)
        code, rep, _ = self.main([p, q], {"Database/GetName:lpszOut": 7, "Clan/GetName:lpszOut": 6})
        self.assertEqual(code, 1)
        st = {r["unit"]: r["status"] for r in rep["rows"]}
        self.assertEqual(st, {"Database": "SAFE-CONST", "Clan": "OVERFLOW"})


class AcceptList(unittest.TestCase):
    SRC = '''
DLLEXPORT int G(char *lpszUser)
{
    char a[8] = "";
    strcpy(a, lpszUser);
    return 0;
}
'''

    def setUp(self):
        self.saved = list(bi.ACCEPT)
        self.dir = tempfile.mkdtemp(prefix="bufinv-")
        os.makedirs(os.path.join(self.dir, "Database"))
        self.path = os.path.join(self.dir, "Database", "Y.cpp")
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write(HEAD + self.SRC)

    def tearDown(self):
        bi.ACCEPT[:] = self.saved
        shutil.rmtree(self.dir, ignore_errors=True)

    def main(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            return bi.main(["--paths", self.path, "--out", self.dir, "--root", self.dir])

    def test_accepted_row_is_listed_and_not_failing(self):
        bi.ACCEPT[:] = [{"file": "Y.cpp", "function": "G", "writer": "strcpy", "dest": "a", "src": "lpszUser",
                         "reason": "test"}]
        self.assertEqual(self.main(), 0)
        with open(os.path.join(self.dir, "inventory.json"), encoding="utf-8") as fh:
            rep = json.load(fh)
        self.assertEqual(rep["summary"]["accepted_rows"], 1)
        self.assertEqual(rep["accepted"][0]["reason"], "test")

    def test_stale_entry_is_an_error(self):
        bi.ACCEPT[:] = [{"file": "Y.cpp", "function": "G", "writer": "strcpy", "dest": "a", "src": "other",
                         "reason": "stale"}]
        self.assertEqual(self.main(), 2)

    def test_entry_without_reason_is_an_error(self):
        bi.ACCEPT[:] = [{"file": "Y.cpp", "function": "G", "writer": "strcpy", "dest": "a", "src": "lpszUser",
                         "reason": ""}]
        self.assertEqual(self.main(), 2)

    def test_shipped_accept_list_is_reviewed(self):
        # Phase 009 Step 3c: the list is no longer empty; every shipped entry names its row exactly and
        # carries a reason (the real-tree test checks each one still matches a failing row).
        allowed = {("LogFile.cpp", "FormatAlloc"), ("LogFile.cpp", "FormatStringAlloc"), ("Utils.cpp", "TrimLeft"),
                   ("DbConfig.cpp", "DbConfReadDbs")}
        self.assertEqual(len(self.saved), 8)
        for e in self.saved:
            self.assertIn((e["file"], e["function"]), allowed)
            self.assertTrue(e["reason"].strip())


class ExitCodesAndAccounting(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="bufinv-")
        os.makedirs(os.path.join(self.dir, "Database"))

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def main(self, src):
        p = os.path.join(self.dir, "Database", "X.cpp")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(HEAD + src)
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            return bi.main(["--paths", p, "--out", self.dir, "--root", self.dir])

    def test_exit_codes(self):
        self.assertEqual(self.main('''
DLLEXPORT int F(int n)
{
    char a[16] = "";
    sprintf(a, "%d", n);
    return 0;
}
'''), 0)
        self.assertTrue(os.path.exists(os.path.join(self.dir, "inventory.txt")))
        self.assertEqual(self.main('''
DLLEXPORT int F(char *p)
{
    char a[16] = "";
    strcpy(a, p);
    return 0;
}
'''), 1)
        self.assertEqual(self.main('''
DLLEXPORT int F(char *p)
{
    char a[16] = "";
    strcpy(a, "unterminated);
    return 0;
}
'''), 2)
        self.assertEqual(self.main('''
DLLEXPORT int F(char *p)
{
    if (1) {
    return 0;
}
'''), 2)

    def test_writer_in_macro_and_file_scope_are_reported_unparsed(self):
        rep = run('''
#define COPY(d, s) strcpy(d, s)
DLLEXPORT int F(int n)
{
    char a[4] = "";
    strcpy(a, "x");
    return 0;
}
''')
        s = rep["summary"]
        self.assertEqual(s["rows"], 1)
        self.assertEqual(s["writer_tokens"], 2)
        self.assertEqual(s["unparsed"], 1)
        self.assertIn("preprocessor", rep["unparsed"][0]["why"])


class RealTreeSmoke(unittest.TestCase):
    def test_real_tree(self):
        if not os.path.isdir(os.path.join(ROOT, "source", "SrcDll", "Database")):
            self.skipTest("source tree not present")
        d = tempfile.mkdtemp(prefix="bufinv-real-")
        try:
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = bi.main(["--root", ROOT, "--out", d, "--out-sizes", os.path.join(d, "none.json")])
            self.assertIn(code, (0, 1), err.getvalue())
            with open(os.path.join(d, "inventory.json"), encoding="utf-8") as fh:
                rep = json.load(fh)
            s = rep["summary"]
            self.assertGreater(s["rows"], 900)
            self.assertEqual(s["rows"] + s["unparsed"], s["writer_tokens"])
            self.assertTrue(all(r["status"] in bi.STATUS_ORDER for r in rep["rows"]))
            self.assertTrue(all(r["fail"] == (r["status"] not in bi.PASS_STATUSES and not r["accepted"])
                                for r in rep["rows"]))
            self.assertTrue(all(r["status"] not in bi.PASS_STATUSES for r in rep["rows"] if r["accepted"]))
            # the connection-string sprintf through DbConnFmt is bounded by the derived format set
            self.assertIn("DbConnFmt", rep["derived_formats"])
        finally:
            shutil.rmtree(d, ignore_errors=True)


if __name__ == "__main__":
    unittest.main(verbosity=1)
