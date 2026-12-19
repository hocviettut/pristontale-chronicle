#!/usr/bin/env python3
"""SQL-building inventory for the rebuilt Database.dll / Clan.dll sources (phase 009, Step 1).

Parses every call that builds SQL text in source/SrcDll/Database/*.cpp and source/SrcDll/Clan/*.cpp,
and for every conversion (%s, %d, ...) and every copied / appended piece reports:
  - the argument expression,
  - its SQL context (literal, identifier, numeric, whole-sql, sql-fragment, unknown),
  - its source traced inside the function (export parameter, config global, recordset column,
    constant, computed, helper parameter resolved through its callers, unknown),
  - its protection status (escaped, allowlisted, validated, safe-int, constant, UNPROTECTED).

How SQL is recognised (data flow first):
  - A sink is ->Execute(buf, ...), a recordset ->Open(buf, ..., adCmdText ...), ->CommandText = buf,
    or a call to a function (configured in SINK_FUNCS, or found by analysis) whose parameter reaches
    a sink. Connection ->Open(conn, id, pwd, adConnect...) is not a sink.
  - Every write to a buffer that reaches a sink in the same function is a SQL site. A buffer
    written into a SQL buffer is a fragment, transitively; its writes are sites too.
  - A write whose format contains SQL keywords but whose buffer reaches no sink is reported with
    reach "keywords-only" (never dropped).
  - Every other writer call is counted as non-SQL so the totals add up.

The analysis is flow-insensitive inside a function (all writes before the use, every branch).
It is a heuristic C parser, not a compiler: see "Known limits" in the text report.

Exit: 0 no failing row; 1 a row whose source is an export parameter, a recordset value or unknown
is UNPROTECTED or has an unknown context (or a sink has no recognised builder); 2 parse error.

Stdlib only. Run with: python -I tools/sql-inventory/sql_inventory.py [--json] [--file K3.cpp]
"""
import argparse
import json
import os
import re
import sys
from collections import Counter, OrderedDict, defaultdict

# ---------------------------------------------------------------------------
# Configuration (edit here when the Step 2 helpers land)
# ---------------------------------------------------------------------------

# Protection helpers. "status" is what an argument gets when it passes through the helper,
# "context" is the SQL context the helper is meant for (a mismatch is reported and fails).
# A helper is recognised in two shapes:
#   1. as the argument itself:      SqlFormat(q, sizeof(q), "... '%s'", SqlLit(x))
#      (buffer_arg None: this is the shape of source/Shared/SqlSafe.h, where SqlLit / SqlIdent /
#      SqlInt all return the text to print)
#   2. on a buffer it writes/checks: SqlLitTo(szEsc, sizeof(szEsc), lpszUserID); ... szEsc
#      The buffer is the argument at index "buffer_arg". When the helper writes a buffer
#      (writes=True), the buffer is protected only if every risky write to it is a protection
#      helper. When the helper only checks its argument (writes=False), the argument is protected
#      after the check.
PROTECT = {
    "SqlLit":     {"status": "escaped",     "context": "literal",    "buffer_arg": None, "writes": False},
    "SqlLitText": {"status": "escaped",     "context": "literal",    "buffer_arg": None, "writes": False},
    "SqlIdent":   {"status": "allowlisted", "context": "identifier", "buffer_arg": None, "writes": False},
    "SqlInt":     {"status": "validated",   "context": "numeric",    "buffer_arg": None, "writes": False},
}

# Writer functions: name -> (kind, dest index). kind: "fmt" (format + varargs; the format is the
# first string-literal argument after dest), "copy" (dest, src), "cat" (dest, src),
# "fmt-cat" (appends a format). Methods (x.Format(...)) use "method-fmt" with the receiver as dest.
WRITERS = {
    "sprintf": ("fmt", 0), "_sprintf": ("fmt", 0), "wsprintf": ("fmt", 0), "wsprintfA": ("fmt", 0),
    "_snprintf": ("fmt", 0), "snprintf": ("fmt", 0), "sprintf_s": ("fmt", 0), "_snprintf_s": ("fmt", 0),
    "StringCchPrintfA": ("fmt", 0), "StringCbPrintfA": ("fmt", 0),
    "SqlFormat": ("fmt", 0), "SqlAppend": ("fmt-cat", 0),
    "vsprintf": ("vfmt", 0), "_vsnprintf": ("vfmt", 0), "SqlFormatV": ("vfmt", 0),
    "strcpy": ("copy", 0), "lstrcpy": ("copy", 0), "lstrcpyA": ("copy", 0), "strncpy": ("copy", 0),
    "strcpy_s": ("copy", 0), "StringCchCopyA": ("copy", 0), "SqlCopy": ("copy", 0), "SafeCopy": ("copy", 0),
    "strcat": ("cat", 0), "lstrcat": ("cat", 0), "lstrcatA": ("cat", 0), "strncat": ("cat", 0),
    "strcat_s": ("cat", 0), "StringCchCatA": ("cat", 0), "SqlCat": ("cat", 0),
}
METHOD_WRITERS = {"Format": "fmt", "AppendFormat": "fmt-cat"}

# Accept-list: failing rows the maintainer has decided to keep for now. Keyed by file, function
# and argument expression as printed in the "arg" column (whitespace ignored), never by line.
# "reason" is mandatory. An entry that matches no failing row is an error (exit 2), so stale
# entries cannot hide anything.
ACCEPT = [
    # (empty) The K6 GetPCDisuseDayTime szIP entry was removed after Step 2 wrapped it in SqlLit.
]

# Bounded writers whose boolean result must be used (if / assignment / return / argument).
CHECKED_RESULT = {"SqlFormat", "SqlFormatV", "SafeCopy"}

# Functions known to take SQL text at an argument index (in addition to those found by analysis).
SINK_FUNCS = {
    # Both were dead code and were deleted in 009 Step 2; kept here so a reintroduction is caught.
    "ExecuteAccountDBQuery": 0,     # was Utils.cpp:234, generic executor
    "QueryCreditPayRegist": 0,      # was Utils.cpp:286, runs caller SQL on a recordset
}

# Out-parameter producers: callee -> (index of the buffer it fills, sources, status override).
# "from_args" lists argument indexes whose sources flow into the buffer.
# GetGameUserTable & co. read the first character of an export parameter but can only produce
# a fixed set of names ("[0GameUser]", "<A-Z>GameUser", "[9GameUser]"): classified constant.
PRODUCERS = {
    "GetGameUserTable":       {"out": 1, "sources": [("constant", "fixed table set from 1st char of userid")]},
    "GetPersonalMemberTable": {"out": 1, "sources": [("constant", "fixed table set from 1st char of userid")]},
    "GetChannelTable":        {"out": 1, "sources": [("constant", "fixed table set from 1st char of userid")]},
    "GetServerName":          {"out": 0, "sources": [("config", "g_szServerName")]},
    "GetGPCode":              {"out": 0, "sources": [("config", "g_szGPCode")]},
    "MakeBillingGoodsCode":   {"out": 2, "from_args": [0]},
    "_itoa": {"out": 1, "sources": [("computed", "_itoa")]},
    "itoa": {"out": 1, "sources": [("computed", "itoa")]},
    "_i64toa": {"out": 1, "sources": [("computed", "_i64toa")]},
    "_ltoa": {"out": 1, "sources": [("computed", "_ltoa")]},
}

# Calls whose value is computed from non-text data (digits / dates / addresses).
COMPUTED_CALLS = {"localtime", "time", "gmtime", "inet_ntoa", "GetTickCount", "GetLocalTime",
                  "mktime", "difftime", "atoi", "atol", "_atoi64", "atof", "strlen", "sizeof",
                  "rand", "GetCurrentThreadId", "VariantTimeToSystemTime", "__uuidof", "CoCreateGuid"}

# Calls that never write a buffer passed to them (so passing a buffer is not a producer).
READONLY_CALLS = {"strcmp", "_stricmp", "stricmp", "strncmp", "_strnicmp", "strlen", "strstr", "strchr",
                  "strrchr", "atoi", "atol", "_atoi64", "atof", "strtok", "lstrcmp", "lstrcmpi",
                  "lstrlen", "memcmp", "toupper", "tolower", "isdigit", "isalpha", "_mbsinc",
                  "inet_addr", "printf", "LogPrintf", "LogPrint", "free", "SafeFree", "TrimString",
                  "TrimLeft", "TrimRight", "_bstr_t", "_variant_t", "Execute", "Open", "CString",
                  "IsDevBypassLogin", "SystemTimeToVariantTime", "strncmp", "OutputDebugStringA"}
READONLY_PATTERN = re.compile(r"(Log|Print|Error)")      # logging helpers never feed SQL

# Calls that return a pointer into their first argument.
PASS_THROUGH = {"strtok", "strstr", "strchr", "strrchr", "_strupr", "_strlwr", "_strrev"}

SQL_KEYWORDS = re.compile(r"\b(SELECT|INSERT|UPDATE|DELETE|EXEC|EXECUTE|FROM|WHERE|VALUES|"
                          r"INTO|TRUNCATE|DROP|CREATE|ALTER|MERGE)\b", re.I)

FAIL_SOURCES = {"export-param", "recordset", "unknown"}

TYPE_KEYWORDS = {"char", "int", "long", "short", "unsigned", "signed", "float", "double", "void",
                 "bool", "const", "struct", "static", "volatile", "register", "__int64", "wchar_t",
                 "DWORD", "WORD", "BYTE", "BOOL", "UINT", "ULONG", "LONG", "INT", "INT64", "UINT64",
                 "LPSTR", "LPCSTR", "LPTSTR", "LPCTSTR", "LPVOID", "HRESULT", "time_t", "size_t",
                 "_variant_t", "_bstr_t", "VARIANT", "BSTR", "SYSTEMTIME", "GUID", "in_addr",
                 "_ConnectionPtr", "_RecordsetPtr", "_CommandPtr", "FieldsPtr", "FieldPtr",
                 "CString", "tm", "DATE", "LOGITEM", "auto", "TCHAR", "LONGLONG", "ULONGLONG"}
STATEMENT_KEYWORDS = {"if", "else", "while", "for", "do", "switch", "case", "default", "return",
                      "break", "continue", "goto", "try", "catch", "throw", "delete", "new",
                      "sizeof", "__uuidof", "typedef", "using", "namespace", "operator"}
STRING_TYPES = {"LPSTR", "LPCSTR", "LPTSTR", "LPCTSTR", "_bstr_t", "BSTR", "CString"}
INT_TYPES = {"int", "long", "short", "unsigned", "signed", "__int64", "DWORD", "WORD", "BYTE", "BOOL",
             "UINT", "ULONG", "LONG", "INT", "INT64", "UINT64", "time_t", "size_t", "LONGLONG",
             "ULONGLONG", "HRESULT", "float", "double", "bool"}

DEFAULT_FILES = ["source/SrcDll/Database", "source/SrcDll/Clan"]

# ---------------------------------------------------------------------------
# Lexer
# ---------------------------------------------------------------------------


class ParseError(Exception):
    pass


class Tok:
    __slots__ = ("kind", "text", "line", "value")

    def __init__(self, kind, text, line, value=None):
        self.kind, self.text, self.line, self.value = kind, text, line, value

    def __repr__(self):
        return "Tok(%s,%r,%d)" % (self.kind, self.text, self.line)


_TOKEN_RE = re.compile(r"""
    (?P<ws>[ \t\r\f\v]+)
  | (?P<nl>\n)
  | (?P<lc>//[^\n]*)
  | (?P<bc>/\*.*?\*/)
  | (?P<str>(?:L|u8|u|U)?"(?:\\.|[^"\\\n])*")
  | (?P<chr>L?'(?:\\.|[^'\\\n])+')
  | (?P<num>(?:0[xX][0-9a-fA-F]+|\d+\.?\d*(?:[eE][-+]?\d+)?)[uUlLfFi0-9]*)
  | (?P<id>[A-Za-z_]\w*)
  | (?P<op>->|\+\+|--|<<=|>>=|<=|>=|==|!=|&&|\|\||\+=|-=|\*=|/=|%=|&=|\|=|\^=|::|<<|>>|\.\.\.|[{}()\[\];,.<>+\-*/%&|^!~?:=#\\@$`])
""", re.X | re.S)

