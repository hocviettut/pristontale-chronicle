#!/usr/bin/env python3
"""Self-tests for sql_inventory.py on small synthetic C snippets.

Run: python -I tools/sql-inventory/test_sql_inventory.py
"""
import io
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr

sys.dont_write_bytecode = True                                   # no __pycache__ next to the tool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I drops the script directory
import sql_inventory as si   # noqa: E402

HEAD = '#define DLLEXPORT extern "C" __declspec(dllexport)\n'


def run(src, name="T.cpp"):
    """Analyse one synthetic file; return (rows by arg text, report)."""
    si._MEMO.clear()
    path = os.path.join("synthetic", name)
    ctx, an, markers, sinks, sink_funcs = si.analyse([path], texts={path: HEAD + src})
    rep = si.build_report(".", ctx, an, markers, sinks, sink_funcs)
    return rep


def rows_for(rep, arg, derived=False):
    return [r for r in rep["rows"] if r["arg"] == arg and r["derived"] == derived]


def one(rep, arg):
    rs = rows_for(rep, arg)
    assert len(rs) == 1, "expected one row for %r, got %r" % (arg, [(r["line"], r["context"]) for r in rs])
    return rs[0]


class Formats(unittest.TestCase):
    def test_multiline_and_concatenated_literals(self):
        rep = run('''
DLLEXPORT int F(char *lpszUser, int n)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    // SQLI: lpszUser
    sprintf(szQuery,
        "SELECT a FROM T "
        "WHERE u = '%s' AND n = %d",
        lpszUser, n);
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
''')
        r = one(rep, "lpszUser")
        self.assertEqual((r["context"], r["source"], r["status"], r["fail"]), ("literal", "export-param", "UNPROTECTED", True))
        self.assertEqual(r["line"], 8)          # the call line (HEAD is line 1)
        n = one(rep, "n")
        self.assertEqual((n["context"], n["status"], n["fail"]), ("numeric", "safe-int", False))
        self.assertEqual(rep["summary"]["markers_without_site"], [])
        self.assertEqual(rep["summary"]["failing_sites_without_marker"], [])

    def test_quoted_vs_unquoted(self):
        rep = run('''
DLLEXPORT int F(char *lpszTable, char *lpszNum, char *lpszName, char *lpszA, char *lpszB)
{
    _RecordsetPtr pRs = NULL;
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    sprintf(szQuery, "SELECT * FROM %s WHERE x = %s AND y = '%s' AND z = 'a%s%sb' ",
            lpszTable, lpszNum, lpszName, lpszA, lpszB);
    pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
    return 0;
}
''')
        self.assertEqual(one(rep, "lpszTable")["context"], "identifier")
        self.assertEqual(one(rep, "lpszNum")["context"], "numeric")
        self.assertEqual(one(rep, "lpszName")["context"], "literal")
        self.assertEqual(one(rep, "lpszA")["context"], "literal")
        self.assertEqual(one(rep, "lpszB")["context"], "literal")
        self.assertTrue(all(r["fail"] for r in rep["rows"]))

    def test_glued_identifier_and_inherited_fragment_context(self):
        rep = run('''
DLLEXPORT int F(char *lpszServer, int nMonth)
{
    _ConnectionPtr pConn = NULL;
    char szTable[50] = "";
    char szQuery[256] = "";
    sprintf(szTable, "S1LogITEM%s%02d", lpszServer, nMonth);
    sprintf(szQuery, "INSERT INTO %s IL(a) VALUES (1)", szTable);
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
''')
        ref = rows_for(rep, "szTable", derived=True)
        self.assertEqual(len(ref), 1)
        self.assertEqual(ref[0]["context"], "identifier")
        leaf = one(rep, "lpszServer")
        self.assertEqual((leaf["context"], leaf["status"], leaf["fail"]), ("identifier", "UNPROTECTED", True))
        self.assertEqual(one(rep, "nMonth")["status"], "safe-int")

    def test_strcat_building(self):
        rep = run('''
DLLEXPORT int F(char *lpszA, char *lpszB, int n)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    char szItem[30] = "";
    sprintf(szQuery, "insert into T(a, b, c) values('%s',", lpszA);
    if (!strcmp(lpszB, ""))
        strcpy(szItem, "NULL,");
    else
        sprintf(szItem, "'%s',", lpszB);
    strcat(szQuery, szItem);
    sprintf(szItem, "%d", n);
    strcat(szQuery, szItem);
    strcat(szQuery, ")");
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
''')
        self.assertEqual(one(rep, "lpszA")["context"], "literal")
        b = one(rep, "lpszB")
        self.assertEqual((b["context"], b["status"], b["fail"]), ("literal", "UNPROTECTED", True))
        self.assertEqual(one(rep, "n")["status"], "safe-int")
        self.assertTrue(rows_for(rep, "szItem", derived=True))
        self.assertEqual(rep["summary"]["writer_calls"].get("sql"), 7)

    def test_recordset_value_reused(self):
        rep = run('''
DLLEXPORT int F(int nId)
{
    _ConnectionPtr pConn = NULL;
    _RecordsetPtr pRs = NULL;
    char szQuery[256] = "";
    char szName[50] = "";
    _variant_t vName;
    sprintf(szQuery, "SELECT Name FROM T WHERE id = %d", nId);
    pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
    vName = pRs->Fields->GetItem("Name")->Value;
    _bstr_t bstrName = vName;
    strcpy(szName, (const char *)bstrName);
    sprintf(szQuery, "UPDATE T SET seen = 1 WHERE Name = '%s'", szName);
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
''')
        leaves = [r for r in rep["rows"] if "recordset" in r["source_kinds"] and not r["derived"]]
        self.assertTrue(leaves)
        self.assertTrue(any("column Name" in d for r in leaves for d in r["source_detail"]))
        self.assertTrue(all(r["fail"] for r in leaves))
        self.assertTrue(rep["second_order"])

    def test_protected_helper_inline(self):
        # the shape of source/Shared/SqlSafe.h: helpers return the text, SqlFormat is the writer
        rep = run('''
DLLEXPORT int F(char *lpszUser, char *lpszTable, char *lpszNum, int n)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    char szUser[32] = "";
    if (!SafeCopy(szUser, sizeof(szUser), lpszUser))
        return 0;
    if (!SqlFormat(szQuery, sizeof(szQuery),
                   "SELECT * FROM %s WHERE u = '%s' AND k = %s AND n = %d",
                   SqlIdent(lpszTable), SqlLit(szUser), SqlInt(lpszNum), n))
        return 0;
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
''')
        self.assertEqual(one(rep, "SqlIdent(lpszTable)")["status"], "allowlisted")
        self.assertEqual(one(rep, "SqlLit(szUser)")["status"], "escaped")
        self.assertEqual(one(rep, "SqlInt(lpszNum)")["status"], "validated")
        self.assertEqual(one(rep, "n")["status"], "safe-int")
        self.assertEqual(rep["summary"]["failing_rows"], 0)
        self.assertEqual(rep["summary"]["sinks_without_builder"], [])

    def test_inline_helper_keeps_source_and_fails_in_unknown_context(self):
        rep = run('''
DLLEXPORT int F(char *a, char *b)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    SqlFormat(szQuery, sizeof(szQuery), "SELECT x FROM T WHERE y = '%s' %s", SqlLit(a), SqlLit(b));
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
''')
        ra, rb = one(rep, "SqlLit(a)"), one(rep, "SqlLit(b)")
        self.assertEqual((ra["source"], ra["status"], ra["fail"]), ("export-param", "escaped", False))
        self.assertEqual((rb["source"], rb["context"], rb["fail"]), ("export-param", "unknown", True))

    def test_reference_without_covering_leaf_stays_a_leaf(self):
        rep = run('''
int NoOp(char *p)
{
    return 0;
}

DLLEXPORT int F(int n)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    char szX[32];
    NoOp(szX);
    sprintf(szQuery, "SELECT x FROM T WHERE y = '%s' AND n = %d", szX, n);
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
''')
        r = one(rep, "szX")
        self.assertEqual((r["source"], r["fail"]), ("unknown", True))

    def test_protected_helper_buffer_shapes(self):
        # writer-style and checker-style helpers, configured at the top of the script
        saved = dict(si.PROTECT)
        si.PROTECT["SqlLitTo"] = {"status": "escaped", "context": "literal", "buffer_arg": 0, "writes": True}
        si.PROTECT["CheckIdent"] = {"status": "allowlisted", "context": "identifier", "buffer_arg": 0, "writes": False}
        try:
            rep = run('''
DLLEXPORT int F(char *lpszName, char *lpszTable, char *lpszOther)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    char szEsc[64] = "";
    char szMixed[64] = "";
    SqlLitTo(szEsc, sizeof(szEsc), lpszName);
    if (lpszOther[0])
        SqlLitTo(szMixed, sizeof(szMixed), lpszOther);
    else
        strcpy(szMixed, lpszOther);
    if (!CheckIdent(lpszTable))
        return 0;
    sprintf(szQuery, "SELECT * FROM %s WHERE u = '%s' AND v = '%s'", lpszTable, szEsc, szMixed);
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
''')
        finally:
            si.PROTECT.clear()
            si.PROTECT.update(saved)
        self.assertEqual(one(rep, "szEsc")["status"], "escaped")
        self.assertEqual(one(rep, "lpszTable")["status"], "allowlisted")
        mixed = [r for r in rep["rows"] if not r["derived"] and r["arg"] == "lpszOther"]
        self.assertTrue(mixed and all(r["fail"] for r in mixed))   # the strcpy path is not protected
        self.assertEqual(rep["summary"]["failing_rows"], len(mixed))

    def test_helper_in_wrong_context_fails(self):
        rep = run('''
DLLEXPORT int F(char *lpszTable)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    sprintf(szQuery, "SELECT * FROM %s", SqlLit(lpszTable));
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
''')
        r = one(rep, "SqlLit(lpszTable)")
        self.assertEqual(r["context"], "identifier")
        self.assertTrue(r["fail"])

    def test_unknown_producer_and_unknown_context(self):
        rep = run('''
DLLEXPORT int F(char *lpszX)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    char szX[50];
    ExternalFill(szX);
    sprintf(szQuery, "SELECT a FROM T WHERE b = '%s' %s", szX, lpszX);
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
''')
        x = [r for r in rep["rows"] if r["source"] == "unknown" and not r["derived"]]
        self.assertTrue(x and all(r["fail"] for r in x))
        y = one(rep, "lpszX")
        self.assertEqual(y["context"], "unknown")
        self.assertTrue(y["fail"])

    def test_producer_table_and_connection_open(self):
        rep = run('''
DLLEXPORT int F(char *lpszUser)
{
    _ConnectionPtr pConn = NULL;
    char szConnect[512] = "";
    char szTable[50] = "";
    char szQuery[256] = "";
    sprintf(szConnect, "Provider=SQLOLEDB;Data Source=%s", g_szIP);
    GetGameUserTable(lpszUser, szTable);
    sprintf(szQuery, "SELECT a FROM %s", szTable);
    pConn->Open(szConnect, g_szID, g_szPWD, adConnectUnspecified);
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
''')
        self.assertFalse([r for r in rep["rows"] if r["arg"] == "g_szIP"])   # connection string is not SQL
        prod = [r for r in rep["rows"] if r["conversion"] == "out-arg"]
        self.assertEqual(len(prod), 1)
        self.assertEqual((prod[0]["context"], prod[0]["status"]), ("identifier", "constant"))
        self.assertEqual(rep["summary"]["failing_rows"], 0)
        self.assertEqual(rep["summary"]["writer_calls"], {"non-sql": 1, "sql": 1})

    def test_markers(self):
        rep = run('''
// SQLI: header marker with no SQL in the function
int Helper(int a)
{
    return a + 1;
}

DLLEXPORT int F(char *lpszA, char *lpszB)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    // SQLI: lpszA
    sprintf(szQuery, "DELETE FROM T WHERE a = '%s'", lpszA);
    pConn->Execute(szQuery, NULL, adCmdText);
    sprintf(szQuery, "DELETE FROM T WHERE b = '%s'", lpszB);
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
''')
        s = rep["summary"]
        self.assertEqual(s["markers"], 2)
        self.assertEqual(len(s["markers_without_site"]), 1)
        self.assertEqual(s["failing_sites_without_marker"], ["T.cpp:16"])

    def test_executor_without_callers(self):
        rep = run('''
int RunSql(const char *sql)
{
    _ConnectionPtr pConn = NULL;
    pConn->Execute(sql, NULL, adCmdText);
    return 1;
}
''')
        ex = [e for e in rep["executors"] if e["executor"] == "RunSql"]
        self.assertEqual(ex and ex[0]["callers"], [])
        r = [x for x in rep["rows"] if x["conversion"] == "sql-param"]
        self.assertTrue(r and r[0]["fail"])

    def test_helper_param_resolved_through_caller(self):
        rep = run('''
int RunSql(const char *sql)
{
    _ConnectionPtr pConn = NULL;
    pConn->Execute(sql, NULL, adCmdText);
    return 1;
}

DLLEXPORT int F(char *lpszA)
{
    char szQuery[256] = "";
    sprintf(szQuery, "DELETE FROM T WHERE a = '%s'", lpszA);
    return RunSql(szQuery);
}
''')
        r = one(rep, "lpszA")
        self.assertEqual((r["context"], r["source"], r["fail"]), ("literal", "export-param", True))
        self.assertEqual([e["callers"] for e in rep["executors"] if e["executor"] == "RunSql"], [["T.cpp:14 F"]])

    def test_partial_quote_doubling_is_not_protection(self):
        rep = run('''
DLLEXPORT int F(char *lpszName)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    char szName[32] = "";
    char szTok[32];
    char szRest[32];
    strcpy(szName, lpszName);
    strcpy(szTok, szName);
    char *p = strstr(szName, "'");
    if (p - szName > 0)
    {
        strcpy(szRest, p);
        strcpy(szName, strtok(szTok, "'"));
        strcat(szName, "'");
        strcat(szName, szRest);
    }
    sprintf(szQuery, "SELECT a FROM T WHERE n = '%s'", szName);
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
''')
        leaves = [r for r in rep["rows"] if not r["derived"] and "export-param" in r["source_kinds"]]
        self.assertTrue(leaves and all(r["status"] == "UNPROTECTED" and r["fail"] for r in leaves))
        self.assertTrue(all(r["context"] == "literal" for r in leaves))
        ref = rows_for(rep, "szName", derived=True)
        self.assertTrue(any("first-quote" in n for n in ref[0]["notes"]))