_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", "0": "\0", "\\": "\\", "'": "'", '"': '"', "a": "\a",
            "b": "\b", "f": "\f", "v": "\v", "?": "?"}


def decode_c_string(lit):
    """Value of one C string literal token (prefix and quotes included)."""
    body = lit[lit.index('"') + 1:-1]
    out, i = [], 0
    while i < len(body):
        c = body[i]
        if c == "\\" and i + 1 < len(body):
            n = body[i + 1]
            if n == "x":
                m = re.match(r"[0-9a-fA-F]+", body[i + 2:])
                if m:
                    out.append(chr(int(m.group(0), 16) & 0xFF))
                    i += 2 + len(m.group(0))
                    continue
            if n in "01234567":
                m = re.match(r"[0-7]{1,3}", body[i + 1:])
                out.append(chr(int(m.group(0), 8) & 0xFF))
                i += 1 + len(m.group(0))
                continue
            out.append(_ESCAPES.get(n, n))
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


class Lexed:
    def __init__(self, toks, markers, macros):
        self.toks, self.markers, self.macros = toks, markers, macros


def lex(text, path="<text>"):
    toks, markers, macros = [], [], {}
    pos, line, n = 0, 1, len(text)
    at_line_start = True
    while pos < n:
        if at_line_start:
            m = re.match(r"[ \t]*#", text[pos:pos + 200])
            if m:
                # preprocessor directive with continuations
                end = pos
                while True:
                    nl = text.find("\n", end)
                    if nl == -1:
                        nl = n
                    if nl > 0 and text[nl - 1] == "\\" and nl < n:
                        end = nl + 1
                        continue
                    break
                directive = text[pos:nl]
                _record_define(directive, macros)
                for cm in re.finditer(r"//\s*SQLI:", directive):
                    markers.append(line)
                line += directive.count("\n")
                pos = nl
                at_line_start = False
                continue
        m = _TOKEN_RE.match(text, pos)
        if not m:
            ch = text[pos]
            if ch == '"':
                raise ParseError("%s:%d: unterminated string literal" % (path, line))
            if ord(ch) > 127:      # stray non-ASCII outside literals/comments: ignore
                pos += 1
                continue
            raise ParseError("%s:%d: cannot tokenize %r" % (path, line, ch))
        kind = m.lastgroup
        s = m.group(0)
        if kind == "nl":
            line += 1
            at_line_start = True
        elif kind == "ws":
            pass
        elif kind in ("lc", "bc"):
            if re.match(r"//\s*SQLI:", s) or (kind == "bc" and "SQLI:" in s):
                markers.append(line)
            line += s.count("\n")
        else:
            at_line_start = False
            if kind == "str":
                toks.append(Tok("str", s, line, decode_c_string(s)))
            else:
                toks.append(Tok(kind, s, line))
        pos = m.end()
    return Lexed(toks, markers, macros)


def _record_define(directive, macros):
    m = re.match(r"\s*#\s*define\s+([A-Za-z_]\w*)\s+(.*)$", directive.replace("\\\n", " "), re.S)
    if not m:
        return
    name, body = m.group(1), m.group(2)
    body = re.sub(r"//.*$", "", body, flags=re.M).strip()
    parts = re.findall(r'"(?:\\.|[^"\\])*"|[A-Za-z_]\w*', body)
    if not parts:
        return
    if re.fullmatch(r'(\s*("(?:\\.|[^"\\])*"|[A-Za-z_]\w*)\s*)+', body):
        macros[name] = parts


def resolve_macro(name, macros, depth=0):
    if depth > 8 or name not in macros:
        return None
    out = []
    for p in macros[name]:
        if p.startswith('"'):
            out.append(decode_c_string(p))
        else:
            v = resolve_macro(p, macros, depth + 1)
            if v is None:
                return None
            out.append(v)
    return "".join(out)


# ---------------------------------------------------------------------------
# Token helpers
# ---------------------------------------------------------------------------

def match_paren(toks, i, open_="(", close=")"):
    depth = 0
    for j in range(i, len(toks)):
        t = toks[j].text
        if t == open_:
            depth += 1
        elif t == close:
            depth -= 1
            if depth == 0:
                return j
    return -1


def split_args(toks):
    """Split a token list at top-level commas."""
    args, cur, depth = [], [], 0
    for t in toks:
        if t.text in ("(", "[", "{"):
            depth += 1
        elif t.text in (")", "]", "}"):
            depth -= 1
        if t.text == "," and depth == 0:
            args.append(cur)
            cur = []
        else:
            cur.append(t)
    if cur or args:
        args.append(cur)
    return args


def expr_text(toks):
    out = ""
    prev = None
    for t in toks:
        s = t.text
        if prev is not None:
            if (prev.kind in ("id", "num", "str") and t.kind in ("id", "num", "str")) or \
               (prev.text == "," ) or (s in ("=", "+", "-", "*", "/", "<", ">", "==", "!=", "&&", "||")
                                       and prev.text not in ("(", "->", ".")) or \
               (prev.text in ("=", "+", "==", "!=", "&&", "||", "<", ">")):
                out += " "
        out += s
        prev = t
    return out


def literal_value(toks, macros):
    """If toks is a (possibly concatenated) string literal, possibly with string macros, return its value."""
    if not toks:
        return None
    parts = []
    k = 0
    # allow _T("..") / TEXT("..")
    if len(toks) >= 3 and toks[0].text in ("_T", "TEXT") and toks[1].text == "(" and toks[-1].text == ")":
        toks = toks[2:-1]
    for t in toks:
        if t.kind == "str":
            parts.append(t.value)
        elif t.kind == "id" and t.text in macros:
            v = resolve_macro(t.text, macros)
            if v is None:
                return None
            parts.append(v)
        else:
            return None
        k += 1
    return "".join(parts)


def buffer_key(toks):
    """Normalise a destination / argument expression to a buffer key, plus whether it is offset.

    Returns (key, offset) or (None, False) when the expression is not a plain buffer reference.
    Examples: szQuery -> ('szQuery', False); szQuery + strlen(szQuery) -> ('szQuery', True);
    &szQuery[n] -> ('szQuery', True); lpLogItem->CharName -> ('lpLogItem->CharName', False);
    (char *)szX -> ('szX', False).
    """
    t = list(toks)
    # strip casts like (char *) / (const char *) / (LPSTR)
    while len(t) >= 3 and t[0].text == "(":
        j = match_paren(t, 0)
        inner = t[1:j]
        if j > 0 and inner and all(x.kind == "id" or x.text in ("*", "&") for x in inner) and \
                any(x.text in TYPE_KEYWORDS or x.text in STRING_TYPES for x in inner) and j + 1 < len(t):
            t = t[j + 1:]
        elif j == len(t) - 1:
            t = t[1:-1]
        else:
            break
    offset = False
    if t and t[0].text == "&":
        t = t[1:]
        offset = True
    if not t or t[0].kind != "id":
        return None, False
    # strtok(x, ..) / strstr(x, ..): a pointer into buffer x
    if t[0].text in PASS_THROUGH and len(t) > 2 and t[1].text == "(" and match_paren(t, 1) == len(t) - 1:
        inner = split_args(t[2:-1])
        if inner and inner[0]:
            k, _ = buffer_key(inner[0])
            return (k, True) if k else (None, False)
        return None, False
    key = [t[0].text]
    i = 1
    while i + 1 < len(t) and t[i].text in ("->", ".") and t[i + 1].kind == "id":
        key.append(t[i].text + t[i + 1].text)
        i += 2
    rest = t[i:]
    if rest:
        if rest[0].text == "[":
            offset = True
        elif rest[0].text in ("+",):
            offset = True
        elif rest[0].text == "(":
            return None, False
        else:
            return None, False
        if offset and t[0].text != "&" and rest[0].text == "[" and not (toks and toks[0].text == "&"):
            # szYear[2] as a value is a char, not a buffer; but &szYear[2] / szYear + 2 is a buffer
            j = match_paren(rest, 0, "[", "]")
            if j == len(rest) - 1:
                return None, False
    return "".join(key), offset


def idents_in(toks):
    """Base identifiers used in an expression (member names after -> / . are skipped)."""
    out = []
    for i, t in enumerate(toks):
        if t.kind != "id":
            continue
        if i > 0 and toks[i - 1].text in ("->", ".", "::"):
            continue
        out.append((i, t))
    return out


# ---------------------------------------------------------------------------
# Functions
# ---------------------------------------------------------------------------

class Param:
    def __init__(self, name, type_text, index):
        self.name, self.type, self.index = name, type_text, index


class Func:
    def __init__(self, file, name, export, params, body, start_line, end_line, lexed):
        self.file, self.name, self.export = file, name, export
        self.params = params
        self.param_by_name = {p.name: p for p in params}
        self.body = body
        self.start_line, self.end_line = start_line, end_line
        self.lexed = lexed
        self.calls = []          # Call
        self.assigns = defaultdict(list)   # name -> [(line, rhs toks)]
        self.decls = {}          # name -> type info dict
        self.writes = defaultdict(list)    # buffer key -> [Write]
        self.sinks = []          # Sink
        self.callers = []        # (func, call)


class Call:
    __slots__ = ("name", "recv", "args", "line", "i0", "i1", "end_line")

    def __init__(self, name, recv, args, line, i0, i1, end_line):
        self.name, self.recv, self.args, self.line, self.i0, self.i1 = name, recv, args, line, i0, i1
        self.end_line = end_line


class Write:
    """One write into a buffer: a writer call or a producer call."""

    def __init__(self, func, call, dest, kind, offset, fmt, fmt_args, line, producer=None, protect=None,
                 vfmt=False, fmt_index=None):
        self.func, self.call, self.dest, self.kind = func, call, dest, kind
        self.offset = offset            # True: appends / writes at an offset
        self.fmt = fmt                  # format text (fmt) or None
        self.fmt_args = fmt_args        # argument token lists after the format / the source
        self.line = line
        self.producer = producer        # producer name
        self.protect = protect          # protect helper name
        self.vfmt = vfmt
        self.fmt_index = fmt_index
        self.reach = None               # "sink", "fragment", "keywords-only", None
        self.parity_start = 0


class Sink:
    def __init__(self, func, kind, arg, line, call):
        self.func, self.kind, self.arg, self.line, self.call = func, kind, arg, line, call


def parse_functions(lexed, path):
    toks = lexed.toks
    funcs = []
    i, depth = 0, 0
    n = len(toks)
    while i < n:
        t = toks[i]
        if t.text == "{":
            # namespace / extern "C" blocks are transparent
            prev = toks[i - 1] if i > 0 else None
            if prev is not None and (prev.kind == "str" and i >= 2 and toks[i - 2].text == "extern"):
                i += 1
                continue
            if i >= 2 and toks[i - 2].text == "namespace":
                i += 1
                continue
            j = match_paren(toks, i, "{", "}")
            if j < 0:
                raise ParseError("%s:%d: unbalanced braces" % (path, t.line))
            k = i - 1
            while k >= 0 and toks[k].kind == "id" and toks[k].text in ("const", "override", "noexcept", "throw"):
                k -= 1
            if k >= 0 and toks[k].text == ")":
                # find matching '('
                d, m = 0, k
                while m >= 0:
                    if toks[m].text == ")":
                        d += 1
                    elif toks[m].text == "(":
                        d -= 1
                        if d == 0:
                            break
                    m -= 1
                if m <= 0 or toks[m - 1].kind != "id":
                    i = j + 1
                    continue
                name = toks[m - 1].text
                if name in STATEMENT_KEYWORDS or name in ("if", "while", "for", "switch"):
                    raise ParseError("%s:%d: statement block at file scope" % (path, t.line))
                # return type tokens
                r = m - 2
                while r >= 0 and toks[r].text not in (";", "}", "{") and toks[r].kind != "pp":
                    r -= 1
                head = toks[r + 1:m - 1]
                export = any(x.text in ("DLLEXPORT", "__declspec") for x in head) and \
                    (any(x.text == "DLLEXPORT" for x in head) or any(x.text == "dllexport" for x in head))
                params = []
                for idx, ptoks in enumerate(split_args(toks[m + 1:k])):
                    ptoks = [x for x in ptoks]
                    if "=" in [x.text for x in ptoks]:
                        ptoks = ptoks[:[x.text for x in ptoks].index("=")]
                    ids = [x for x in ptoks if x.kind == "id"]
                    if not ids or (len(ptoks) == 1 and ptoks[0].text == "void"):
                        continue
                    pname = ids[-1].text
                    params.append(Param(pname, " ".join(x.text for x in ptoks[:-1]), idx))
                f = Func(path, name, export, params, toks[i + 1:j], toks[m - 1].line, toks[j].line, lexed)
                funcs.append(f)
            i = j + 1
            continue
        if t.text == "}":
            pass
        i += 1
    return funcs