class SourceIndependentPolicy(unittest.TestCase):
    def test_config_global_and_computed_text_fail(self):
        rep = run('''
DLLEXPORT int F(int nIP)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    char szIP[20] = "";
    in_addr inIP;
    inIP.S_un.S_addr = nIP;
    sprintf(szIP, "%s", inet_ntoa(inIP));
    sprintf(szQuery, "INSERT INTO T(a, b) VALUES ('%s', '%s')", g_szServerName, szIP);
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
''')
        g = one(rep, "g_szServerName")
        self.assertEqual((g["source"], g["fail"], g["reason"]), ("config", True, "unprotected literal"))
        ip = one(rep, "inet_ntoa(inIP)")
        self.assertEqual((ip["source"], ip["fail"]), ("computed", True))

    def test_int_only_pieces_are_exempt(self):
        rep = run('''
DLLEXPORT int F(int nYear, int nMonth)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    char szYear[10] = "";
    char szYY[10] = "";
    char szDate[64] = "";
    char szTable[50] = "";
    sprintf(szYear, "%04d", nYear);
    strncpy(szYY, szYear + 2, 2);
    sprintf(szDate, "%02d-%04d", nMonth, nYear);
    sprintf(szTable, "S1LogITEM%s%02d", szYY, nMonth);
    sprintf(szQuery, "INSERT INTO %s IL(d) VALUES ('%s')", szTable, szDate);
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
''')
        self.assertEqual(rep["summary"]["failing_rows"], 0)
        self.assertEqual(rows_for(rep, "szDate", derived=True)[0]["status"], "computed-int-only")

    def test_unprotected_constant_free_string_fails_whatever_the_source(self):
        rep = run('''
DLLEXPORT int F(int n)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    char szName[32] = "";
    strcpy(szName, g_szCharName);
    sprintf(szQuery, "SELECT a FROM T WHERE n = '%s' AND k = %d", szName, n);
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
''')
        self.assertEqual(rep["summary"]["failing_by_reason"], {"unprotected literal": 1})

    def test_result_ignored(self):
        rep = run('''
DLLEXPORT int F(char *a)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    char szCopy[32] = "";
    bool ok;
    SqlFormat(szQuery, sizeof(szQuery), "SELECT x FROM T WHERE y = '%s'", SqlLit(a));
    (void)SafeCopy(szCopy, sizeof(szCopy), a);
    if (!SqlFormat(szQuery, sizeof(szQuery), "SELECT x FROM T WHERE y = '%s'", SqlLit(a)))
        return 0;
    ok = SqlFormat(szQuery, sizeof(szQuery), "SELECT x FROM T WHERE z = '%s'", SqlLit(a));
    pConn->Execute(szQuery, NULL, adCmdText);
    return SafeCopy(szCopy, sizeof(szCopy), a) ? 1 : 0;
}
''')
        ign = [r for r in rep["rows"] if r["conversion"] == "result"]
        self.assertEqual(sorted(r["line"] for r in ign), [9, 10])
        self.assertTrue(all(r["fail"] and r["reason"] == "result ignored" for r in ign))
        self.assertEqual(rep["summary"]["failing_by_reason"], {"result ignored": 2})


class AcceptList(unittest.TestCase):
    SRC = '''
DLLEXPORT int G(char *lpszUser)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    sprintf(szQuery, "SELECT a FROM T WHERE u = '%s'", lpszUser);
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
'''

    def setUp(self):
        self.saved = list(si.ACCEPT)
        self.dir = tempfile.mkdtemp(prefix="sqlinv-")
        self.path = os.path.join(self.dir, "Y.cpp")
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write(HEAD + self.SRC)

    def tearDown(self):
        si.ACCEPT[:] = self.saved
        shutil.rmtree(self.dir, ignore_errors=True)

    def main(self):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            return si.main(["--paths", self.path, "--out", self.dir, "--root", self.dir])

    def test_accepted_row_is_listed_and_not_failing(self):
        si.ACCEPT[:] = [{"file": "Y.cpp", "function": "G", "arg": "lpszUser", "reason": "test"}]
        self.assertEqual(self.main(), 0)
        rep = run(self.SRC, "Y.cpp")
        self.assertEqual(rep["summary"]["accepted_rows"], 1)
        self.assertEqual(rep["accepted"][0]["reason"], "test")
        self.assertEqual(rep["summary"]["failing_rows"], 0)

    def test_stale_entry_is_an_error(self):
        si.ACCEPT[:] = [{"file": "Y.cpp", "function": "G", "arg": "lpszOther", "reason": "stale"}]
        self.assertEqual(self.main(), 2)

    def test_entry_without_reason_is_an_error(self):
        si.ACCEPT[:] = [{"file": "Y.cpp", "function": "G", "arg": "lpszUser", "reason": ""}]
        self.assertEqual(self.main(), 2)