def analyse_body(f):
    toks = f.body
    n = len(toks)
    # declarations
    _collect_decls(f)
    for i, t in enumerate(toks):
        if t.kind == "id" and i + 1 < n and toks[i + 1].text == "(" and t.text not in STATEMENT_KEYWORDS \
                and t.text not in ("if", "while", "for", "switch", "return", "catch"):
            j = match_paren(toks, i + 1)
            if j < 0:
                raise ParseError("%s:%d: unbalanced parentheses" % (f.file, t.line))
            recv = None
            if i > 0 and toks[i - 1].text in ("->", "."):
                k = i - 2
                chain = []
                while k >= 0 and (toks[k].kind == "id" or toks[k].text in ("->", ".")):
                    chain.insert(0, toks[k])
                    k -= 1
                recv = chain
            args = split_args(toks[i + 2:j])
            if len(args) == 1 and not args[0]:
                args = []
            f.calls.append(Call(t.text, recv, args, t.line, i, j, toks[j].line))
        if t.text == "=" and i > 0:
            # left side: member chain ending at i-1 (allow [..])
            k = i - 1
            if toks[k].text == "]":
                d = 0
                while k >= 0:
                    if toks[k].text == "]":
                        d += 1
                    elif toks[k].text == "[":
                        d -= 1
                        if d == 0:
                            break
                    k -= 1
                k -= 1
                if k < 0:
                    continue
                array_init = True
            else:
                array_init = False
            if toks[k].kind != "id":
                continue
            chain_end = k
            while k - 2 >= 0 and toks[k - 1].text in ("->", ".") and toks[k - 2].kind == "id":
                k -= 2
            lhs = "".join(x.text for x in toks[k:chain_end + 1])
            # rhs until ; or , at depth 0
            d, e = 0, i + 1
            while e < n:
                tx = toks[e].text
                if tx in ("(", "[", "{"):
                    d += 1
                elif tx in (")", "]", "}"):
                    if d == 0:
                        break
                    d -= 1
                elif tx in (";",) and d == 0:
                    break
                elif tx == "," and d == 0:
                    break
                e += 1
            rhs = toks[i + 1:e]
            if array_init and toks[chain_end + 1].text == "[" and not _is_decl_at(toks, k):
                continue   # x[i] = ...: element write (e.g. szYY[2] = 0), not a value of x
            f.assigns[lhs].append((t.line, rhs))
        # constructor-style declaration: _bstr_t b(v);
        if t.kind == "id" and i + 2 < n and toks[i + 1].kind == "id" and toks[i + 2].text == "(" and \
                (t.text in TYPE_KEYWORDS or t.text.endswith("_t") or t.text.endswith("Ptr")) and \
                (i == 0 or toks[i - 1].text in (";", "{", "}", ")", "const")):
            j = match_paren(toks, i + 2)
            if j > 0 and j + 1 < n and toks[j + 1].text == ";":
                f.assigns[toks[i + 1].text].append((t.line, toks[i + 3:j]))


def _is_decl_at(toks, k):
    return k > 0 and (toks[k - 1].kind == "id" and toks[k - 1].text not in STATEMENT_KEYWORDS
                      and toks[k - 1].text not in ("return",)) or (k > 0 and toks[k - 1].text == "*")


def _collect_decls(f):
    toks = f.body
    n = len(toks)
    starts = [0] + [i + 1 for i, t in enumerate(toks) if t.text in (";", "{", "}")]
    for s in starts:
        i = s
        # skip labels / else / for (
        while i < n and (toks[i].text in ("else", "do", "try") or
                         (toks[i].text == "case" and False)):
            i += 1
        if i < n and toks[i].text in ("case", "default"):
            while i < n and toks[i].text != ":":
                i += 1
            i += 1
        if i < n and toks[i].text == "for" and i + 1 < n and toks[i + 1].text == "(":
            i += 2
        if i >= n or toks[i].kind != "id" or toks[i].text in STATEMENT_KEYWORDS:
            continue
        # type tokens
        j = i
        type_toks = []
        while j < n and (toks[j].kind == "id" or toks[j].text in ("::", "<", ">")):
            type_toks.append(toks[j])
            j += 1
        if len(type_toks) < 2:
            # "T *x" with a single type word
            if len(type_toks) == 1 and j < n and toks[j].text in ("*", "&"):
                pass
            else:
                continue
        # the last id in type_toks may be the declared name
        ptr = 0
        if j < n and toks[j].text in ("*", "&"):
            while j < n and toks[j].text in ("*", "&"):
                ptr += 1
                j += 1
            if j < n and toks[j].kind == "id":
                name_tok = toks[j]
                j += 1
            else:
                continue
        else:
            name_tok = type_toks.pop()
        if not type_toks:
            continue
        if j < n and toks[j].text not in ("=", ";", "[", ",", "("):
            continue
        if type_toks[0].text in STATEMENT_KEYWORDS:
            continue
        tnames = [x.text for x in type_toks]
        arr = j < n and toks[j].text == "["
        f.decls[name_tok.text] = {"type": " ".join(tnames), "ptr": ptr, "array": arr, "line": name_tok.line}
        # further declarators: , *b = ..., c[10]
        d, e = 0, j
        while e < n and not (toks[e].text == ";" and d == 0):
            if toks[e].text in ("(", "[", "{"):
                d += 1
            elif toks[e].text in (")", "]", "}"):
                d -= 1
            elif toks[e].text == "," and d == 0:
                q = e + 1
                p2 = 0
                while q < n and toks[q].text in ("*", "&"):
                    p2 += 1
                    q += 1
                if q < n and toks[q].kind == "id":
                    arr2 = q + 1 < n and toks[q + 1].text == "["
                    f.decls.setdefault(toks[q].text, {"type": " ".join(tnames), "ptr": p2, "array": arr2,
                                                      "line": toks[q].line})
            e += 1


def var_kind(f, name):
    """'string', 'int', 'variant', 'other' or None for a local / parameter name."""
    if name in f.param_by_name:
        ty = f.param_by_name[name].type
        ptr = "*" in ty or "[" in ty
        words = set(re.findall(r"\w+", ty))
    elif name in f.decls:
        d = f.decls[name]
        words = set(d["type"].split())
        ptr = d["ptr"] > 0 or d["array"]
    else:
        return None
    if words & STRING_TYPES:
        return "string"
    if "char" in words:
        return "string" if ptr else "int"
    if words & {"_variant_t", "VARIANT"}:
        return "variant"
    if words & INT_TYPES and not ptr:
        return "int"
    return "other"


# ---------------------------------------------------------------------------
# Writes, sinks, reach
# ---------------------------------------------------------------------------

def collect_writes_and_sinks(f, macros, sink_funcs):
    for c in f.calls:
        name = c.name
        # protect helpers that write a buffer (shape 2, writes=True)
        if name in PROTECT:
            spec = PROTECT[name]
            bi = spec.get("buffer_arg")
            if spec.get("writes") and bi is not None and bi < len(c.args):
                key, off = buffer_key(c.args[bi])
                if key:
                    f.writes[key].append(Write(f, c, key, "protect", off, None, [], c.line, protect=name))
            continue
        if c.recv is None and name in WRITERS:
            kind, di = WRITERS[name]
            if di >= len(c.args):
                continue
            key, off = buffer_key(c.args[di])
            dest = key if key else "?" + expr_text(c.args[di])
            if kind in ("fmt", "fmt-cat", "vfmt"):
                fmt, fi = None, None
                for ai in range(di + 1, len(c.args)):
                    v = literal_value(c.args[ai], macros)
                    if v is not None:
                        fmt, fi = v, ai
                        break
                    if kind == "vfmt":
                        break
                if fi is None:
                    # non-literal format: the format argument is the first after dest (and size)
                    fi = di + 1
                    while fi < len(c.args) - 1 and _looks_size(c.args[fi]):
                        fi += 1
                fmt_args = c.args[fi + 1:] if fi is not None else []
                w = Write(f, c, dest, "fmt", off or kind == "fmt-cat", fmt, fmt_args, c.line,
                          vfmt=(kind == "vfmt"), fmt_index=fi)
                w.fmt_toks = c.args[fi] if fi is not None and fi < len(c.args) else []
            else:
                si = di + 1
                while si < len(c.args) - 1 and _looks_size(c.args[si]):
                    si += 1
                if kind == "copy" and name in ("strncpy",):
                    si = di + 1
                src = c.args[si] if si < len(c.args) else []
                w = Write(f, c, dest, kind, off or kind == "cat", None, [src], c.line)
            f.writes[dest].append(w)
            continue
        if c.recv is not None and name in METHOD_WRITERS:
            key, off = buffer_key(c.recv[:-1] if c.recv and c.recv[-1].text in ("->", ".") else c.recv)
            key = key or "?" + expr_text(c.recv)
            fmt = literal_value(c.args[0], macros) if c.args else None
            w = Write(f, c, key, "fmt", METHOD_WRITERS[name] == "fmt-cat", fmt, c.args[1:], c.line, fmt_index=0)
            w.fmt_toks = c.args[0] if c.args else []
            w.method = True
            f.writes[key].append(w)
            continue
        if c.recv is not None and name == "Execute" and c.args:
            f.sinks.append(Sink(f, "Execute", c.args[0], c.line, c))
            continue
        if c.recv is not None and name == "Open" and c.args:
            alltext = " ".join(x.text for a in c.args for x in a)
            recv_name = c.recv[-2].text if len(c.recv) >= 2 else ""
            rkind = (f.decls.get(recv_name) or {}).get("type", "")
            if recv_name in f.param_by_name:
                rkind = f.param_by_name[recv_name].type
            if "adConnect" in alltext or "Connection" in rkind:
                continue
            if re.search(r"\bad(Cmd|Open|Lock)", alltext) or "Recordset" in rkind:
                f.sinks.append(Sink(f, "Recordset.Open", c.args[0], c.line, c))
            else:
                # not ADO-looking (e.g. a log file object): reported, not treated as SQL
                f.ambiguous.append({"file": os.path.basename(f.file), "line": c.line, "function": f.name,
                                    "call": expr_text(c.recv) + "Open(" + expr_text(c.args[0]) + ", ...)"})
            continue
        if c.recv is None and name in sink_funcs:
            ai = sink_funcs[name]
            if ai < len(c.args):
                f.sinks.append(Sink(f, "call " + name, c.args[ai], c.line, c))
            continue
        if c.recv is None and name in PRODUCERS:
            spec = PRODUCERS[name]
            outs = spec["out"] if isinstance(spec["out"], list) else [spec["out"]]
            for oi in outs:
                if oi < len(c.args):
                    key, off = buffer_key(c.args[oi])
                    if key:
                        w = Write(f, c, key, "producer", off, None, [], c.line, producer=name)
                        w.out_index = oi
                        f.writes[key].append(w)
            continue
    # ->CommandText = buf
    toks = f.body
    for i, t in enumerate(toks):
        if t.text == "CommandText" and i + 1 < len(toks) and toks[i + 1].text == "=":
            e = i + 2
            while e < len(toks) and toks[e].text != ";":
                e += 1
            f.sinks.append(Sink(f, "CommandText", toks[i + 2:e], t.line, None))
    # unknown callees that receive a local buffer (possible producers)
    for c in f.calls:
        if c.name in WRITERS or c.name in PRODUCERS or c.name in PROTECT or c.name in READONLY_CALLS \
                or c.name in sink_funcs or c.name in METHOD_WRITERS or c.recv is not None \
                or READONLY_PATTERN.search(c.name) or c.name in COMPUTED_CALLS:
            continue
        for ai, a in enumerate(c.args):
            key, off = buffer_key(a)
            if key and (var_kind(f, key.split("->")[0].split(".")[0]) == "string" or (a and a[0].text == "&")):
                base = key.split("->")[0].split(".")[0]
                if base in f.param_by_name and "->" not in key and "." not in key:
                    continue    # forwarding our own parameter: not a write into a local buffer
                if base not in f.decls and base not in f.param_by_name:
                    continue
                if f.decls.get(base, {}).get("type", "") in ("_ConnectionPtr", "_RecordsetPtr"):
                    continue
                w = Write(f, c, key, "unknown-call", off, None, [], c.line, producer=c.name)
                w.out_index = ai
                f.writes[key].append(w)


def _looks_size(a):
    s = expr_text(a)
    return bool(re.fullmatch(r"(sizeof\s*\(.*\)|\d+|_countof\(.*\)|[A-Z_][A-Z0-9_]*|n\w*Size\w*|SQL_\w+)", s))


def compute_reach(f):
    """Mark which writes build SQL. Returns set of sink buffer keys and fragments."""
    sql_bufs = OrderedDict()
    for s in f.sinks:
        key, off = buffer_key(s.arg)
        if key:
            sql_bufs[key] = "sink"
    # fragments, transitively
    changed = True
    while changed:
        changed = False
        for key in list(sql_bufs):
            for w in f.writes.get(key, []):
                used = w.fmt_args
                if w.kind == "fmt" and w.fmt is not None:
                    used = w.fmt_args[:sum(c["slots"] for c in parse_format(w.fmt))]
                for a in used:
                    k2, _ = buffer_key(a)
                    if k2 and k2 != key and k2 in f.writes and k2 not in sql_bufs:
                        sql_bufs[k2] = "fragment"
                        changed = True
    for key, kind in sql_bufs.items():
        for w in f.writes.get(key, []):
            w.reach = kind
    for key, ws in f.writes.items():
        for w in ws:
            if w.reach is None and w.kind == "fmt" and w.fmt and SQL_KEYWORDS.search(w.fmt) and \
                    re.search(r"\b(SELECT|INSERT|UPDATE|DELETE|EXEC)\b", w.fmt, re.I):
                w.reach = "keywords-only"
    return sql_bufs


# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------

class Ctx:
    """Shared analysis state."""

    def __init__(self, funcs, macros_by_file):
        self.funcs = funcs
        self.by_name = defaultdict(list)
        for f in funcs:
            self.by_name[f.name].append(f)
        self.macros_by_file = macros_by_file


def sources_of_expr(ctx, f, toks, line, depth=0, seen=None, binding=None):
    """Sources of an expression evaluated in f before 'line'. Returns list of (kind, detail)."""
    if seen is None:
        seen = set()
    out = []
    if depth > 12:
        return [("unknown", "trace depth")]
    macros = ctx.macros_by_file.get(f.file, {})
    if not toks:
        return [("unknown", "empty expression")]
    # GetItem("Col") anywhere -> recordset
    for i, t in enumerate(toks):
        if t.text == "GetItem" and i + 2 < len(toks) and toks[i + 1].text == "(":
            j = match_paren(toks, i + 1)
            col = toks[i + 2].value if toks[i + 2].kind == "str" else "index " + expr_text(toks[i + 2:j])
            out.append(("recordset", "column %s" % col))
    if out:
        return out
    i = 0
    skip_until = -1
    for idx, t in idents_in(toks):
        if idx <= skip_until:
            continue
        name = t.text
        nxt = toks[idx + 1].text if idx + 1 < len(toks) else None
        if name in ("sizeof", "__uuidof"):
            j = match_paren(toks, idx + 1) if nxt == "(" else idx
            skip_until = j
            out.append(("constant", "sizeof"))
            continue
        if nxt == "(":
            j = match_paren(toks, idx + 1)
            if name in PROTECT:
                inner = []
                for a in split_args(toks[idx + 2:j]):
                    if a:
                        inner += sources_of_expr(ctx, f, a, line, depth + 1, seen, binding)
                out += protected_sources(name, inner)
                skip_until = j
                continue
            if name in COMPUTED_CALLS:
                out.append(("computed", name + "()"))
                skip_until = j
                continue
            if name in TYPE_KEYWORDS or name in STRING_TYPES:
                continue     # functional cast / constructor: look at the inner expression
            if name in ("toupper", "tolower", "strtok", "strstr", "strchr", "strrchr", "_strupr", "_strlwr"):
                continue     # value derived from the arguments
            # other calls: callee defined in the tree returning a value, or unknown
            args = split_args(toks[idx + 2:j])
            if not any(a for a in args):
                out.append(("computed", name + "()"))
            else:
                sub = []
                for a in args:
                    sub += sources_of_expr(ctx, f, a, line, depth + 1, seen, binding)
                out += [(k, d + " via " + name + "()") if k not in ("constant", "computed") else (k, d)
                        for k, d in sub]
            skip_until = j
            continue
        if name in macros:
            out.append(("constant", "macro " + name))
            continue
        if name in TYPE_KEYWORDS or name in STRING_TYPES or name in ("NULL", "true", "false", "TRUE", "FALSE"):
            if name in ("NULL", "true", "false", "TRUE", "FALSE"):
                out.append(("constant", name))
            continue
        # member chain
        chain = name
        k = idx + 1
        while k + 1 < len(toks) and toks[k].text in ("->", ".") and toks[k + 1].kind == "id":
            chain += toks[k].text + toks[k + 1].text
            k += 2
        out += sources_of_name(ctx, f, name, chain, line, depth, seen, binding)
    for t in toks:
        if t.kind in ("str", "num", "chr"):
            out.append(("constant", "literal"))
            break
    if not out:
        out.append(("unknown", "no traceable operand in '%s'" % expr_text(toks)))
    return out


def sources_of_name(ctx, f, name, chain, line, depth, seen, binding):
    if name in f.param_by_name:
        if binding is not None and name in binding:
            cf, ctoks, cline = binding[name]
            return sources_of_expr(ctx, cf, ctoks, cline, depth + 1, seen, None)
        detail = chain if chain != name else name
        if f.export:
            return [("export-param", detail)]
        return helper_param_sources(ctx, f, name, chain, depth, seen)
    if name.startswith("g_") or name.startswith("s_"):
        return [("config", chain)]
    if re.fullmatch(r"(ad|VT_)\w+|[A-Z][A-Z0-9_]+", name):
        return [("constant", name)]
    if name in ("ptm", "pTm") or chain.split("->")[-1].startswith("tm_"):
        pass
    key = (f.file, f.name, chain, line, id(binding) if binding else 0)
    if key in seen:
        return []      # recursion on the current path
    memo = _MEMO.get(key) if binding is None else None
    if memo is not None:
        return list(memo)
    seen.add(key)
    try:
        out = _sources_of_local(ctx, f, name, chain, line, depth, seen, binding)
    finally:
        seen.discard(key)
    if binding is None:
        _MEMO[key] = list(out)
    return out


_MEMO = {}


def _sources_of_local(ctx, f, name, chain, line, depth, seen, binding):
    out = []
    # writes to the buffer (writer calls / producers), then assignments
    ws = [w for w in f.writes.get(chain, []) if w.line <= line] or \
        ([w for w in f.writes.get(chain, [])] if not f.assigns.get(chain) else [])
    if chain != name and not ws:
        ws = [w for w in f.writes.get(name, []) if w.line <= line]
    for w in ws:
        out += sources_of_write(ctx, f, w, depth + 1, seen, binding)
    asg = [(l, r) for l, r in f.assigns.get(chain, []) if l <= line] or \
        ([] if ws else f.assigns.get(chain, []))
    if chain != name:
        asg += [(l, r) for l, r in f.assigns.get(name, []) if l <= line]
    for l, rhs in asg:
        out += sources_of_expr(ctx, f, rhs, l, depth + 1, seen, binding)
    if not out:
        if chain != name and (name in f.decls or name in f.assigns or name in f.writes):
            # struct member of a local: look at the base
            out += [(k, d) for k, d in sources_of_name(ctx, f, name, name, line, depth + 1, seen, binding)]
        if not out:
            if name in f.decls:
                out.append(("unknown", "local %s never written before use" % chain))
            else:
                out.append(("unknown", "unresolved name %s" % chain))
    return out


def sources_of_write(ctx, f, w, depth, seen, binding):
    if w.kind == "protect":
        bi = PROTECT[w.protect].get("buffer_arg")
        inner = []
        for ai, a in enumerate(w.call.args):
            if ai != bi and a and not _looks_size(a):
                inner += sources_of_expr(ctx, f, a, w.line, depth + 1, seen, binding)
        return protected_sources(w.protect, inner)
    if w.kind == "producer":
        spec = PRODUCERS[w.producer]
        oi = getattr(w, "out_index", None)
        mode = spec.get("per_out", {}).get(oi, "from_args" if "from_args" in spec else "sources")
        if mode == "computed":
            return [("computed", "%s() out %d" % (w.producer, oi))]
        if mode == "from_args" and "from_args" in spec:
            out = []
            for ai in spec["from_args"]:
                if ai < len(w.call.args):
                    out += sources_of_expr(ctx, f, w.call.args[ai], w.line, depth + 1, seen, binding)
            return out or [("unknown", w.producer)]
        return list(spec.get("sources", [("unknown", w.producer)]))
    if w.kind == "unknown-call":
        cw = callee_writes_param(ctx, w.producer, w.out_index)
        if cw is False:
            return []
        if cw:
            cf, inner = cw
            bind = {p.name: (f, w.call.args[p.index], w.line) for p in cf.params if p.index < len(w.call.args)}
            out = []
            for iw in inner:
                out += sources_of_write(ctx, cf, iw, depth + 1, seen, bind)
            return out
        return [("unknown", "%s() may write %s" % (w.producer, w.dest))]
    out = []
    if w.kind == "fmt":
        if w.fmt is None:
            out.append(("unknown", "non-literal format"))
            for a in w.fmt_args:
                out += sources_of_expr(ctx, f, a, w.line, depth + 1, seen, binding)
            return out
        # per conversion: an integer conversion can only print digits (verified "int-only");
        # %s pieces are traced; arguments beyond the conversions are not printed
        out.append(("constant", "literal"))
        slot = 0
        for c in parse_format(w.fmt):
            slot += c["slots"] - 1
            if slot >= len(w.fmt_args):
                out.append(("unknown", "fewer arguments than conversions"))
                break
            a = w.fmt_args[slot]
            if c["conv"] in NUMERIC_CONVS:
                out.append(("int-only", "%s of %s" % (c["spec"], expr_text(a))))
            elif c["conv"] in "cC" and _is_int_expr(f, a):
                out.append(("int-only", "%s of %s" % (c["spec"], expr_text(a))))
            else:
                out += sources_of_expr(ctx, f, a, w.line, depth + 1, seen, binding)
            slot += 1
        return out
    for a in w.fmt_args:
        out += sources_of_expr(ctx, f, a, w.line, depth + 1, seen, binding)
    return out


SOURCE_KINDS = ("export-param", "recordset", "unknown", "helper-param", "config", "computed", "int-only", "constant")