class ExitCodes(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="sqlinv-")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def main(self, src):
        p = os.path.join(self.dir, "X.cpp")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(HEAD + src)
        si._MEMO.clear()
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = si.main(["--paths", p, "--out", self.dir, "--root", self.dir])
        return code

    def test_exit_0_when_protected(self):
        self.assertEqual(self.main('''
DLLEXPORT int F(char *lpszUser, int n)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    sprintf(szQuery, "SELECT a FROM T WHERE u = '%s' AND n = %d", SqlLit(lpszUser), n);
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
'''), 0)
        self.assertTrue(os.path.exists(os.path.join(self.dir, "inventory.txt")))
        self.assertTrue(os.path.exists(os.path.join(self.dir, "inventory.json")))

    def test_exit_1_when_injectable(self):
        self.assertEqual(self.main('''
DLLEXPORT int F(char *lpszUser)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256] = "";
    sprintf(szQuery, "SELECT a FROM T WHERE u = '%s'", lpszUser);
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
'''), 1)

    def test_exit_1_when_sink_has_no_builder(self):
        self.assertEqual(self.main('''
DLLEXPORT int F(int n)
{
    _ConnectionPtr pConn = NULL;
    char szQuery[256];
    MysteryBuild(szQuery, n);
    pConn->Execute(szQuery, NULL, adCmdText);
    return 0;
}
'''), 1)

    def test_exit_2_on_parse_error(self):
        self.assertEqual(self.main('''
DLLEXPORT int F(char *lpszUser)
{
    char szQuery[256] = "";
    sprintf(szQuery, "SELECT a FROM T WHERE u = '%s', lpszUser);
    return 0;
}
'''), 2)
        self.assertEqual(self.main('''
DLLEXPORT int F(char *lpszUser)
{
    if (1) {
    return 0;
}
'''), 2)


if __name__ == "__main__":
    unittest.main(verbosity=1)