def _is_int_expr(f, a):
    """An integer-typed argument: integer literal, or a variable declared with an integer type."""
    if len(a) == 1 and a[0].kind in ("num", "chr"):
        return True
    key, _ = buffer_key(a)
    return bool(key) and "->" not in key and "." not in key and var_kind(f, key) == "int"


def protected_sources(helper, inner):
    """Sources that pass through a protection helper: kind 'protected:<helper>', detail keeps the
    underlying '<kind>: <detail>' so the row still names where the value comes from."""
    out = []
    for k, d in inner:
        if k.startswith("protected:"):
            out.append((k, d))
        else:
            out.append(("protected:" + helper, "%s: %s" % (k, d)))
    return out or [("protected:" + helper, "constant: literal")]


def underlying_kind(k, d):
    if not k.startswith("protected:"):
        return k
    u = d.split(":", 1)[0]
    return u if u in SOURCE_KINDS else None      # e.g. "check: <name>" from a checker helper


def callee_writes_param(ctx, callee, index):
    """None: callee not in the tree; False: in the tree and never writes that parameter;
    (func, writes): the writes it makes into that parameter."""
    callees = ctx.by_name.get(callee)
    if not callees:
        return None
    cf = callees[0]
    if index is None or index >= len(cf.params):
        return False
    pname = cf.params[index].name
    inner = [x for x in cf.writes.get(pname, []) if x.kind != "unknown-call"]
    return (cf, inner) if inner else False


def helper_param_sources(ctx, f, name, chain, depth, seen):
    p = f.param_by_name[name]
    callers = []
    for g in ctx.funcs:
        for c in g.calls:
            if c.name == f.name and c.recv is None and p.index < len(c.args):
                callers.append((g, c))
    if not callers:
        return [("helper-param", "%s of %s (no callers)" % (chain, f.name))]
    out = []
    for g, c in callers:
        key = ("helper", f.name, name, g.name, c.line)
        if key in seen:
            continue
        seen.add(key)
        try:
            sub = sources_of_expr(ctx, g, c.args[p.index], c.line, depth + 1, seen, None)
        finally:
            seen.discard(key)
        out += [(k, "%s (via %s:%d %s)" % (d, os.path.basename(g.file), c.line, f.name)) for k, d in sub]
    return out or [("helper-param", "%s of %s (recursive)" % (chain, f.name))]


# ---------------------------------------------------------------------------
# Format / context
# ---------------------------------------------------------------------------

_CONV_RE = re.compile(r"%(?P<flags>[-+ #0]*)(?P<width>\*|\d+)?(?:\.(?P<prec>\*|\d+))?"
                      r"(?P<len>I64|I32|hh|h|ll|l|L|z|j|t|w)?(?P<conv>[diouxXeEfgGaAcCsSpn%])")
NUMERIC_CONVS = set("diouxXeEfgGaAp")
IDENT_KW = {"FROM", "INTO", "UPDATE", "JOIN", "TABLE", "EXEC", "EXECUTE", "USE", "BY", "DATABASE"}
FRAG_KW = {"WHERE", "AND", "OR", "ON", "SET", "HAVING", "SELECT", "NOT"}
NUM_KW = {"TOP", "VALUES", "IN", "LIKE", "BETWEEN"}


def parse_format(fmt):
    """List of conversions: dict(spec, conv, start, end, argslots)."""
    convs = []
    for m in _CONV_RE.finditer(fmt):
        if m.group("conv") == "%":
            continue
        slots = 1 + (m.group("width") == "*") + (m.group("prec") == "*")
        convs.append({"spec": m.group(0), "conv": m.group("conv"), "start": m.start(), "end": m.end(),
                      "slots": slots, "len": m.group("len") or ""})
    return convs


def quote_parity(text, start=0):
    p = start
    for ch in text:
        if ch == "'":
            p ^= 1
    return p


def strip_conversions(fmt):
    """Template text with every conversion replaced by \\x00 (for adjacency / keyword checks)."""
    return _CONV_RE.sub(lambda m: "%" if m.group("conv") == "%" else "\x00", fmt)


def classify_context(fmt, conv_index, convs, parity_start, inherited, dest_is_sink, prev_contexts):
    c = convs[conv_index]
    before = fmt[:c["start"]]
    after = fmt[c["end"]:]
    before_t = strip_conversions(before)
    after_t = strip_conversions(after)
    if quote_parity(before_t, parity_start):
        return "literal"
    whole = strip_conversions(fmt).strip() == "\x00"
    if whole:
        if inherited:
            return inherited
        return "whole-sql" if dest_is_sink else "unknown"
    prev = before_t[-1:] if before_t else ""
    nxt = after_t[:1]
    if prev == "\x00" and prev_contexts and prev_contexts[-1] == "identifier":
        return "identifier"
    if re.match(r"[A-Za-z0-9_\]\.\[]", prev or " ") or re.match(r"[A-Za-z0-9_\[\.]", nxt or " "):
        return "identifier"
    if nxt == "\x00" and re.match(r"[A-Za-z0-9_]", prev or " "):
        return "identifier"
    stripped = before_t.rstrip()
    m = re.search(r"([A-Za-z_]+)\s*$", stripped)
    if m and stripped.endswith(m.group(1)):
        w = m.group(1).upper()
        if w in IDENT_KW:
            return "identifier"
        if w in NUM_KW:
            return "numeric"
        if w in FRAG_KW:
            return "sql-fragment"
    last = stripped[-1:] if stripped else ""
    if last in ("=", "<", ">", "+", "-", "*", "/"):
        return "numeric"
    if last in ("(", ","):
        kws = [(mm.start(), mm.group(1).upper()) for mm in
               re.finditer(r"\b(SELECT|FROM|WHERE|VALUES|INTO|SET|IN|AND|OR|ON|BY)\b", before_t, re.I)]
        if kws:
            k = kws[-1][1]
            if k in ("VALUES", "IN", "WHERE", "AND", "OR", "SET", "ON"):
                return "numeric"
            if k == "INTO":
                return "identifier"
            if k == "SELECT":
                return "sql-fragment"
            if k == "BY":
                return "identifier"
        if inherited:
            return inherited
        return "unknown"
    if inherited:
        return inherited
    if not stripped and not after_t.strip():
        return "whole-sql" if dest_is_sink else "unknown"
    if not stripped and dest_is_sink:
        return "sql-fragment"
    return "unknown"


# ---------------------------------------------------------------------------
# Rows
# ---------------------------------------------------------------------------

STATUS_ORDER = ["constant", "safe-int", "computed-int-only", "validated", "allowlisted", "escaped", "UNPROTECTED"]
PROTECTED_STATUSES = ("escaped", "allowlisted", "validated")
EXEMPT_STATUSES = ("constant", "safe-int", "computed-int-only")


def worst_status(statuses):
    best = "constant"
    for s in statuses:
        if STATUS_ORDER.index(s) > STATUS_ORDER.index(best):
            best = s
    return best


class Row:
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def as_dict(self):
        return {k: v for k, v in self.__dict__.items() if k not in ("path", "call_i0")}


def fail_reason(row):
    """Source-independent policy (D026): every string argument must go through the helper of its
    context (SqlLit for literals, SqlIdent for identifiers, SqlInt for numbers), whatever its source.
    Exempt: true constants (literals, the Get*Table fixed sets), integer conversions of integer
    values, and string pieces the script verified are built only from integer conversions and
    constants (computed-int-only). Returns the reason the row fails, or None."""
    if row.derived or getattr(row, "accepted", False):
        return None
    if getattr(row, "ignored_result", False):
        return "result ignored"
    if row.mismatch:
        return "helper used in the wrong context"
    contexts = row.context.split("|")
    if row.status in EXEMPT_STATUSES:
        return None
    if row.status in PROTECTED_STATUSES:
        return "unknown context" if "unknown" in contexts else None
    if "unknown" in contexts:
        return "unknown context"
    if row.conversion in ("%c", "%C"):
        return "%c of text"
    return "unprotected " + "|".join(contexts)


def row_fails(row):
    row.reason = fail_reason(row)
    return row.reason is not None


def status_from_sources(srcs, context):
    """Status for a string-valued argument given its sources."""
    prot = [k.split(":", 1)[1] for k, _ in srcs if k.startswith("protected:")]
    other = [k for k, _ in srcs if not k.startswith("protected:")]
    notes = []
    if prot and all(k in ("constant", "int-only") for k in other):
        st = worst_status(PROTECT[p]["status"] for p in prot) if len(set(prot)) > 1 else PROTECT[prot[0]]["status"]
        for p in set(prot):
            want = PROTECT[p]["context"]
            if context not in (want, "unknown") and not (want == "literal" and context == "literal"):
                notes.append("helper %s used in %s context" % (p, context))
                st = "UNPROTECTED"
        return st, notes
    if all(k in ("constant",) for k in other):
        return "constant", notes
    if all(k in ("constant", "int-only") for k in other):
        return "computed-int-only", notes
    if prot:
        notes.append("only some paths protected")
    return "UNPROTECTED", notes


def protected_by_check(f, key, line):
    """A checker-style helper (writes=False) applied to key before line."""
    for c in f.calls:
        if c.name in PROTECT and not PROTECT[c.name].get("writes", True) and c.line <= line:
            bi = PROTECT[c.name].get("buffer_arg")
            if bi is not None and bi < len(c.args):
                k, _ = buffer_key(c.args[bi])
                if k == key:
                    return c.name
    return None


def partial_escape(f, key):
    """The original 'double the first quote' hack on this buffer (not protection)."""
    for w in f.writes.get(key, []):
        if w.kind == "cat" and w.fmt_args and literal_value(w.fmt_args[0], {}) == "'":
            return True
    return False


class Analyzer:
    def __init__(self, ctx):
        self.ctx = ctx
        self.rows = OrderedDict()
        self.sites = OrderedDict()
        self.frag_ctx = defaultdict(set)

    def run(self):
        for f in self.ctx.funcs:
            self.analyse_function(f)

    def site_id(self, w):
        sid = (w.func.file, w.line, w.call.i0 if w.call else 0)
        if w.kind in ("producer", "unknown-call"):
            sid += (getattr(w, "out_index", None),)     # one site per filled out-parameter
        return sid

    def analyse_function(self, f):
        sql_bufs = getattr(f, "sql_bufs", {})
        # running quote parity per buffer, in line order
        order = sorted([w for ws in f.writes.values() for w in ws if w.reach], key=lambda w: (w.line, w.call.i0 if w.call else 0))
        parity = {}
        for w in order:
            start = parity.get(w.dest, 0) if w.offset else 0
            w.parity_start = start
            parity[w.dest] = quote_parity(self.literal_text(w), start)
        # top-level writes first; fragment writes are emitted from the place they are embedded,
        # with the context of that place. Fragments never reached that way are emitted last.
        for w in order:
            if w.reach in ("sink", "keywords-only"):
                self.emit_write(f, w, inherited=None, parent=None)
        for w in order:
            if w.reach == "fragment" and self.site_id(w) not in self.sites:
                self.emit_write(f, w, inherited=None, parent=None)

    def literal_text(self, w):
        if w.kind == "fmt" and w.fmt is not None:
            return strip_conversions(w.fmt)
        if w.kind in ("copy", "cat") and w.fmt_args:
            v = literal_value(w.fmt_args[0], self.ctx.macros_by_file.get(w.func.file, {}))
            if v is not None:
                return v
        return ""

    def export_of(self, f):
        if f.export:
            return f.name
        names = set()
        for g in self.ctx.funcs:
            for c in g.calls:
                if c.name == f.name and c.recv is None:
                    names.add(g.name if g.export else "(%s)" % g.name)
        return ",".join(sorted(names)) if names else "-"

    def emit_write(self, f, w, inherited, parent):
        if w.kind == "protect":
            return
        if w.kind == "unknown-call" and callee_writes_param(self.ctx, w.producer, w.out_index) is False:
            return
        sid = self.site_id(w)
        site = self.sites.get(sid)
        macros = self.ctx.macros_by_file.get(f.file, {})
        dest_is_sink = w.reach == "sink"
        if site is not None:
            if parent is not None:
                site["parents"].add(parent)
            if inherited is None or inherited in site["inherited"]:
                return
        if site is None:
            site = {"file": os.path.basename(f.file), "path": f.file, "line": w.line, "end_line": w.call.end_line if w.call else w.line,
                    "function": f.name, "export": self.export_of(f), "dest": w.dest, "writer": w.call.name if w.call else w.kind,
                    "reach": w.reach, "format": w.fmt, "rows": [], "notes": [], "parents": set(), "inherited": set()}
            if parent is not None:
                site["parents"].add(parent)
            self.sites[sid] = site
        site["inherited"].add(inherited)
        self._cur_sid = sid
        rows = []
        if w.kind in ("producer", "unknown-call"):
            srcs = sources_of_write(self.ctx, f, w, 0, set(), None)
            ctxname = inherited or "unknown"
            st, notes = status_from_sources(srcs, ctxname)
            rows.append(self.make_row(f, w, -10 - (getattr(w, "out_index", 0) or 0),
                                      "%s(...) -> %s" % (w.producer, w.dest), "out-arg", ctxname, srcs, st, notes))
        elif w.kind == "fmt":
            if w.fmt is None:
                srcs = sources_of_expr(self.ctx, f, w.fmt_toks, w.line) if getattr(w, "fmt_toks", None) else [("unknown", "format")]
                ctxname = "whole-sql" if dest_is_sink else (inherited or "unknown")
                st, notes = status_from_sources(srcs, ctxname)
                if w.vfmt:
                    notes.append("vsprintf: arguments come from a va_list")
                rows.append(self.make_row(f, w, -1, expr_text(w.fmt_toks) if getattr(w, "fmt_toks", None) else "?",
                                          "format", ctxname, srcs, st, notes + ["non-literal format"]))
                for ai, a in enumerate(w.fmt_args):
                    s2 = sources_of_expr(self.ctx, f, a, w.line)
                    st2, n2 = status_from_sources(s2, "unknown")
                    rows.append(self.make_row(f, w, ai, expr_text(a), "?", "unknown", s2, st2, n2))
            else:
                convs = parse_format(w.fmt)
                slot = 0
                prev_contexts = []
                for ci, c in enumerate(convs):
                    slot += c["slots"] - 1
                    if slot >= len(w.fmt_args):
                        rows.append(self.make_row(f, w, slot, "(missing argument)", c["spec"], "unknown",
                                                  [("unknown", "fewer arguments than conversions")], "UNPROTECTED", []))
                        slot += 1
                        prev_contexts.append("unknown")
                        continue
                    a = w.fmt_args[slot]
                    cx = classify_context(w.fmt, ci, convs, w.parity_start, inherited, dest_is_sink, prev_contexts)
                    prev_contexts.append(cx)
                    rows.append(self.arg_row(f, w, slot, a, c, cx))
                    slot += 1
                if slot < len(w.fmt_args):
                    site["notes"].append("%d extra argument(s) not used by the format" % (len(w.fmt_args) - slot))
        else:  # copy / cat
            a = w.fmt_args[0] if w.fmt_args else []
            v = literal_value(a, macros)
            if v is not None:
                pass   # literal piece: part of the template, no argument row
            else:
                if w.parity_start:
                    cx = "literal"
                elif inherited:
                    cx = inherited
                elif dest_is_sink:
                    cx = "whole-sql" if not w.offset else "sql-fragment"
                else:
                    cx = "unknown"
                rows.append(self.arg_row(f, w, 0, a, {"spec": w.kind, "conv": "s", "len": ""}, cx))
        for r in rows:
            key = (r.file, r.line, r.call_i0, r.arg_index)
            if key in self.rows:
                old = self.rows[key]
                if r.context not in old.context.split("|"):
                    old.context = old.context + "|" + r.context
                old.mismatch = old.mismatch or r.mismatch
                if STATUS_ORDER.index(r.status) > STATUS_ORDER.index(old.status):
                    old.status = r.status
                old.fail = old.fail or r.fail or row_fails(old)
                continue
            self.rows[key] = r
            site["rows"].append(key)

    def arg_row(self, f, w, slot, a, conv, cx):
        notes = []
        macros = self.ctx.macros_by_file.get(f.file, {})
        lit = literal_value(a, macros)
        key, off = buffer_key(a)
        # inline helper as the argument: status from the helper, source from its argument
        if a and a[0].kind == "id" and a[0].text in PROTECT and len(a) > 1 and a[1].text == "(":
            name = a[0].text
            j = match_paren(a, 1)
            inner = []
            for ia in split_args(a[2:j]):
                if ia:
                    inner += sources_of_expr(self.ctx, f, ia, w.line)
            srcs = protected_sources(name, inner)
            st, notes = status_from_sources(srcs, cx)
            return self.make_row(f, w, slot, expr_text(a), conv["spec"], cx, srcs, st, notes)
        if lit is not None:
            return self.make_row(f, w, slot, expr_text(a), conv["spec"], cx, [("constant", "literal")], "constant", [])
        srcs = sources_of_expr(self.ctx, f, a, w.line)
        if conv["conv"] in NUMERIC_CONVS:
            st = "safe-int"
        elif conv["conv"] in "cC":
            st = "safe-int" if _is_int_expr(f, a) else "UNPROTECTED"
            if st == "UNPROTECTED":
                notes.append("%c of a character derived from text")
        else:
            st, notes = status_from_sources(srcs, cx)
        if key:
            chk = protected_by_check(f, key, w.line)
            if chk and st == "UNPROTECTED":
                st = PROTECT[chk]["status"]
                want = PROTECT[chk]["context"]
                if cx not in (want, "unknown"):
                    notes.append("helper %s used in %s context" % (chk, cx))
                    st = "UNPROTECTED"
                srcs = srcs + [("protected:" + chk, "check: " + key)]
            if partial_escape(f, key):
                notes.append("original first-quote doubling only (not protection)")
            # fragment buffer: emit its writes with this context; the reference row itself is
            # derived (its leaves are the rows of those writes), unless only helpers wrote it
            if key in f.writes and any(x.reach for x in f.writes[key]):
                for iw in f.writes[key]:
                    if iw.line <= w.line and iw.reach:
                        if not iw.offset:
                            iw.parity_start = quote_parity(self.prefix_text(w, slot), w.parity_start) if w.kind == "fmt" and w.fmt else w.parity_start
                        self.emit_write(f, iw, cx if cx not in ("whole-sql", "sql-fragment") else None,
                                        self.site_id(w))
                base = re.split(r"->|\.", key)[0]
                # what the leaves produced by those writes cover
                leaf_st, leaf_kinds, produced = [], set(), False
                for iw in f.writes[key]:
                    s2 = self.sites.get(self.site_id(iw)) if (iw.line <= w.line and iw.kind != "protect") else None
                    if s2:
                        produced = True
                        for k in s2["rows"]:
                            if k in self.rows:
                                leaf_st.append(self.rows[k].status)
                                leaf_kinds.update(self.rows[k].source_kinds)
                need = set()
                for k, d in srcs:
                    u = underlying_kind(k, d)
                    if u and u not in ("constant", "int-only"):
                        need.add(u)
                if produced and base in f.param_by_name:
                    # caller memory written in place on some paths: the caller's value is still a leaf
                    notes.append("parameter buffer also rewritten in place, see its writes")
                elif produced and need <= leaf_kinds:
                    notes.append("buffer reference: its writes are listed as their own rows")
                    if leaf_st:
                        st = worst_status(leaf_st)   # worst of the leaves (conversions included)
                        if st == "safe-int":
                            st = "computed-int-only"
                    row = self.make_row(f, w, slot, expr_text(a), conv["spec"], cx, srcs, st, notes)
                    row.derived = True
                    row.fail = False
                    row.reason = None
                    return row
                elif produced:
                    notes.append("buffer reference not fully covered by its writes' rows: kept as a leaf (%s)"
                                 % ", ".join(sorted(need - leaf_kinds)))
        if any(k == "recordset" for k, _ in srcs):
            notes.append("second-order: value read from a recordset")
        return self.make_row(f, w, slot, expr_text(a), conv["spec"], cx, srcs, st, notes)

    def prefix_text(self, w, slot):
        convs = parse_format(w.fmt)
        s = 0
        for c in convs:
            s += c["slots"] - 1
            if s == slot:
                return strip_conversions(w.fmt[:c["start"]])
            s += 1
        return ""

    def make_row(self, f, w, slot, arg, conv, cx, srcs, st, notes):
        kinds = []
        for k, d in srcs:
            for kk in ([underlying_kind(k, d), "protected"] if k.startswith("protected:") else [k]):
                if kk and kk not in kinds:
                    kinds.append(kk)
        details = []
        for k, d in srcs:
            s = "%s: %s" % (k, d)
            if s not in details:
                details.append(s)
        primary = next((k for k in SOURCE_KINDS if k in kinds), "protected" if "protected" in kinds else "unknown")
        risky = any(k in FAIL_SOURCES for k in kinds)
        mismatch = any("helper" in n and "context" in n for n in notes)
        row = Row(file=os.path.basename(f.file), path=f.file, line=w.line, call_i0=w.call.i0 if w.call else 0,
                  function=f.name, export=self.export_of(f), dest=w.dest, reach=w.reach, arg_index=slot, arg=arg,
                  conversion=conv, context=cx, source=primary, source_kinds=kinds, source_detail=details[:8],
                  status=st, notes=notes, fail=False, derived=False, risky=risky, mismatch=mismatch,
                  reason=None, accepted=False, accept_reason=None)
        row.fail = row_fails(row)
        return row


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def find_files(root, only=None):
    files = []
    for d in DEFAULT_FILES:
        p = os.path.join(root, d)
        if not os.path.isdir(p):
            continue
        for name in sorted(os.listdir(p)):
            if name.lower().endswith(".cpp"):
                files.append(os.path.join(p, name))
    return files


def load(paths, texts=None):
    """Lex and parse. texts: optional {path: text} for tests."""
    funcs, macros_by_file, markers = [], {}, {}
    for p in paths:
        if texts is not None and p in texts:
            text = texts[p]
        else:
            with open(p, "rb") as fh:
                raw = fh.read()
            if raw.startswith(b"\xef\xbb\xbf"):
                raw = raw[3:]
            text = raw.decode("utf-8", errors="replace")
        text = text.replace("\r\n", "\n")
        lx = lex(text, p)
        macros_by_file[p] = lx.macros
        markers[p] = lx.markers
        fs = parse_functions(lx, p)
        for f in fs:
            analyse_body(f)
        funcs += fs
    return funcs, macros_by_file, markers


def analyse(paths, texts=None):
    _MEMO.clear()
    funcs, macros_by_file, markers = load(paths, texts)
    ctx = Ctx(funcs, macros_by_file)
    # sink functions: configured + parameters that reach a sink (fixpoint)
    sink_funcs = dict(SINK_FUNCS)
    for _ in range(5):
        for f in funcs:
            f.writes = defaultdict(list)
            f.sinks = []
            f.ambiguous = []
            collect_writes_and_sinks(f, macros_by_file[f.file], sink_funcs)
        added = False
        for f in funcs:
            for s in f.sinks:
                key, _ = buffer_key(s.arg)
                if key in f.param_by_name and f.name not in sink_funcs:
                    sink_funcs[f.name] = f.param_by_name[key].index
                    added = True
        if not added:
            break
    for f in funcs:
        f.sql_bufs = compute_reach(f)
    an = Analyzer(ctx)
    an.paths = list(paths)
    an.run()
    # sinks whose argument is not a plain buffer, or a buffer with no recognised builder
    sink_rows = []
    for f in funcs:
        for s in f.sinks:
            key, _ = buffer_key(s.arg)
            entry = {"file": os.path.basename(f.file), "line": s.line, "function": f.name, "kind": s.kind,
                     "arg": expr_text(s.arg), "builders": 0, "status": "ok"}
            if key and key in f.param_by_name:
                srcs = sources_of_name(ctx, f, key, key, s.line, 0, set(), None)
                entry["builders"] = 0
                entry["status"] = "parameter"
                st, notes = status_from_sources(srcs, "whole-sql")
                fake = Write(f, s.call, key, "copy", False, None, [s.arg], s.line)
                fake.reach = "sink"
                row = an.make_row(f, fake, 0, expr_text(s.arg), "sql-param", "whole-sql", srcs, st, notes)
                row.notes = row.notes + ["SQL text is a parameter: caller-built"]
                if any(k == "helper-param" for k, _ in srcs):
                    row.fail, row.reason = True, "SQL parameter with no callers"
                    row.notes.append("no callers: fails until the function is removed")
                else:
                    # the callers' writes are sites of their own (the call is a sink there)
                    row.derived, row.fail, row.reason = True, False, None
                k = (row.file, row.line, row.call_i0, "sinkparam")
                an.rows[k] = row
                an.sites[(f.file, s.line, "sink")] = {"file": row.file, "path": f.file, "line": s.line, "end_line": s.line,
                                                      "function": f.name, "export": row.export, "dest": key,
                                                      "writer": s.kind, "reach": "sink", "format": None,
                                                      "rows": [k], "notes": ["sink of a parameter"]}
            elif key:
                n = len([w for w in f.writes.get(key, []) if w.kind != "unknown-call"])
                entry["builders"] = n
                if n == 0:
                    entry["status"] = "NO-BUILDER"
            else:
                entry["status"] = "non-buffer expression"
                lit = literal_value(s.arg, macros_by_file[f.file])
                if lit is None:
                    entry["status"] = "NO-BUILDER"
            sink_rows.append(entry)
    add_ignored_result_rows(an, funcs)
    return ctx, an, markers, sink_rows, sink_funcs


def add_ignored_result_rows(an, funcs):
    """A bounded writer (CHECKED_RESULT) whose boolean result is dropped: the call must sit in a
    condition, an assignment, a return or an argument. '(void)Call(...);' is still dropped."""
    for f in funcs:
        toks = f.body
        for c in f.calls:
            if c.recv is not None or c.name not in CHECKED_RESULT:
                continue
            prev = toks[c.i0 - 1].text if c.i0 > 0 else "{"
            nxt = toks[c.i1 + 1].text if c.i1 + 1 < len(toks) else ";"
            if nxt != ";" or prev not in (";", "{", "}", ")", "else", ":", "do"):
                continue
            dest = expr_text(c.args[0]) if c.args else "?"
            w = Write(f, c, dest, "result", False, None, [], c.line)
            w.reach = "sink"
            row = an.make_row(f, w, -2, "%s(%s, ...)" % (c.name, dest), "result", "n/a",
                              [("constant", "bool result")], "UNPROTECTED", ["return value not checked"])
            row.ignored_result = True
            row.fail = row_fails(row)
            k = (row.file, row.line, c.i0, "result")
            an.rows[k] = row
            sid = (f.file, c.line, c.i0)
            if sid in an.sites:
                an.sites[sid]["rows"].append(k)
            else:
                an.sites[sid] = {"file": row.file, "path": f.file, "line": c.line, "end_line": c.end_line,
                                 "function": f.name, "export": row.export, "dest": dest, "writer": c.name,
                                 "reach": "sink", "format": None, "rows": [k], "notes": ["result ignored"],
                                 "parents": set(), "inherited": set()}


def _norm_expr(s):
    return re.sub(r"\s+", "", s or "")


def apply_accept_list(an, accept):
    """Mark rows matched by ACCEPT entries. Returns a list of errors (bad or stale entries)."""
    errors = []
    analysed = set(r.file.lower() for r in an.rows.values()) | set(s["file"].lower() for s in an.sites.values())
    analysed |= set(os.path.basename(p).lower() for p in getattr(an, "paths", []))
    for i, e in enumerate(accept):
        missing = [k for k in ("file", "function", "arg", "reason") if not str(e.get(k, "")).strip()]
        if missing:
            errors.append("accept-list entry %d lacks %s" % (i, ", ".join(missing)))
            continue
        if e["file"].lower() not in analysed:
            continue    # that file was not analysed in this run (e.g. --paths on other files)
        hits = 0
        for r in an.rows.values():
            if r.derived or not r.fail or r.file.lower() != e["file"].lower() or r.function != e["function"] or \
                    _norm_expr(r.arg) != _norm_expr(e["arg"]):
                continue
            hits += 1
            r.accepted, r.accept_reason = True, e["reason"]
            r.fail, r.reason = False, None
        if hits == 0:
            errors.append("accept-list entry %d (%s %s %s) matches no row: remove it" % (
                i, e["file"], e["function"], e["arg"]))
    return errors


def associate_markers(an, markers, funcs):
    """Rule: a marker belongs to the function that contains it, or to the next function when it sits
    in a header comment. In that function it covers the SQL sites from the marker line up to the
    first sink call after the last site it covers, i.e. the sites of the next query (all branches of
    an if/else before the sink). A site is covered when such a marker exists."""
    site_list = sorted([s for s in an.sites.values() if s["top"]], key=lambda s: (s["path"], s["line"]))
    by_func = defaultdict(list)
    for s in site_list:
        by_func[(s["path"], s["function"])].append(s)
    sinks_by_func = defaultdict(list)
    func_ranges = defaultdict(list)
    for f in funcs:
        func_ranges[f.file].append(f)
        for sk in f.sinks:
            sinks_by_func[(f.file, f.name)].append(sk.line)
    marker_hits = []
    covered = set()
    loose = set()
    for path, lines in markers.items():
        fs = sorted(func_ranges.get(path, []), key=lambda f: f.start_line)
        for mi, ml in enumerate(lines):
            owner = None
            for f in fs:
                if f.start_line <= ml <= f.end_line:
                    owner = f
                    break
            if owner is None:
                for f in fs:
                    if f.start_line > ml:
                        owner = f
                        break
            hit = []
            if owner is not None:
                fsites = by_func.get((path, owner.name), [])
                if ml < owner.start_line:
                    hit = list(fsites)          # header comment: the whole function
                else:
                    sinks_after = sorted(x for x in sinks_by_func.get((path, owner.name), []) if x >= ml)
                    limit = sinks_after[0] if sinks_after else owner.end_line
                    hit = [s for s in fsites if ml <= s["line"] <= limit]
                # loose rule: up to the next marker in the same function, or the function end
                nxt = [x for x in lines[mi + 1:] if x <= owner.end_line]
                lim2 = nxt[0] if nxt else owner.end_line
                for s in fsites:
                    if (ml < owner.start_line or ml <= s["line"]) and s["line"] < lim2:
                        loose.add((s["path"], s["line"], s["dest"]))
            for s in hit:
                covered.add((s["path"], s["line"], s["dest"]))
            marker_hits.append({"file": os.path.basename(path), "line": ml,
                                "function": owner.name if owner else "-",
                                "sites": ["%s:%d" % (s["file"], s["line"]) for s in hit]})
    return marker_hits, covered, loose


def build_report(root, ctx, an, markers, sink_rows, sink_funcs, only=None):
    accept_errors = apply_accept_list(an, ACCEPT)
    # site failure (for the marker cross-check: failing rows with a source an attacker can reach,
    # i.e. export parameter, recordset or unknown), propagated from fragment writes to the sites
    # that embed them
    for sid, s in an.sites.items():
        s["top"] = not s.get("parents")
        s["fail"] = any(an.rows[k].fail and an.rows[k].risky for k in s["rows"] if k in an.rows)
        s["fail_any"] = s["fail"]
    for sid, s in an.sites.items():
        if s["fail"]:
            stack, seen = list(s.get("parents", ())), set()
            while stack:
                p = stack.pop()
                if p in seen or p not in an.sites:
                    continue
                seen.add(p)
                an.sites[p]["fail_any"] = True
                stack.extend(an.sites[p].get("parents", ()))
    rows = [r for r in an.rows.values() if only is None or r.file.lower() == only.lower()]
    sites = [s for s in an.sites.values() if only is None or s["file"].lower() == only.lower()]
    marker_hits, covered, loose = associate_markers(an, markers, ctx.funcs)
    if only:
        marker_hits = [m for m in marker_hits if m["file"].lower() == only.lower()]
    risky_sites, unmarked_regions = [], []
    for s in sites:
        s["covered_by_marker"] = (s["path"], s["line"], s["dest"]) in covered
        s["in_marked_region"] = (s["path"], s["line"], s["dest"]) in loose
        if s["top"] and s["fail_any"] and not s["covered_by_marker"]:
            risky_sites.append(s)
            if not s["in_marked_region"]:
                unmarked_regions.append(s)
    # writer accounting
    acct = Counter()
    for f in ctx.funcs:
        if only and os.path.basename(f.file).lower() != only.lower():
            continue
        for ws in f.writes.values():
            for w in ws:
                if w.kind in ("producer", "unknown-call", "protect"):
                    continue
                acct["sql" if w.reach in ("sink", "fragment") else ("keywords-only" if w.reach else "non-sql")] += 1
    # executor callers
    executors = []
    for name, idx in sorted(sink_funcs.items()):
        callers = []
        for f in ctx.funcs:
            for c in f.calls:
                if c.name == name and c.recv is None:
                    callers.append("%s:%d %s" % (os.path.basename(f.file), c.line, f.name))
        executors.append({"executor": name, "sql_arg": idx, "callers": callers})
    leaf_rows = [r for r in rows if not r.derived]
    second_order = [r for r in leaf_rows if "recordset" in r.source_kinds]
    # exports called from inside the DLL: does a recordset value reach an export parameter
    # that ends up in SQL?
    internal = []
    funcs_by_name = {f.name: f for f in ctx.funcs}
    used_params = defaultdict(set)
    for r in leaf_rows:
        if "export-param" in r.source_kinds and r.status != "safe-int":
            for d in r.source_detail:
                if d.startswith("export-param: "):
                    used_params[r.function].add(re.split(r"[-.\[ ]", d[len("export-param: "):])[0])
    for fname, pnames in used_params.items():
        f = funcs_by_name.get(fname)
        if f is None:
            continue
        for g in ctx.funcs:
            for c in g.calls:
                if c.name != fname or c.recv is not None:
                    continue
                for pn in sorted(pnames):
                    p = f.param_by_name.get(pn)
                    if p is None or p.index >= len(c.args):
                        continue
                    srcs = sources_of_expr(ctx, g, c.args[p.index], c.line)
                    kinds = sorted(set(k for k, _ in srcs))
                    entry = {"at": "%s:%d" % (os.path.basename(g.file), c.line), "caller": g.name, "export": fname,
                             "param": pn, "arg": expr_text(c.args[p.index]), "source_kinds": kinds,
                             "detail": sorted(set("%s: %s" % (k, d) for k, d in srcs))[:4]}
                    internal.append(entry)
    internal_second_order = [e for e in internal if "recordset" in e["source_kinds"]]
    summary = {
        "sites": len(sites),
        "top_level_sites": sum(1 for s in sites if s["top"]),
        "sites_by_reach": dict(Counter(s["reach"] for s in sites)),
        "rows": len(leaf_rows),
        "buffer_reference_rows": len(rows) - len(leaf_rows),
        "unquoted_string_args": sum(1 for r in leaf_rows if "literal" not in r.context.split("|")
                                    and re.fullmatch(r"%[-+ #0-9.]*[sS]|copy|cat", r.conversion)),
        "unquoted_percent_s_incl_buffer_refs": sum(1 for r in rows if "literal" not in r.context.split("|")
                                                   and re.fullmatch(r"%[-+ #0-9.]*[sS]", r.conversion)),
        "by_context": dict(Counter(r.context for r in leaf_rows)),
        "by_source": dict(Counter(r.source for r in leaf_rows)),
        "by_status": dict(Counter(r.status for r in leaf_rows)),
        "unprotected_by_source": dict(Counter(r.source for r in leaf_rows if r.status == "UNPROTECTED")),
        "failing_rows": sum(1 for r in leaf_rows if r.fail),
        "failing_by_reason": dict(Counter(r.reason for r in leaf_rows if r.fail)),
        "failing_by_source": dict(Counter(r.source for r in leaf_rows if r.fail)),
        "accepted_rows": sum(1 for r in leaf_rows if r.accepted),
        "accept_list_errors": accept_errors,
        "writer_calls": dict(acct),
        "markers": sum(len(v) for k, v in markers.items() if not only or os.path.basename(k).lower() == only.lower()),
        "markers_without_site": [("%s:%d" % (m["file"], m["line"])) for m in marker_hits if not m["sites"]],
        "failing_sites_without_marker": ["%s:%d" % (s["file"], s["line"]) for s in risky_sites],
        "failing_sites_outside_any_marked_region": ["%s:%d" % (s["file"], s["line"]) for s in unmarked_regions],
        "sinks": len(sink_rows),
        "sinks_without_builder": ["%s:%d" % (s["file"], s["line"]) for s in sink_rows if s["status"] == "NO-BUILDER"],
    }
    per_file = OrderedDict()
    for r in rows:
        if r.derived:
            per_file.setdefault(r.file, Counter())["buffer_refs"] += 1
            continue
        d = per_file.setdefault(r.file, Counter())
        d["rows"] += 1
        d[r.status] += 1
        if r.fail:
            d["failing"] += 1
    for s in sites:
        per_file.setdefault(s["file"], Counter())["sites"] += 1
    return {
        "summary": summary,
        "per_file": {k: dict(v) for k, v in per_file.items()},
        "rows": [r.as_dict() for r in rows],
        "accepted": [{"at": "%s:%d" % (r.file, r.line), "function": r.function, "arg": r.arg,
                      "context": r.context, "reason": r.accept_reason} for r in leaf_rows if r.accepted],
        "sites": [dict({k: v for k, v in s.items() if k not in ("rows", "parents", "inherited", "path")},
                       rows=len(s["rows"]),
                       embedded_in=sorted("%s:%d" % (os.path.basename(p[0]), p[1]) for p in s.get("parents", ())))
                  for s in sites],
        "ambiguous_opens": [a for f in ctx.funcs for a in f.ambiguous
                            if not only or a["file"].lower() == only.lower()],
        "markers": marker_hits,
        "executors": executors,
        "sinks": sink_rows,
        "second_order": [{"at": "%s:%d" % (r.file, r.line), "function": r.function, "arg": r.arg,
                          "detail": [d for d in r.source_detail if d.startswith("recordset")]} for r in second_order],
        "internal_export_calls": internal,
        "internal_second_order": internal_second_order,
        "config": {"protect": PROTECT, "accept": ACCEPT, "checked_result": sorted(CHECKED_RESULT), "producers": {k: v.get("sources") or ("from args %s" % v.get("from_args"))
                                                     for k, v in PRODUCERS.items()},
                   "writers": sorted(WRITERS) + sorted(METHOD_WRITERS), "sink_funcs": sink_funcs},
    }


def render_text(rep):
    out = []
    s = rep["summary"]
    out.append("SQL inventory (phase 009, Step 1). Generated by tools/sql-inventory/sql_inventory.py")
    out.append("")
    out.append("Columns: file:line | function | export | arg | conversion | context | source | status | notes")
    out.append("Sources: export-param, recordset, config, constant, computed, int-only, helper-param, protected,")
    out.append("unknown. Policy (source-independent): every string argument needs the helper of its context")
    out.append("(SqlLit literal, SqlIdent identifier, SqlInt numeric). Exempt: constants, the Get*Table sets,")
    out.append("integer conversions of integer values, and pieces verified to be built only from integer")
    out.append("conversions and constants (computed-int-only). SqlFormat/SafeCopy results must be used.")
    out.append("Rows marked '!' fail (reason in the last column); 'A' rows are accepted by the ACCEPT list.")
    out.append("Rows marked '~' are buffer references: the buffer's own writes are listed as separate rows")
    out.append("(the leaves); totals and the exit code count leaves only.")
    out.append("GetGameUserTable/GetPersonalMemberTable/GetChannelTable outputs are classified constant "
               "(fixed table set), see PRODUCERS in the script.")
    out.append("")
    cur = None
    for r in rep["rows"]:
        if r["file"] != cur:
            cur = r["file"]
            out.append("== %s" % cur)
        src = r["source"]
        det = "; ".join(r["source_detail"][:3])
        notes = "; ".join(r["notes"])
        if r["fail"]:
            notes = ("FAIL: %s" % r["reason"]) + ("; " + notes if notes else "")
        out.append("%s %s:%d | %s | %s | %s | %s | %s | %s [%s] | %s%s" % (
            "!" if r["fail"] else ("A" if r["accepted"] else ("~" if r["derived"] else " ")), r["file"], r["line"],
            r["function"], r["export"], r["arg"],
            r["conversion"], r["context"], src, det, r["status"], (" | " + notes) if notes else ""))
    out.append("")
    out.append("Per file:")
    for f, d in rep["per_file"].items():
        out.append("  %-14s sites %3d  rows %4d  buffer refs %3d  UNPROTECTED %4d  failing %4d" % (
            f, d.get("sites", 0), d.get("rows", 0), d.get("buffer_refs", 0), d.get("UNPROTECTED", 0),
            d.get("failing", 0)))
    out.append("")
    out.append("Totals:")
    for k in ("sites", "top_level_sites", "sites_by_reach", "rows", "buffer_reference_rows", "unquoted_string_args",
              "unquoted_percent_s_incl_buffer_refs", "by_context", "by_source", "by_status", "unprotected_by_source",
              "failing_rows", "failing_by_reason", "failing_by_source", "accepted_rows", "writer_calls",
              "markers", "sinks"):
        out.append("  %s: %s" % (k, s[k]))
    out.append("  accept_list_errors (%d): %s" % (len(s["accept_list_errors"]), "; ".join(s["accept_list_errors"])))
    out.append("  sinks_without_builder (%d): %s" % (len(s["sinks_without_builder"]), ", ".join(s["sinks_without_builder"])))
    out.append("  markers_without_site (%d): %s" % (len(s["markers_without_site"]), ", ".join(s["markers_without_site"])))
    out.append("  failing_sites_without_marker (%d): %s" % (len(s["failing_sites_without_marker"]),
                                                          ", ".join(s["failing_sites_without_marker"])))
    out.append("  failing_sites_outside_any_marked_region (%d): %s" % (
        len(s["failing_sites_outside_any_marked_region"]), ", ".join(s["failing_sites_outside_any_marked_region"])))
    out.append("")
    out.append("Accepted rows (ACCEPT list, not failing): %d" % len(rep["accepted"]))
    for a in rep["accepted"]:
        out.append("  %s %s %s (%s): %s" % (a["at"], a["function"], a["arg"], a["context"], a["reason"]))
    out.append("")
    out.append("Marker cross-check counts only failing rows whose source an attacker can reach (export")
    out.append("parameter, recordset, unknown).")
    out.append("Marker rule: a // SQLI: marker belongs to the function containing it (or the next one when it")
    out.append("sits in a header comment, which then covers all sites of that function). Strict rule: it")
    out.append("covers the top-level sites from the marker line up to the first sink after the marker (all")
    out.append("branches of an if/else before that sink). Loose rule: up to the next marker in the function or")
    out.append("the function end. A failing site is listed 'without marker' under the strict rule and")
    out.append("'outside any marked region' under the loose rule. Fragment writes are judged through the")
    out.append("top-level site that embeds them.")
    out.append("")
    out.append("Executors (functions taking SQL text as a parameter):")
    for e in rep["executors"]:
        out.append("  %s (arg %d): %d caller(s) %s" % (e["executor"], e["sql_arg"], len(e["callers"]),
                                                       ", ".join(e["callers"]) or "(none: dead code)"))
    out.append("")
    out.append("Open() calls that do not look like ADO (not treated as SQL sinks): %d" % len(rep["ambiguous_opens"]))
    for a in rep["ambiguous_opens"]:
        out.append("  %s:%d %s %s" % (a["file"], a["line"], a["function"], a["call"]))
    out.append("")
    out.append("Second-order (recordset values reused in a query): %d" % len(rep["second_order"]))
    for x in rep["second_order"]:
        out.append("  %s %s %s %s" % (x["at"], x["function"], x["arg"], "; ".join(x["detail"])))
    out.append("")
    out.append("Exports called from inside the DLLs with a string argument that reaches SQL unprotected: %d"
               % len(rep["internal_export_calls"]) + " (all listed in inventory.json, internal_export_calls)")
    out.append("Of these, recordset values (second-order through an internal call): %d"
               % len(rep["internal_second_order"]))
    for e in rep["internal_second_order"]:
        out.append("  %s %s -> %s(%s = %s): %s" % (e["at"], e["caller"], e["export"], e["param"], e["arg"],
                                                  "; ".join(d for d in e["detail"] if d.startswith("recordset"))))
    out.append("")
    out.append("Known limits: flow-insensitive per function (every write before the use, all branches);")
    out.append("values passed between exports through World.exe are not linked (an out-parameter filled from a")
    out.append("recordset and sent back by the game server shows up only as an export parameter);")
    out.append("helper parameters are resolved through in-tree callers only; macros other than string")
    out.append("literal #defines are not expanded.")
    return "\n".join(out) + "\n"


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")))
    ap.add_argument("--file", help="report only this .cpp (all files are still parsed for callers)")
    ap.add_argument("--json", action="store_true", help="print the JSON report to stdout")
    ap.add_argument("--out", help="output directory (default build/sql-inventory under root)")
    ap.add_argument("--paths", nargs="*", help="analyse these files instead of the default tree")
    ap.add_argument("--no-write", action="store_true", help="do not write report files")
    args = ap.parse_args(argv)
    paths = args.paths or find_files(args.root)
    if not paths:
        print("no source files found under %s" % args.root, file=sys.stderr)
        return 2
    try:
        ctx, an, markers, sink_rows, sink_funcs = analyse(paths)
    except ParseError as e:
        print("parse error: %s" % e, file=sys.stderr)
        return 2
    rep = build_report(args.root, ctx, an, markers, sink_rows, sink_funcs, args.file)
    if args.file and not any(os.path.basename(p).lower() == args.file.lower() for p in paths):
        print("file %s not among the analysed sources" % args.file, file=sys.stderr)
        return 2
    text = render_text(rep)
    if not args.no_write:
        out = args.out or os.path.join(args.root, "build", "sql-inventory")
        os.makedirs(out, exist_ok=True)
        suffix = "" if not args.file else "-" + os.path.splitext(args.file)[0]
        with open(os.path.join(out, "inventory%s.txt" % suffix), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        with open(os.path.join(out, "inventory%s.json" % suffix), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(rep, fh, indent=1, ensure_ascii=False)
    s = rep["summary"]
    if args.json:
        json.dump(rep, sys.stdout, indent=1, ensure_ascii=False)
        sys.stdout.write("\n")
    else:
        print("sites %d, rows %d, failing rows %d, markers %d (without site %d), failing sites without marker %d, "
              "sinks without builder %d" % (s["sites"], s["rows"], s["failing_rows"], s["markers"],
                                            len(s["markers_without_site"]), len(s["failing_sites_without_marker"]),
                                            len(s["sinks_without_builder"])))
        print("by status: %s" % s["by_status"])
        print("UNPROTECTED by source: %s" % s["unprotected_by_source"])
        print("failing by reason: %s" % s["failing_by_reason"])
        print("accepted rows: %d" % s["accepted_rows"])
    if s["accept_list_errors"]:
        for e in s["accept_list_errors"]:
            print("accept-list error: %s" % e, file=sys.stderr)
        return 2
    fail = s["failing_rows"] > 0 or bool(s["sinks_without_builder"])
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())
