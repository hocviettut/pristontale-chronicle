// dll_runner.cpp - loads ONE Database.dll / Clan.dll (original or rebuilt) and calls its exports
// on the cases of a JSON file, recording return values, buffers and log lines (phase 006-01).
// Build: bash tools/compare-dll/runner/build.sh. Driven by tools/compare-dll/run.sh.
//
// Usage:
//   dll-runner run <original|rebuilt> <dll path> <cases.json> <out.json> --secret <file>
//              [--tag <A|B>] [--guid-map <file>] [--server <name>] [--no-markers]
//              [--dll-filter <Database|Clan>] [--http-stub <ports file of http_stub.py>]
//       --tag is required with markers; markers read "cmpdll:<tag>-<side>:<case id>:begin|end".
//       The whole cases file is validated first: at least one case, "dll" exactly Database or
//       Clan, unique ids. A failed marker query aborts the run (exit 3).
//   dll-runner patch-check <original dll path> [--corrupt-format-test]
//       Loads an original, writes dummy config values, patches in memory, verifies, makes no
//       connection. --corrupt-format-test flips one in-memory byte first: must refuse (exit 3).
//   dll-runner hmac-test <key> <text>
//       Prints HMAC-SHA256 in hex (test vector check of the GUID map against instance.py).
//
// Safety rules implemented here (see 006-01-PLAN.md):
// - The only accepted SQL target is localhost\SQLEXPRESS2019 (kTarget). Anything else is refused
//   before a DLL is loaded. With markers on, the runner also asks the connected server for its
//   instance name and refuses unless it is SQLEXPRESS2019.
// - The DLL is copied into a fresh temp folder; the source file is never written.
// - Original DLL: every config set (server, login, password, database name) is overwritten and
//   read back BEFORE the connection format string is patched, because the built-in defaults point
//   at 127.0.0.1 (the default instance) with the built-in admin login. Old values of password
//   variables are never read. The format string patch is in memory only, after checking the exact
//   97 old bytes.
// - Rebuilt DLL: database.conf (holds the comparison password) is written next to the temp copy
//   and deleted right after LoadLibrary (both DLLs read it only in DllMain) and on every exit path.
// - Output never contains the comparison password; GUID-shaped text (session GUIDs, s_guid) is
//   replaced by a numbered token <GUID#n:SHAPE> in buffers and log lines before anything is
//   written (see GuidToken). The nil GUID and GUIDs from the cases file are kept verbatim.
//
// Added in phase 006-02 (Step 1):
// - Network interception (no outbound traffic): every WinInet / Winsock / urlmon import of the
//   modules loaded from the temp folder (normal and delay-load IAT, plus their GetProcAddress) is
//   patched before any export runs. InternetConnectA goes to 127.0.0.1 and a loopback stub port
//   only when the case asks for the stub ("http"), else it fails closed (ERROR_INTERNET_CANNOT_
//   CONNECT) without calling WinInet. InternetOpenA is forced to INTERNET_OPEN_TYPE_DIRECT. The
//   patched slots are read back after every case. See NetHooks below.
//   dll-runner hook-test <original|rebuilt> <dll path>: installs the hooks and calls the patched
//   slots directly (no export), expecting refusals.
// - Config parity: the original's config ints are checked against their .data defaults, written
//   (cases-file "config" may override CountryCheck / PCCheck) and read back; the rebuilt gets the
//   same values through database.conf, checked in its load log.
// - Per case: "timeout" (watchdog, default 60 s), "stdout" capture, "expect_rows" row counts on
//   the marker connection, view "ptr" (+ IUnknown::Release), buf preset "SYSTEMTIME".
// - Every IP-like string in the case arguments must be in 127.0.0.0/8 or the documentation nets
//   192.0.2.0/24, 198.51.100.0/24, 203.0.113.0/24 (same rule as instance.py validate_cases).
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <wininet.h>
#include <tlhelp32.h>
#include <unknwn.h>
#include <bcrypt.h>
#include <dbghelp.h>
#pragma comment(lib, "dbghelp.lib")
#include <sql.h>
#include <sqlext.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <ctype.h>
#include <string>
#include <vector>
#include <map>
#include <memory>

static const char *kTarget = "localhost\\SQLEXPRESS2019";
static const char *kTargetInstance = "SQLEXPRESS2019";
static const char *kLogin = "zeropt_compare";
static const DWORD kImageBase = 0x10000000;

// ===========================================================================
// Minimal JSON (parse cases, write results)
// ===========================================================================
struct JVal
{
    enum Kind { Null, Bool, Num, Str, Arr, Obj } kind = Null;
    bool b = false;
    double n = 0;
    std::string s;
    std::vector<JVal> a;
    std::vector<std::pair<std::string, JVal>> o;

    const JVal *get(const char *key) const
    {
        if (kind != Obj)
            return nullptr;
        for (auto &kv : o)
            if (kv.first == key)
                return &kv.second;
        return nullptr;
    }
    std::string str(const char *key, const char *def = "") const
    {
        const JVal *v = get(key);
        return (v && v->kind == Str) ? v->s : std::string(def);
    }
    long long num(const char *key, long long def = 0) const
    {
        const JVal *v = get(key);
        return (v && v->kind == Num) ? (long long)v->n : def;
    }
};

struct JParser
{
    const char *p;
    const char *end;
    std::string err;

    void ws()
    {
        while (p < end && (*p == ' ' || *p == '\t' || *p == '\r' || *p == '\n'))
            p++;
    }
    bool fail(const char *m)
    {
        if (err.empty())
            err = m;
        return false;
    }
    bool parseString(std::string &out)
    {
        if (p >= end || *p != '"')
            return fail("expected string");
        p++;
        while (p < end && *p != '"')
        {
            char c = *p++;
            if (c != '\\')
            {
                out += c;
                continue;
            }
            if (p >= end)
                return fail("bad escape");
            char e = *p++;
            switch (e)
            {
            case '"': out += '"'; break;
            case '\\': out += '\\'; break;
            case '/': out += '/'; break;
            case 'b': out += '\b'; break;
            case 'f': out += '\f'; break;
            case 'n': out += '\n'; break;
            case 'r': out += '\r'; break;
            case 't': out += '\t'; break;
            case 'u':
            {
                if (end - p < 4)
                    return fail("bad \\u");
                unsigned v = 0;
                for (int i = 0; i < 4; i++)
                {
                    char h = *p++;
                    v <<= 4;
                    if (h >= '0' && h <= '9') v |= h - '0';
                    else if (h >= 'a' && h <= 'f') v |= h - 'a' + 10;
                    else if (h >= 'A' && h <= 'F') v |= h - 'A' + 10;
                    else return fail("bad \\u digit");
                }
                // Cases use \u00XX for single bytes (Latin-1 mapping, e.g. Shift-JIS bytes).
                if (v > 0xFF)
                    return fail("\\u above 00FF is not supported: write bytes as \\u00XX");
                out += (char)v;
                break;
            }
            default:
                return fail("bad escape");
            }
        }
        if (p >= end)
            return fail("unterminated string");
        p++;
        return true;
    }
    bool parse(JVal &v)
    {
        ws();
        if (p >= end)
            return fail("unexpected end");
        char c = *p;
        if (c == '{')
        {
            v.kind = JVal::Obj;
            p++;
            ws();
            if (p < end && *p == '}') { p++; return true; }
            for (;;)
            {
                ws();
                std::string k;
                if (!parseString(k))
                    return false;
                ws();
                if (p >= end || *p != ':')
                    return fail("expected :");
                p++;
                JVal child;
                if (!parse(child))
                    return false;
                v.o.emplace_back(k, std::move(child));
                ws();
                if (p < end && *p == ',') { p++; continue; }
                if (p < end && *p == '}') { p++; return true; }
                return fail("expected , or }");
            }
        }
        if (c == '[')
        {
            v.kind = JVal::Arr;
            p++;
            ws();
            if (p < end && *p == ']') { p++; return true; }
            for (;;)
            {
                JVal child;
                if (!parse(child))
                    return false;
                v.a.push_back(std::move(child));
                ws();
                if (p < end && *p == ',') { p++; continue; }
                if (p < end && *p == ']') { p++; return true; }
                return fail("expected , or ]");
            }
        }
        if (c == '"')
        {
            v.kind = JVal::Str;
            return parseString(v.s);
        }
        if (!strncmp(p, "true", 4)) { v.kind = JVal::Bool; v.b = true; p += 4; return true; }
        if (!strncmp(p, "false", 5)) { v.kind = JVal::Bool; v.b = false; p += 5; return true; }
        if (!strncmp(p, "null", 4)) { v.kind = JVal::Null; p += 4; return true; }
        char *e = nullptr;
        v.n = strtod(p, &e);
        if (e == p)
            return fail("bad value");
        v.kind = JVal::Num;
        p = e;
        return true;
    }
};

static std::string JsonEsc(const std::string &s)
{
    std::string o = "\"";
    for (unsigned char c : s)
    {
        if (c == '"') o += "\\\"";
        else if (c == '\\') o += "\\\\";
        else if (c == '\n') o += "\\n";
        else if (c == '\r') o += "\\r";
        else if (c == '\t') o += "\\t";
        else if (c < 0x20 || c >= 0x7F)
        {
            char b[8];
            sprintf(b, "\\u%04x", c);   // byte value, Latin-1 mapping (keeps the file ASCII)
            o += b;
        }
        else o += (char)c;
    }
    return o + "\"";
}

// ===========================================================================
// Redaction
// ===========================================================================
static std::string g_secret;   // comparison login password (never written anywhere)

static bool IsHex(unsigned char c)
{
    return (c >= '0' && c <= '9') || (c >= 'a' && c <= 'f') || (c >= 'A' && c <= 'F');
}

// Finds GUID-shaped text 8-4-4-4-12 hex digits. Returns ranges [start, start+36).
static std::vector<size_t> FindGuids(const unsigned char *d, size_t n)
{
    static const int groups[5] = { 8, 4, 4, 4, 12 };
    std::vector<size_t> r;
    for (size_t i = 0; i + 36 <= n; i++)
    {
        if (i > 0 && IsHex(d[i - 1]))
            continue;
        size_t k = i;
        bool ok = true;
        for (int g = 0; g < 5 && ok; g++)
        {
            for (int j = 0; j < groups[g]; j++, k++)
                if (!IsHex(d[k])) { ok = false; break; }
            if (ok && g < 4)
            {
                if (d[k] != '-') ok = false;
                k++;
            }
        }
        if (ok && (k >= n || !IsHex(d[k])))
        {
            r.push_back(i);
            i += 35;
        }
    }
    return r;
}

// Shape: per group U (upper-case letters only), L (lower-case only), M (both), N (digits only).
// Keeps the format (e.g. %04X vs %04x) comparable without the value.
static std::string GuidShape(const unsigned char *g)
{
    static const int groups[5] = { 8, 4, 4, 4, 12 };
    std::string t;
    size_t k = 0;
    for (int i = 0; i < 5; i++)
    {
        bool up = false, lo = false;
        for (int j = 0; j < groups[i]; j++, k++)
        {
            if (g[k] >= 'A' && g[k] <= 'F') up = true;
            if (g[k] >= 'a' && g[k] <= 'f') lo = true;
        }
        k++;
        t += up && lo ? 'M' : up ? 'U' : lo ? 'L' : 'N';
    }
    return t;
}

// GUID numbering per run side (review finding 4). Every GUID that is not a known value gets a
// numbered token <GUID#n:SHAPE>: the same value -> the same number, first seen -> next number.
// Identity across processes (Database.json, Clan.json, then sql.json from instance.py) goes through
// the map file (--guid-map): one line per number with HMAC-SHA256(key = comparison password,
// message = lower-case GUID text), lower-case hex. The GUID value itself is never stored.
// Kept verbatim (known, not secret): the nil GUID and every GUID that appears in the cases file.
static const char *kNilGuid = "00000000-0000-0000-0000-000000000000";
static std::vector<std::string> g_guidDigests;    // index + 1 = number
static std::vector<std::string> g_fixtureGuids;   // lower-case
static std::string g_guidMapPath;

static std::string LowerGuid(const unsigned char *g)
{
    std::string s((const char *)g, 36);
    for (char &c : s)
        c = (char)tolower((unsigned char)c);
    return s;
}

static bool KeptGuid(const std::string &lower)
{
    if (lower == kNilGuid)
        return true;
    for (auto &f : g_fixtureGuids)
        if (f == lower)
            return true;
    return false;
}

static std::string HmacSha256Hex(const std::string &key, const std::string &msg)
{
    BCRYPT_ALG_HANDLE alg = nullptr;
    BCRYPT_HASH_HANDLE hh = nullptr;
    unsigned char dig[32];
    bool ok = BCRYPT_SUCCESS(BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, nullptr, BCRYPT_ALG_HANDLE_HMAC_FLAG)) &&
              BCRYPT_SUCCESS(BCryptCreateHash(alg, &hh, nullptr, 0, (PUCHAR)key.data(), (ULONG)key.size(), 0)) &&
              BCRYPT_SUCCESS(BCryptHashData(hh, (PUCHAR)msg.data(), (ULONG)msg.size(), 0)) &&
              BCRYPT_SUCCESS(BCryptFinishHash(hh, dig, sizeof(dig), 0));
    if (hh) BCryptDestroyHash(hh);
    if (alg) BCryptCloseAlgorithmProvider(alg, 0);
    if (!ok)
    {
        fprintf(stderr, "dll-runner: HMAC-SHA256 failed\n");
        ExitProcess(3);
    }
    std::string o;
    char b[4];
    for (unsigned char c : dig) { sprintf(b, "%02x", c); o += b; }
    return o;
}

static void LoadGuidMap()
{
    if (g_guidMapPath.empty())
        return;
    FILE *f = fopen(g_guidMapPath.c_str(), "rb");
    if (!f)
        return;   // first process of the side: empty map
    char line[128];
    while (fgets(line, sizeof(line), f))
    {
        std::string s = line;
        while (!s.empty() && (s.back() == '\n' || s.back() == '\r'))
            s.pop_back();
        if (s.size() != 64)
        {
            fclose(f);
            fprintf(stderr, "dll-runner: bad line in the GUID map file\n");
            ExitProcess(3);
        }
        g_guidDigests.push_back(s);
    }
    fclose(f);
}

static std::string GuidToken(const unsigned char *g)
{
    std::string lower = LowerGuid(g);
    if (KeptGuid(lower))
        return std::string((const char *)g, 36);
    std::string d = HmacSha256Hex(g_secret, lower);
    size_t i = 0;
    while (i < g_guidDigests.size() && g_guidDigests[i] != d)
        i++;
    if (i == g_guidDigests.size())
    {
        g_guidDigests.push_back(d);
        if (!g_guidMapPath.empty())
        {
            FILE *f = fopen(g_guidMapPath.c_str(), "ab");
            if (!f || fprintf(f, "%s\n", d.c_str()) < 0 || fclose(f))
            {
                fprintf(stderr, "dll-runner: cannot append to the GUID map file\n");
                ExitProcess(3);
            }
        }
    }
    char t[32];
    sprintf(t, "<GUID#%u:", (unsigned)(i + 1));
    return t + GuidShape(g) + ">";
}

static std::string RedactText(const std::string &in)
{
    std::string s = in;
    if (!g_secret.empty())
    {
        size_t pos;
        while ((pos = s.find(g_secret)) != std::string::npos)
            s.replace(pos, g_secret.size(), "<SECRET>");
    }
    std::vector<size_t> gs = FindGuids((const unsigned char *)s.data(), s.size());
    std::string out;
    size_t last = 0;
    for (size_t st : gs)
    {
        out.append(s, last, st - last);
        out += GuidToken((const unsigned char *)s.data() + st);
        last = st + 36;
    }
    out.append(s, last, std::string::npos);
    return out;
}

// Hex dump with GUID bytes (other than the kept ones) and secret bytes masked as "**". The GUID
// identity is compared through the numbered token in the text view.
static std::string RedactHex(const unsigned char *d, size_t n)
{
    std::vector<char> mask(n, 0);
    for (size_t st : FindGuids(d, n))
        if (!KeptGuid(LowerGuid(d + st)))
            memset(&mask[st], 1, 36);
    if (!g_secret.empty() && n >= g_secret.size())
        for (size_t i = 0; i + g_secret.size() <= n; i++)
            if (!memcmp(d + i, g_secret.data(), g_secret.size()))
                memset(&mask[i], 1, g_secret.size());
    std::string o;
    char b[4];
    for (size_t i = 0; i < n; i++)
    {
        if (mask[i]) o += "**";
        else { sprintf(b, "%02x", d[i]); o += b; }
    }
    return o;
}

// ===========================================================================
// Files and temp folder
// ===========================================================================
static std::string g_tmpDir;
static std::string g_confPath;   // rebuilt database.conf while it exists

static void DeleteConf()
{
    if (!g_confPath.empty())
    {
        // Overwrite before delete: the file holds the comparison password.
        HANDLE h = CreateFileA(g_confPath.c_str(), GENERIC_WRITE, 0, nullptr, OPEN_EXISTING, 0, nullptr);
        if (h != INVALID_HANDLE_VALUE)
        {
            DWORD sz = GetFileSize(h, nullptr), w = 0;
            std::vector<char> z(sz ? sz : 1, 0);
            WriteFile(h, z.data(), sz, &w, nullptr);
            CloseHandle(h);
        }
        DeleteFileA(g_confPath.c_str());
        g_confPath.clear();
    }
}

static void RemoveTree(const std::string &dir)
{
    WIN32_FIND_DATAA fd;
    HANDLE h = FindFirstFileA((dir + "\\*").c_str(), &fd);
    if (h != INVALID_HANDLE_VALUE)
    {
        do
        {
            std::string n = fd.cFileName;
            if (n == "." || n == "..")
                continue;
            std::string p = dir + "\\" + n;
            if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)
                RemoveTree(p);
            else
            {
                SetFileAttributesA(p.c_str(), FILE_ATTRIBUTE_NORMAL);
                DeleteFileA(p.c_str());
            }
        } while (FindNextFileA(h, &fd));
        FindClose(h);
    }
    RemoveDirectoryA(dir.c_str());
}

static void Cleanup()
{
    DeleteConf();
    // Error exits: remove DLL logs (may hold session GUIDs) and whatever else is not locked.
    if (!g_tmpDir.empty())
    {
        RemoveTree(g_tmpDir + "\\Logs");
        RemoveTree(g_tmpDir);
    }
}

static LONG WINAPI CrashFilter(EXCEPTION_POINTERS *)
{
    DeleteConf();
    return EXCEPTION_CONTINUE_SEARCH;
}

static BOOL WINAPI CtrlHandler(DWORD)
{
    DeleteConf();
    return FALSE;
}

[[noreturn]] static void Die(const char *fmt, ...)
{
    va_list ap;
    va_start(ap, fmt);
    fprintf(stderr, "dll-runner: ");
    vfprintf(stderr, fmt, ap);
    fprintf(stderr, "\n");
    va_end(ap);
    Cleanup();
    exit(3);
}

static std::string DirOf(const std::string &p)
{
    size_t k = p.find_last_of("\\/");
    return k == std::string::npos ? std::string(".") : p.substr(0, k);
}

static std::string BaseName(const std::string &p)
{
    size_t k = p.find_last_of("\\/");
    return k == std::string::npos ? p : p.substr(k + 1);
}

static bool ReadFileAll(const std::string &p, std::string &out)
{
    FILE *f = fopen(p.c_str(), "rb");
    if (!f)
        return false;
    char buf[65536];
    size_t n;
    out.clear();
    while ((n = fread(buf, 1, sizeof(buf), f)) > 0)
        out.append(buf, n);
    fclose(f);
    return true;
}

// A run that dies while its DLL copy is loaded (e.g. the patch refusal of --corrupt-format-test)
// cannot delete that copy. Remove such stale folders of earlier runner processes: only
// cmpdll-<pid>-<tick> folders whose pid no longer runs (a reused pid is simply skipped).
static void SweepStaleTempDirs(const std::string &base)
{
    WIN32_FIND_DATAA fd;
    HANDLE h = FindFirstFileA((base + "cmpdll-*").c_str(), &fd);
    if (h == INVALID_HANDLE_VALUE)
        return;
    do
    {
        unsigned long pid = 0, tick = 0;
        char tail = 0;
        if (!(fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) ||
            sscanf(fd.cFileName, "cmpdll-%lu-%lu%c", &pid, &tick, &tail) != 2)
            continue;
        HANDLE p = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, pid);
        bool alive;
        if (p)
        {
            DWORD code = 0;
            alive = !GetExitCodeProcess(p, &code) || code == STILL_ACTIVE;
            CloseHandle(p);
        }
        else
            alive = GetLastError() != ERROR_INVALID_PARAMETER;   // ERROR_INVALID_PARAMETER: no such pid
        if (!alive)
            RemoveTree(base + fd.cFileName);
    } while (FindNextFileA(h, &fd));
    FindClose(h);
}

static void MakeTempDir()
{
    char base[MAX_PATH];
    GetTempPathA(MAX_PATH, base);
    SweepStaleTempDirs(base);
    char name[MAX_PATH];
    sprintf(name, "%scmpdll-%lu-%lu", base, GetCurrentProcessId(), GetTickCount());
    if (!CreateDirectoryA(name, nullptr))
        Die("cannot create temp folder %s", name);
    g_tmpDir = name;
}

static void CopyInto(const std::string &src, const std::string &dstName)
{
    std::string dst = g_tmpDir + "\\" + dstName;
    if (!CopyFileA(src.c_str(), dst.c_str(), TRUE))
        Die("cannot copy %s (error %lu)", src.c_str(), GetLastError());
    SetFileAttributesA(dst.c_str(), FILE_ATTRIBUTE_NORMAL);
}

static bool SameIgnoreCase(const std::string &a, const char *b)
{
    return _stricmp(a.c_str(), b) == 0;
}

// ===========================================================================
// IP allow-list for case arguments (006-02, item 3). The backdoor (K005) keys on one fixed IP:
// only loopback and the documentation networks are accepted, so it can never be supplied.
// ===========================================================================
static bool IpAllowed(int a, int b, int c)
{
    return a == 127 || (a == 192 && b == 0 && c == 2) || (a == 198 && b == 51 && c == 100) ||
           (a == 203 && b == 0 && c == 113);
}

// Returns the first IP-like token (four dot-separated digit groups) outside the allow-list, or "".
static std::string FirstBadIp(const std::string &s)
{
    for (size_t i = 0; i < s.size(); i++)
    {
        // Same rule as instance.py IP_RX: (?<!\d)(\d+)\.(\d+)\.(\d+)\.(\d+)(?!\d)
        if (!isdigit((unsigned char)s[i]) || (i > 0 && isdigit((unsigned char)s[i - 1])))
            continue;
        long v[4];
        size_t k = i;
        int n = 0;
        bool ok = true;
        for (; n < 4; n++)
        {
            size_t st = k;
            long x = 0;
            while (k < s.size() && isdigit((unsigned char)s[k]) && k - st < 9)
                x = x * 10 + (s[k++] - '0');
            if (k == st) { ok = false; break; }
            v[n] = x;
            if (n < 3)
            {
                if (k >= s.size() || s[k] != '.') { ok = false; break; }
                k++;
            }
        }
        if (!ok || n != 4 || (k < s.size() && isdigit((unsigned char)s[k])))
            continue;
        // Leading zeros ("010") are refused like an invalid octet (Python's ipaddress does too).
        bool lead0 = false;
        for (size_t q = i; q < k; q++)
            if (s[q] == '0' && (q == i || s[q - 1] == '.') && q + 1 < k && isdigit((unsigned char)s[q + 1]))
                lead0 = true;
        bool valid = !lead0 && v[0] <= 255 && v[1] <= 255 && v[2] <= 255 && v[3] <= 255;
        if (!valid || !IpAllowed((int)v[0], (int)v[1], (int)v[2]))
            return s.substr(i, k - i);
        i = k;
    }
    return "";
}

static void CheckIpsIn(const JVal &v, const std::string &caseId)
{
    if (v.kind == JVal::Str)
    {
        std::string bad = FirstBadIp(v.s);
        if (!bad.empty())
            Die("case '%s': IP-like value outside the allow-list (127.0.0.0/8, 192.0.2.0/24, 198.51.100.0/24, "
                "203.0.113.0/24) in an argument: refused", caseId.c_str());
    }
    for (auto &x : v.a)
        CheckIpsIn(x, caseId);
    for (auto &kv : v.o)
        CheckIpsIn(kv.second, caseId);
}

// ===========================================================================
// Network interception (006-02, item 1)
// ===========================================================================
// Only modules loaded from the runner's temp folder are patched (the DLL under test, and for an
// original also its msvcr70.dll / mfc70.dll). Facts this relies on (006-02 SUMMARY, Step 1):
// - rebuilt Database.dll imports WININET directly (normal IAT);
// - the original Database.dll has no WININET import: it uses MFC70 classes, and mfc70.dll
//   DELAY-loads WININET (39 functions), WSOCK32 (23, by ordinal) and urlmon (4).
// Every import of a network DLL is classified: HOOK (recorded, rewritten or refused), REFUSE
// (always fails, never calls the real API) or SAFE (only works on a handle that a hooked
// function returned, or is local). Anything else is a tool error before any export runs. WinInet
// delay slots are all pre-filled (hook, refusal or real address), so mfc70's delay-load helper
// is never needed for WinInet; GetProcAddress of every temp module is hooked as well.
static int g_casePort = 0;            // stub port of the current case; 0 = fail closed
static std::string g_caseHttpMode;    // "200" / "500" / "refused" / "" (none)
static std::vector<std::string> g_netCalls;   // JSON objects recorded during the current case
static int g_stubPort200 = 0, g_stubPort500 = 0, g_stubPortRefused = 0;
static std::string g_stubLog;
static ULONGLONG g_stubLogOff = 0;
static std::vector<std::string> g_netAudit;

struct RealNet
{
    HMODULE wininet = nullptr;
    HINTERNET (WINAPI *InternetOpenA)(LPCSTR, DWORD, LPCSTR, LPCSTR, DWORD) = nullptr;
    HINTERNET (WINAPI *InternetConnectA)(HINTERNET, LPCSTR, INTERNET_PORT, LPCSTR, LPCSTR, DWORD, DWORD, DWORD_PTR) = nullptr;
    HINTERNET (WINAPI *HttpOpenRequestA)(HINTERNET, LPCSTR, LPCSTR, LPCSTR, LPCSTR, LPCSTR *, DWORD, DWORD_PTR) = nullptr;
    BOOL (WINAPI *HttpSendRequestA)(HINTERNET, LPCSTR, DWORD, LPVOID, DWORD) = nullptr;
    BOOL (WINAPI *HttpAddRequestHeadersA)(HINTERNET, LPCSTR, DWORD, DWORD) = nullptr;
    BOOL (WINAPI *InternetSetOptionA)(HINTERNET, DWORD, LPVOID, DWORD) = nullptr;
    BOOL (WINAPI *InternetSetOptionExA)(HINTERNET, DWORD, LPVOID, DWORD, DWORD) = nullptr;
    BOOL (WINAPI *InternetCloseHandle)(HINTERNET) = nullptr;
    FARPROC (WINAPI *GetProcAddress)(HMODULE, LPCSTR) = nullptr;
} g_real;

static std::string JStr(const char *s)
{
    return s ? JsonEsc(RedactText(s)) : std::string("null");
}

static std::string JStrN(const char *s, DWORD len)
{
    if (!s)
        return "null";
    if (len == (DWORD)-1 || len == 0)
        return JsonEsc(RedactText(s));
    return JsonEsc(RedactText(std::string(s, len)));
}

static std::string Hex32(DWORD v)
{
    char b[16];
    sprintf(b, "\"0x%08lX\"", v);
    return b;
}

static std::string StubToken()
{
    return "127.0.0.1:<stub-" + g_caseHttpMode + ">";
}

static void NetRecord(const std::string &fn, const std::string &fields, const std::string &action)
{
    g_netCalls.push_back("{\"fn\": " + JsonEsc(fn) + (fields.empty() ? "" : ", " + fields) + ", \"action\": " +
                         JsonEsc(action) + "}");
}

static HINTERNET Refuse(const char *fn, const std::string &fields, const char *why)
{
    NetRecord(fn, fields, std::string("refused: ") + why);
    SetLastError(ERROR_INTERNET_CANNOT_CONNECT);
    return nullptr;
}

// --- WinInet hooks (ANSI). The W variants are refused: no module here imports them. ---
static HINTERNET WINAPI H_InternetOpenA(LPCSTR agent, DWORD access, LPCSTR proxy, LPCSTR bypass, DWORD flags)
{
    // Both DLLs ask for INTERNET_OPEN_TYPE_PRECONFIG (system proxy): forced to DIRECT so a
    // configured proxy can never carry a request out. Fail-closed cases also get the offline flag.
    DWORD nf = flags | (g_casePort ? 0 : INTERNET_FLAG_OFFLINE);
    NetRecord("InternetOpenA", "\"agent\": " + JStr(agent) + ", \"access\": " + std::to_string(access) +
              ", \"proxy\": " + JStr(proxy) + ", \"bypass\": " + JStr(bypass) + ", \"flags\": " + Hex32(flags),
              g_casePort ? "real call, INTERNET_OPEN_TYPE_DIRECT, no proxy"
                         : "real call, INTERNET_OPEN_TYPE_DIRECT, no proxy, INTERNET_FLAG_OFFLINE (fail-closed case)");
    return g_real.InternetOpenA(agent, INTERNET_OPEN_TYPE_DIRECT, nullptr, nullptr, nf);
}

static HINTERNET WINAPI H_InternetConnectA(HINTERNET h, LPCSTR server, INTERNET_PORT port, LPCSTR user, LPCSTR pass,
                                           DWORD service, DWORD flags, DWORD_PTR ctx)
{
    std::string f = "\"host\": " + JStr(server) + ", \"port\": " + std::to_string(port) + ", \"user\": " + JStr(user) +
                    ", \"password\": " + (pass ? "\"<set>\"" : "null") + ", \"service\": " + std::to_string(service) +
                    ", \"flags\": " + Hex32(flags);
    if (!g_casePort)
        return Refuse("InternetConnectA", f, g_caseHttpMode.empty() ? "fail-closed (case has no \"http\" mode)"
                                                                     : "fail-closed (no stub port: stub not running)");
    if (service != INTERNET_SERVICE_HTTP)
        return Refuse("InternetConnectA", f, "service is not HTTP");
    NetRecord("InternetConnectA", f, "rewritten to " + StubToken());
    return g_real.InternetConnectA(h, "127.0.0.1", (INTERNET_PORT)g_casePort, user, pass, service, flags, ctx);
}

static HINTERNET WINAPI H_HttpOpenRequestA(HINTERNET h, LPCSTR verb, LPCSTR obj, LPCSTR ver, LPCSTR ref,
                                           LPCSTR *accept, DWORD flags, DWORD_PTR ctx)
{
    std::string acc = "[";
    for (int i = 0; accept && accept[i] && i < 32; i++)
        acc += (i ? ", " : "") + JStr(accept[i]);
    acc += "]";
    std::string f = "\"verb\": " + JStr(verb) + ", \"object\": " + JStr(obj) + ", \"version\": " + JStr(ver) +
                    ", \"referrer\": " + JStr(ref) + ", \"accept\": " + acc + ", \"flags\": " + Hex32(flags);
    if (!g_casePort)
        return Refuse("HttpOpenRequestA", f, "fail-closed");
    // No cache: a response must never come from (or go into) the user's WinInet cache.
    NetRecord("HttpOpenRequestA", f, "real call, + INTERNET_FLAG_RELOAD | INTERNET_FLAG_NO_CACHE_WRITE");
    return g_real.HttpOpenRequestA(h, verb, obj, ver, ref, accept, flags | INTERNET_FLAG_RELOAD | INTERNET_FLAG_NO_CACHE_WRITE, ctx);
}

static BOOL WINAPI H_HttpSendRequestA(HINTERNET h, LPCSTR hdr, DWORD hlen, LPVOID opt, DWORD optlen)
{
    std::string f = "\"headers\": " + JStrN(hdr, hlen) + ", \"optional_len\": " + std::to_string(opt ? optlen : 0);
    if (!g_casePort)
    {
        Refuse("HttpSendRequestA", f, "fail-closed");
        return FALSE;
    }
    NetRecord("HttpSendRequestA", f, "real call (connection bound to " + StubToken() + ")");
    return g_real.HttpSendRequestA(h, hdr, hlen, opt, optlen);
}

static BOOL WINAPI H_HttpAddRequestHeadersA(HINTERNET h, LPCSTR hdr, DWORD len, DWORD mods)
{
    NetRecord("HttpAddRequestHeadersA", "\"headers\": " + JStrN(hdr, len) + ", \"modifiers\": " + Hex32(mods), "real call (local)");
    return g_real.HttpAddRequestHeadersA(h, hdr, len, mods);
}

static bool ProxyOption(DWORD opt)
{
    return opt == INTERNET_OPTION_PROXY || opt == INTERNET_OPTION_PER_CONNECTION_OPTION ||
           opt == INTERNET_OPTION_REFRESH || opt == INTERNET_OPTION_SETTINGS_CHANGED;
}

static BOOL WINAPI H_InternetSetOptionA(HINTERNET h, DWORD opt, LPVOID buf, DWORD len)
{
    if (ProxyOption(opt))
    {
        Refuse("InternetSetOptionA", "\"option\": " + std::to_string(opt), "proxy option");
        SetLastError(ERROR_ACCESS_DENIED);
        return FALSE;
    }
    return g_real.InternetSetOptionA(h, opt, buf, len);
}

static BOOL WINAPI H_InternetSetOptionExA(HINTERNET h, DWORD opt, LPVOID buf, DWORD len, DWORD fl)
{
    if (ProxyOption(opt))
    {
        Refuse("InternetSetOptionExA", "\"option\": " + std::to_string(opt), "proxy option");
        SetLastError(ERROR_ACCESS_DENIED);
        return FALSE;
    }
    return g_real.InternetSetOptionExA(h, opt, buf, len, fl);
}

// Always refused (never call the real API).
static HINTERNET WINAPI R_InternetOpenW(LPCWSTR, DWORD, LPCWSTR, LPCWSTR, DWORD) { return Refuse("InternetOpenW", "", "W variant not supported"); }
static HINTERNET WINAPI R_InternetConnectW(HINTERNET, LPCWSTR, INTERNET_PORT, LPCWSTR, LPCWSTR, DWORD, DWORD, DWORD_PTR) { return Refuse("InternetConnectW", "", "W variant not supported"); }
static HINTERNET WINAPI R_InternetOpenUrlA(HINTERNET, LPCSTR url, LPCSTR, DWORD, DWORD, DWORD_PTR) { return Refuse("InternetOpenUrlA", "\"url\": " + JStr(url), "InternetOpenUrl is not used by either DLL"); }
static HINTERNET WINAPI R_InternetOpenUrlW(HINTERNET, LPCWSTR, LPCWSTR, DWORD, DWORD, DWORD_PTR) { return Refuse("InternetOpenUrlW", "", "W variant not supported"); }
static HINTERNET WINAPI R_HttpOpenRequestW(HINTERNET, LPCWSTR, LPCWSTR, LPCWSTR, LPCWSTR, LPCWSTR *, DWORD, DWORD_PTR) { return Refuse("HttpOpenRequestW", "", "W variant not supported"); }
static BOOL WINAPI R_HttpSendRequestW(HINTERNET, LPCWSTR, DWORD, LPVOID, DWORD) { Refuse("HttpSendRequestW", "", "W variant not supported"); return FALSE; }
static BOOL WINAPI R_HttpSendRequestExA(HINTERNET, LPINTERNET_BUFFERSA, LPINTERNET_BUFFERSA, DWORD, DWORD_PTR) { Refuse("HttpSendRequestExA", "", "not used by either DLL"); return FALSE; }
static BOOL WINAPI R_HttpSendRequestExW(HINTERNET, LPINTERNET_BUFFERSW, LPINTERNET_BUFFERSW, DWORD, DWORD_PTR) { Refuse("HttpSendRequestExW", "", "not used by either DLL"); return FALSE; }
static BOOL WINAPI R_InternetCheckConnectionA(LPCSTR url, DWORD, DWORD) { Refuse("InternetCheckConnectionA", "\"url\": " + JStr(url), "never"); return FALSE; }
static BOOL WINAPI R_InternetCheckConnectionW(LPCWSTR, DWORD, DWORD) { Refuse("InternetCheckConnectionW", "", "never"); return FALSE; }
static DWORD WINAPI R_InternetAttemptConnect(DWORD) { Refuse("InternetAttemptConnect", "", "never"); return ERROR_INTERNET_CANNOT_CONNECT; }
// Winsock (mfc70 CAsyncSocket, by ordinal; any module by name).
static int WINAPI R_connect(UINT_PTR, const void *, int) { Refuse("connect", "", "Winsock connect"); SetLastError(10061); return -1; }
static int WINAPI R_sendto(UINT_PTR, const char *, int, int, const void *, int) { Refuse("sendto", "", "Winsock sendto"); SetLastError(10013); return -1; }
static void *WINAPI R_gethostbyname(const char *name) { Refuse("gethostbyname", "\"name\": " + JStr(name), "DNS"); SetLastError(11001); return nullptr; }
static HANDLE WINAPI R_WSAAsyncGetHostByName(HWND, UINT, const char *name, char *, int) { Refuse("WSAAsyncGetHostByName", "\"name\": " + JStr(name), "DNS"); SetLastError(11001); return nullptr; }
static int WINAPI R_WSAConnect(UINT_PTR, const void *, int, void *, void *, void *, void *) { Refuse("WSAConnect", "", "Winsock connect"); SetLastError(10061); return -1; }
static int WINAPI R_getaddrinfo(const char *name, const char *, const void *, void **res) { Refuse("getaddrinfo", "\"name\": " + JStr(name), "DNS"); if (res) *res = nullptr; return 11001; }
static int WINAPI R_GetAddrInfoW(const wchar_t *, const wchar_t *, const void *, void **res) { Refuse("GetAddrInfoW", "", "DNS"); if (res) *res = nullptr; return 11001; }
// urlmon (mfc70 CAsyncMonikerFile).
static HRESULT WINAPI R_CreateURLMoniker(void *, LPCWSTR, void **out) { Refuse("CreateURLMoniker", "", "urlmon"); if (out) *out = nullptr; return E_ACCESSDENIED; }
static HRESULT WINAPI R_CreateAsyncBindCtx(DWORD, void *, void *, void **out) { Refuse("CreateAsyncBindCtx", "", "urlmon"); if (out) *out = nullptr; return E_ACCESSDENIED; }
static HRESULT WINAPI R_RegisterBindStatusCallback(void *, void *, void **prev, DWORD) { Refuse("RegisterBindStatusCallback", "", "urlmon"); if (prev) *prev = nullptr; return E_ACCESSDENIED; }
static HRESULT WINAPI R_IsAsyncMoniker(void *) { Refuse("IsAsyncMoniker", "", "urlmon"); return E_ACCESSDENIED; }

enum NetKind { NK_HOOK, NK_REFUSE, NK_SAFE };
struct NetFn
{
    const char *dll;   // lower-case base name
    const char *name;
    void *fn;          // hook / refusal; nullptr for SAFE
    NetKind kind;
};

static const NetFn kNetFns[] =
{
    { "wininet.dll", "InternetOpenA", (void *)H_InternetOpenA, NK_HOOK },
    { "wininet.dll", "InternetConnectA", (void *)H_InternetConnectA, NK_HOOK },
    { "wininet.dll", "HttpOpenRequestA", (void *)H_HttpOpenRequestA, NK_HOOK },
    { "wininet.dll", "HttpSendRequestA", (void *)H_HttpSendRequestA, NK_HOOK },
    { "wininet.dll", "HttpAddRequestHeadersA", (void *)H_HttpAddRequestHeadersA, NK_HOOK },
    { "wininet.dll", "InternetSetOptionA", (void *)H_InternetSetOptionA, NK_HOOK },
    { "wininet.dll", "InternetSetOptionExA", (void *)H_InternetSetOptionExA, NK_HOOK },
    { "wininet.dll", "InternetOpenW", (void *)R_InternetOpenW, NK_REFUSE },
    { "wininet.dll", "InternetConnectW", (void *)R_InternetConnectW, NK_REFUSE },
    { "wininet.dll", "InternetOpenUrlA", (void *)R_InternetOpenUrlA, NK_REFUSE },
    { "wininet.dll", "InternetOpenUrlW", (void *)R_InternetOpenUrlW, NK_REFUSE },
    { "wininet.dll", "HttpOpenRequestW", (void *)R_HttpOpenRequestW, NK_REFUSE },
    { "wininet.dll", "HttpSendRequestW", (void *)R_HttpSendRequestW, NK_REFUSE },
    { "wininet.dll", "HttpSendRequestExA", (void *)R_HttpSendRequestExA, NK_REFUSE },
    { "wininet.dll", "HttpSendRequestExW", (void *)R_HttpSendRequestExW, NK_REFUSE },
    { "wininet.dll", "InternetCheckConnectionA", (void *)R_InternetCheckConnectionA, NK_REFUSE },
    { "wininet.dll", "InternetCheckConnectionW", (void *)R_InternetCheckConnectionW, NK_REFUSE },
    { "wininet.dll", "InternetAttemptConnect", (void *)R_InternetAttemptConnect, NK_REFUSE },
    // SAFE: act on a handle that InternetConnectA / HttpOpenRequestA returned (FTP and Gopher
    // handles cannot exist: InternetConnectA refuses every service but HTTP), or purely local.
    { "wininet.dll", "InternetCloseHandle", nullptr, NK_SAFE },
    { "wininet.dll", "InternetReadFile", nullptr, NK_SAFE },
    { "wininet.dll", "InternetReadFileExA", nullptr, NK_SAFE },
    { "wininet.dll", "InternetWriteFile", nullptr, NK_SAFE },
    { "wininet.dll", "InternetSetFilePointer", nullptr, NK_SAFE },
    { "wininet.dll", "InternetQueryDataAvailable", nullptr, NK_SAFE },
    { "wininet.dll", "InternetQueryOptionA", nullptr, NK_SAFE },
    { "wininet.dll", "InternetSetStatusCallback", nullptr, NK_SAFE },
    { "wininet.dll", "InternetSetStatusCallbackA", nullptr, NK_SAFE },
    { "wininet.dll", "InternetGetLastResponseInfoA", nullptr, NK_SAFE },
    { "wininet.dll", "InternetCrackUrlA", nullptr, NK_SAFE },
    { "wininet.dll", "InternetCanonicalizeUrlA", nullptr, NK_SAFE },
    { "wininet.dll", "InternetCombineUrlA", nullptr, NK_SAFE },
    { "wininet.dll", "InternetErrorDlg", nullptr, NK_SAFE },
    { "wininet.dll", "InternetGetCookieA", nullptr, NK_SAFE },
    { "wininet.dll", "InternetSetCookieA", nullptr, NK_SAFE },
    { "wininet.dll", "InternetFindNextFileA", nullptr, NK_SAFE },
    { "wininet.dll", "HttpQueryInfoA", nullptr, NK_SAFE },
    { "wininet.dll", "HttpEndRequestA", nullptr, NK_SAFE },
    { "wininet.dll", "FtpGetFileA", nullptr, NK_SAFE },
    { "wininet.dll", "FtpPutFileA", nullptr, NK_SAFE },
    { "wininet.dll", "FtpOpenFileA", nullptr, NK_SAFE },
    { "wininet.dll", "FtpCommandA", nullptr, NK_SAFE },
    { "wininet.dll", "FtpFindFirstFileA", nullptr, NK_SAFE },
    { "wininet.dll", "FtpGetCurrentDirectoryA", nullptr, NK_SAFE },
    { "wininet.dll", "FtpSetCurrentDirectoryA", nullptr, NK_SAFE },
    { "wininet.dll", "FtpRemoveDirectoryA", nullptr, NK_SAFE },
    { "wininet.dll", "FtpCreateDirectoryA", nullptr, NK_SAFE },
    { "wininet.dll", "FtpRenameFileA", nullptr, NK_SAFE },
    { "wininet.dll", "FtpDeleteFileA", nullptr, NK_SAFE },
    { "wininet.dll", "GopherFindFirstFileA", nullptr, NK_SAFE },
    { "wininet.dll", "GopherOpenFileA", nullptr, NK_SAFE },
    { "wininet.dll", "GopherGetAttributeA", nullptr, NK_SAFE },
    { "wininet.dll", "GopherCreateLocatorA", nullptr, NK_SAFE },
    { "ws2_32.dll", "connect", (void *)R_connect, NK_REFUSE },
    { "ws2_32.dll", "sendto", (void *)R_sendto, NK_REFUSE },
    { "ws2_32.dll", "gethostbyname", (void *)R_gethostbyname, NK_REFUSE },
    { "ws2_32.dll", "WSAAsyncGetHostByName", (void *)R_WSAAsyncGetHostByName, NK_REFUSE },
    { "ws2_32.dll", "WSAConnect", (void *)R_WSAConnect, NK_REFUSE },
    { "ws2_32.dll", "getaddrinfo", (void *)R_getaddrinfo, NK_REFUSE },
    { "ws2_32.dll", "GetAddrInfoW", (void *)R_GetAddrInfoW, NK_REFUSE },
    { "wsock32.dll", "connect", (void *)R_connect, NK_REFUSE },
    { "wsock32.dll", "sendto", (void *)R_sendto, NK_REFUSE },
    { "wsock32.dll", "gethostbyname", (void *)R_gethostbyname, NK_REFUSE },
    { "wsock32.dll", "WSAAsyncGetHostByName", (void *)R_WSAAsyncGetHostByName, NK_REFUSE },
    { "urlmon.dll", "CreateURLMoniker", (void *)R_CreateURLMoniker, NK_REFUSE },
    { "urlmon.dll", "CreateAsyncBindCtx", (void *)R_CreateAsyncBindCtx, NK_REFUSE },
    { "urlmon.dll", "RegisterBindStatusCallback", (void *)R_RegisterBindStatusCallback, NK_REFUSE },
    { "urlmon.dll", "IsAsyncMoniker", (void *)R_IsAsyncMoniker, NK_REFUSE },
};
// Every function of these DLLs is a network function: an import or GetProcAddress name that is not in
// kNetFns (hook / refusal) or kWinsockSafe is refused (import: the runner stops; GetProcAddress: NULL).
static const char *kNetDlls[] = { "wininet.dll", "ws2_32.dll", "wsock32.dll", "urlmon.dll", "winhttp.dll",
                                  "dnsapi.dll", "iphlpapi.dll", "icmp.dll", "mswsock.dll" };

// Review fix 5: explicit allow-list of Winsock functions (ws2_32 / wsock32). A socket can reach out only
// through connect / sendto / WSAConnect (refused); these act on local sockets or convert values. Name
// resolution, ConnectEx-style extensions (WSAIoctl), and everything not listed are refused.
static const char *kWinsockSafe[] = {
    "socket", "closesocket", "bind", "listen", "accept", "send", "recv", "recvfrom", "select", "ioctlsocket",
    "shutdown", "getsockname", "getpeername", "getsockopt", "setsockopt", "htonl", "htons", "ntohl", "ntohs",
    "inet_addr", "inet_ntoa", "WSAStartup", "WSACleanup", "WSAGetLastError", "WSASetLastError",
    "WSAAsyncSelect", "__WSAFDIsSet",
};

static std::string Lower(std::string s)
{
    for (char &c : s)
        c = (char)tolower((unsigned char)c);
    return s;
}

static const char *NetDllName(const std::string &dll)
{
    std::string l = Lower(dll);
    for (const char *d : kNetDlls)
        if (l == d)
            return d;
    return nullptr;
}

// Result: the entry, or nullptr. *safe only for an NK_SAFE entry or a kWinsockSafe name of
// ws2_32 / wsock32; anything else of a network DLL is unsafe (refused).
static const NetFn *FindNetFn(const char *dll, const std::string &name, bool *safe)
{
    *safe = false;
    for (auto &f : kNetFns)
        if (!strcmp(f.dll, dll) && name == f.name)
        {
            *safe = f.kind == NK_SAFE;
            return &f;
        }
    if (!strcmp(dll, "ws2_32.dll") || !strcmp(dll, "wsock32.dll"))
        for (const char *s : kWinsockSafe)
            if (name == s)
                *safe = true;
    return nullptr;
}

static const IMAGE_NT_HEADERS32 *NtOf(HMODULE h)
{
    const IMAGE_DOS_HEADER *dos = (const IMAGE_DOS_HEADER *)h;
    return (const IMAGE_NT_HEADERS32 *)((const BYTE *)h + dos->e_lfanew);
}

// Name of an export by ordinal, from the loaded image's export table ("" if none).
static std::string ExportNameByOrdinal(HMODULE h, WORD ord)
{
    const IMAGE_NT_HEADERS32 *nt = NtOf(h);
    const IMAGE_DATA_DIRECTORY &d = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_EXPORT];
    if (!d.VirtualAddress)
        return "";
    const BYTE *b = (const BYTE *)h;
    const IMAGE_EXPORT_DIRECTORY *e = (const IMAGE_EXPORT_DIRECTORY *)(b + d.VirtualAddress);
    const DWORD *names = (const DWORD *)(b + e->AddressOfNames);
    const WORD *ords = (const WORD *)(b + e->AddressOfNameOrdinals);
    for (DWORD i = 0; i < e->NumberOfNames; i++)
        if (ords[i] + e->Base == ord)
            return (const char *)(b + names[i]);
    return "";
}

static HMODULE LoadSystemDll(const char *name)
{
    HMODULE h = LoadLibraryExA(name, nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!h)
        Die("cannot load %s from the system folder (%lu)", name, GetLastError());
    return h;
}

static std::string ModuleBase(HMODULE h)
{
    char p[MAX_PATH] = "";
    GetModuleFileNameA(h, p, MAX_PATH);
    return Lower(BaseName(p));
}

static FARPROC WINAPI H_GetProcAddress(HMODULE h, LPCSTR name)
{
    std::string base = ModuleBase(h);
    const char *dll = NetDllName(base);
    if (!dll)
        return g_real.GetProcAddress(h, name);
    std::string fn = IS_INTRESOURCE(name) ? ExportNameByOrdinal(h, LOWORD((DWORD_PTR)name)) : std::string(name);
    bool safe = false;
    const NetFn *f = FindNetFn(dll, fn, &safe);
    if (f && f->fn)
        return (FARPROC)f->fn;
    if (safe)
        return g_real.GetProcAddress(h, name);
    Refuse("GetProcAddress", "\"dll\": " + JsonEsc(dll) + ", \"name\": " + JsonEsc(fn), "not a known network function");
    SetLastError(ERROR_PROC_NOT_FOUND);
    return nullptr;
}

struct PatchedSlot
{
    std::string where;
    void **slot;
    void *value;
};
static std::vector<PatchedSlot> g_slots;

static void PatchSlot(void **slot, void *value, const std::string &where)
{
    DWORD old = 0, tmp = 0;
    if (!VirtualProtect(slot, sizeof(void *), PAGE_READWRITE, &old))
        Die("VirtualProtect on an import slot failed (%lu): %s", GetLastError(), where.c_str());
    *slot = value;
    VirtualProtect(slot, sizeof(void *), old, &tmp);
    if (*slot != value)
        Die("import slot read-back failed: %s", where.c_str());
    g_slots.push_back({ where, slot, value });
}

// One import (normal or delay) of a module under test.
static void HandleImport(const std::string &mod, const char *kindTxt, const std::string &dllRaw, const std::string &fnName,
                         void **slot, bool delay)
{
    std::string where = mod + ": " + kindTxt + " " + dllRaw + "!" + fnName;
    std::string ldll = Lower(dllRaw);
    if (fnName == "GetProcAddress" && (ldll == "kernel32.dll" || ldll.rfind("api-ms-win-core-libraryloader", 0) == 0))
    {
        PatchSlot(slot, (void *)H_GetProcAddress, where);
        g_netAudit.push_back(where + " -> hook (network names answered by the runner)");
        return;
    }
    const char *dll = NetDllName(ldll);
    if (!dll)
        return;
    bool safe = false;
    const NetFn *f = FindNetFn(dll, fnName, &safe);
    if (f && f->fn)
    {
        PatchSlot(slot, f->fn, where);
        g_netAudit.push_back(where + (f->kind == NK_HOOK ? " -> hook" : " -> refused always"));
        return;
    }
    if (!safe)
        Die("%s: network import not covered by the hooks; refusing to run any export", where.c_str());
    if (delay && !strcmp(dll, "wininet.dll"))
    {
        // Pre-fill: mfc70's delay-load helper is never asked for WinInet.
        FARPROC real = g_real.GetProcAddress(g_real.wininet, fnName.c_str());
        if (!real)
            Die("%s: not found in wininet.dll", where.c_str());
        PatchSlot(slot, (void *)real, where);
        g_netAudit.push_back(where + " -> safe (pre-filled with the real address)");
        return;
    }
    g_netAudit.push_back(where + (delay ? " -> safe (left to the delay-load helper, whose GetProcAddress is hooked)" : " -> safe"));
}

static void PatchModule(HMODULE h, const std::string &modName)
{
    const BYTE *b = (const BYTE *)h;
    const IMAGE_NT_HEADERS32 *nt = NtOf(h);
    if (nt->OptionalHeader.Magic != IMAGE_NT_OPTIONAL_HDR32_MAGIC)
        Die("%s: not a PE32 image", modName.c_str());
    const IMAGE_DATA_DIRECTORY &id = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_IMPORT];
    if (id.VirtualAddress)
    {
        for (const IMAGE_IMPORT_DESCRIPTOR *d = (const IMAGE_IMPORT_DESCRIPTOR *)(b + id.VirtualAddress); d->Name; d++)
        {
            std::string dll = (const char *)(b + d->Name);
            const IMAGE_THUNK_DATA32 *names = (const IMAGE_THUNK_DATA32 *)(b + (d->OriginalFirstThunk ? d->OriginalFirstThunk : d->FirstThunk));
            void **iat = (void **)(b + d->FirstThunk);
            const char *nd = NetDllName(dll);
            HMODULE target = nd ? LoadSystemDll(nd) : nullptr;
            for (int i = 0; names[i].u1.AddressOfData; i++)
            {
                std::string fn;
                if (IMAGE_SNAP_BY_ORDINAL32(names[i].u1.Ordinal))
                    fn = target ? ExportNameByOrdinal(target, (WORD)IMAGE_ORDINAL32(names[i].u1.Ordinal)) : "#ord";
                else
                    fn = (const char *)((const IMAGE_IMPORT_BY_NAME *)(b + names[i].u1.AddressOfData))->Name;
                if (nd && fn.empty())
                    Die("%s: %s ordinal %lu has no name", modName.c_str(), dll.c_str(), IMAGE_ORDINAL32(names[i].u1.Ordinal));
                HandleImport(modName, "import", dll, fn, &iat[i], false);
            }
        }
    }
    const IMAGE_DATA_DIRECTORY &dd = nt->OptionalHeader.DataDirectory[IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT];
    if (dd.VirtualAddress)
    {
        DWORD imageBase = (DWORD)(size_t)h;
        for (const DWORD *d = (const DWORD *)(b + dd.VirtualAddress); d[1]; d += 8)
        {
            // ImgDelayDescr: grAttrs, rvaDLLName, rvaHmod, rvaIAT, rvaINT, rvaBoundIAT, rvaUnloadIAT, dwTimeStamp.
            // grAttrs bit 0: RVAs; else (VC6 style) VAs of the preferred image base.
            DWORD prefBase = nt->OptionalHeader.ImageBase;
            auto fix = [&](DWORD x) -> DWORD { return (d[0] & 1) ? x : x - prefBase; };
            (void)imageBase;
            std::string dll = (const char *)(b + fix(d[1]));
            void **iat = (void **)(b + fix(d[3]));
            const IMAGE_THUNK_DATA32 *names = (const IMAGE_THUNK_DATA32 *)(b + fix(d[4]));
            const char *nd = NetDllName(dll);
            HMODULE target = nd ? LoadSystemDll(nd) : nullptr;
            for (int i = 0; names[i].u1.AddressOfData; i++)
            {
                std::string fn;
                if (IMAGE_SNAP_BY_ORDINAL32(names[i].u1.Ordinal))
                    fn = target ? ExportNameByOrdinal(target, (WORD)IMAGE_ORDINAL32(names[i].u1.Ordinal)) : "#ord";
                else
                    fn = (const char *)((const IMAGE_IMPORT_BY_NAME *)(b + fix(names[i].u1.AddressOfData)))->Name;
                if (nd && fn.empty())
                    Die("%s: delay %s ordinal %lu has no name", modName.c_str(), dll.c_str(), IMAGE_ORDINAL32(names[i].u1.Ordinal));
                HandleImport(modName, "delay-import", dll, fn, &iat[i], true);
            }
        }
    }
}

static bool UnderDir(const std::string &path, const std::string &dir)
{
    return path.size() > dir.size() && !_strnicmp(path.c_str(), dir.c_str(), dir.size()) &&
           (path[dir.size()] == '\\' || path[dir.size()] == '/');
}

// Patches every module loaded from the temp folder. Must run after LoadLibrary of the DLL under
// test and before any export is called. Neither DllMain reaches WinInet: in the original only
// SODRecord_Web and SetCIInfo construct the CInternetSession (xrefs, 006-02 SUMMARY); the
// rebuilt DllMain reads database.conf only.
static void InstallNetHooks()
{
    HMODULE k32 = GetModuleHandleA("kernel32.dll");
    g_real.GetProcAddress = (FARPROC (WINAPI *)(HMODULE, LPCSTR))::GetProcAddress(k32, "GetProcAddress");
    g_real.wininet = LoadSystemDll("wininet.dll");
    auto R = [](const char *n) -> FARPROC {
        FARPROC p = ::GetProcAddress(g_real.wininet, n);
        if (!p)
            Die("wininet.dll has no %s", n);
        return p;
    };
    *(FARPROC *)&g_real.InternetOpenA = R("InternetOpenA");
    *(FARPROC *)&g_real.InternetConnectA = R("InternetConnectA");
    *(FARPROC *)&g_real.HttpOpenRequestA = R("HttpOpenRequestA");
    *(FARPROC *)&g_real.HttpSendRequestA = R("HttpSendRequestA");
    *(FARPROC *)&g_real.HttpAddRequestHeadersA = R("HttpAddRequestHeadersA");
    *(FARPROC *)&g_real.InternetSetOptionA = R("InternetSetOptionA");
    *(FARPROC *)&g_real.InternetSetOptionExA = R("InternetSetOptionExA");
    *(FARPROC *)&g_real.InternetCloseHandle = R("InternetCloseHandle");

    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPMODULE, GetCurrentProcessId());
    if (snap == INVALID_HANDLE_VALUE)
        Die("module snapshot failed (%lu)", GetLastError());
    MODULEENTRY32 me;
    me.dwSize = sizeof(me);
    std::vector<std::pair<HMODULE, std::string>> mods;
    for (BOOL ok = Module32First(snap, &me); ok; ok = Module32Next(snap, &me))
        if (UnderDir(me.szExePath, g_tmpDir))
            mods.emplace_back(me.hModule, BaseName(me.szExePath));
    CloseHandle(snap);
    if (mods.empty())
        Die("no module loaded from the temp folder");
    for (auto &m : mods)
        PatchModule(m.first, m.second);
    char b[64];
    sprintf(b, "%u import slot(s) patched in %u temp-folder module(s)", (unsigned)g_slots.size(), (unsigned)mods.size());
    g_netAudit.push_back(b);
}

// After every case: each patched slot must still hold what the runner wrote.
static void VerifyNetHooks()
{
    for (auto &s : g_slots)
        if (*s.slot != s.value)
            Die("import slot changed after a case (hook bypass): %s", s.where.c_str());
}

// Stub (tools/compare-dll/http_stub.py): ports file {"200": p, "500": p, "refused": p, "log": path}.
static ULONGLONG FileSize(const std::string &p);

static void LoadStub(const std::string &path)
{
    std::string t;
    if (!ReadFileAll(path, t))
        Die("cannot read the stub ports file %s", path.c_str());
    JParser jp{ t.data(), t.data() + t.size() };
    JVal v;
    if (!jp.parse(v) || v.kind != JVal::Obj)
        Die("stub ports file: JSON error");
    g_stubPort200 = (int)v.num("200");
    g_stubPort500 = (int)v.num("500");
    g_stubPortRefused = (int)v.num("refused");
    g_stubLog = v.str("log");
    for (int p : { g_stubPort200, g_stubPort500, g_stubPortRefused })
        if (p < 1024 || p > 65535)
            Die("stub ports file: bad port");
    if (g_stubLog.empty())
        Die("stub ports file: no log path");
    // One stub log serves every runner process of a run.sh cycle: this process (LoadStub runs while the
    // arguments are read, before any DLL is loaded) reads only what is logged after it started. A request
    // logged between two processes is read by none of them; compare.py's count (stub log lines vs the
    // requests recorded by the cases) then reports it.
    g_stubLogOff = FileSize(g_stubLog);
}

static ULONGLONG FileSize(const std::string &p)
{
    WIN32_FILE_ATTRIBUTE_DATA a;
    if (!GetFileAttributesExA(p.c_str(), GetFileExInfoStandard, &a))
        return 0;
    return ((ULONGLONG)a.nFileSizeHigh << 32) | a.nFileSizeLow;
}

// Request records the stub appended since the last call (one JSON object per line).
static std::vector<std::string> ReadStubWire()
{
    std::vector<std::string> out;
    if (g_stubLog.empty())
        return out;
    ULONGLONG sz = FileSize(g_stubLog);
    if (sz <= g_stubLogOff)
        return out;
    HANDLE h = CreateFileA(g_stubLog.c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr, OPEN_EXISTING, 0, nullptr);
    if (h == INVALID_HANDLE_VALUE)
        Die("cannot read the stub log");
    LARGE_INTEGER off;
    off.QuadPart = (LONGLONG)g_stubLogOff;
    SetFilePointerEx(h, off, nullptr, FILE_BEGIN);
    std::string data((size_t)(sz - g_stubLogOff), '\0');
    DWORD got = 0;
    ReadFile(h, &data[0], (DWORD)data.size(), &got, nullptr);
    CloseHandle(h);
    data.resize(got);
    size_t last = data.rfind('\n');
    if (last == std::string::npos)
        return out;
    g_stubLogOff += last + 1;
    size_t s = 0;
    while (s <= last)
    {
        size_t e = data.find('\n', s);
        std::string line = data.substr(s, e - s);
        while (!line.empty() && (line.back() == '\r' || line.back() == ' '))
            line.pop_back();
        if (!line.empty())
        {
            if (line[0] != '{' || line.back() != '}')
                Die("stub log: unexpected line");
            out.push_back(RedactText(line));
        }
        s = e + 1;
    }
    return out;
}

static void SetCaseHttp(const std::string &mode)
{
    g_caseHttpMode = mode;
    g_casePort = 0;
    if (mode == "200") g_casePort = g_stubPort200;
    else if (mode == "500") g_casePort = g_stubPort500;
    else if (mode == "refused") g_casePort = g_stubPortRefused;
    g_netCalls.clear();
}

// ===========================================================================
// Config of the comparison
// ===========================================================================
struct DbSet
{
    const char *section;   // rebuilt database.conf section
    const char *dbName;    // database name on the comparison instance
    DWORD ip, id, pwd, name;   // original Database.dll .data addresses (DatabaseDll.h)
};

static const DbSet kDbSets[] =
{
    { "AccountDB",    "AccountDB",    0x1005E660, 0x1005E6E0, 0x1005E760, 0x1005F0E8 },
    { "BillingDB",    "BillingDB",    0x1005E7E0, 0x1005E860, 0x1005E8E0, 0x1005F168 },
    { "LogDB",        "GameLogDB",    0x1005E960, 0x1005E9E0, 0x1005EA60, 0x1005F268 },
    { "BillingLogDB", "BillingLogDB", 0x1005EAE0, 0x1005EB60, 0x1005EBE0, 0x1005F1E8 },
    { nullptr,        "GameManagement", 0x1005EC60, 0x1005ECE0, 0x1005ED60, 0x1005F2E8 },  // no export connects
    { "PCDB",         "PCRoom",       0x1005EDE0, 0x1005EE60, 0x1005EEE0, 0x1005F368 },
    { "PCLogDB",      "PCRoomLog",    0x1005EF60, 0x1005EFE0, 0x1005F060, 0x1005F3E8 },
    { "ItemLogDB",    "ItemLogDB",    0x1005F4E8, 0x1005F568, 0x1005F5E8, 0x1005F468 },
    { "ClanDB",       "ClanDB",       0x1005F8E8, 0x1005F968, 0x1005F9E8, 0x1005F868 },
    { "SODDB",        "SoD2DB",       0x1005F6E8, 0x1005F768, 0x1005F7E8, 0x1005F668 },
};
static const DbSet kClanSet = { "ClanDB", "ClanDB", 0x10016660, 0x100166E0, 0x10016760, 0x100167E0 };

struct OrigLayout
{
    const char *dll;
    DWORD fmtVa;            // connection format string (.rdata, 97 bytes)
    DWORD serverNameVa;     // g_szServerName
    DWORD serverNameLen;
    DWORD logPathVa;        // CString g_LogPath
    DWORD setStringSiteVa;  // "mov ecx, offset g_LogPath; call SetString" in GetRegistryInfo
    DWORD setStringThunkVa; // CString::SetString(const char *, int) thunk
    DWORD sizeOfImage;
};
static const OrigLayout kOrigDatabase = { "Database", 0x1004F6F8, 0x10060218, 52, 0x10060090, 0x10035F3F, 0x10001046, 0x6C000 };
static const OrigLayout kOrigClan = { "Clan", 0x100133D0, 0x10016A98, 100, 0x10016C90, 0x10009A5F, 0x10001019, 0x1E000 };

// Config ints of the originals (006-02, item 2). Defaults read from the .data of the copies in
// re/work/ (identical to server/*.dll.goc): checked before writing, like the 97 format bytes.
// "conf": the key of the rebuilt database.conf that sets the same variable; nullptr = the rebuilt
// has no key (compiled-in default, same value), so a cases-file override is refused.
struct ConfInt
{
    const char *dll;
    const char *name;
    DWORD va;
    int def;
    const char *conf;
};
static const ConfInt kConfInts[] =
{
    { "Database", "CountryCheck",   0x10060250, 0,   "CountryCheck" },
    { "Database", "PCCheck",        0x10060254, 0,   "PCCheck" },
    { "Database", "TimeGPCode",     0x1006024C, 0,   nullptr },
    { "Database", "ItemDBConnect",  0x10060274, 0,   nullptr },
    { "Database", "CommandTimeout", 0x1005F0E0, 200, nullptr },
    { "Clan",     "CommandTimeout", 0x1001665C, 2,   nullptr },
};
static std::map<std::string, int> g_confOverride;   // cases-file "config": CountryCheck / PCCheck
static void *Va(HMODULE h, DWORD va);

static int ConfValue(const ConfInt &c)
{
    auto it = g_confOverride.find(c.name);
    return it != g_confOverride.end() && c.conf ? it->second : c.def;
}

// Writes every config int of the original (after checking its default) and reads it back.
// Returns lines "name @va: default D, wrote V, read back R" for patch-check and the run output.
static std::vector<std::string> WriteConfInts(HMODULE h, const char *dll, std::string *json)
{
    std::vector<std::string> lines;
    if (json)
        *json = "{";
    bool first = true;
    for (auto &c : kConfInts)
    {
        if (strcmp(c.dll, dll))
            continue;
        int *p = (int *)Va(h, c.va);
        int before = *p;
        if (before != c.def)
            Die("%s: %s at %08lX holds %d, not the expected .data default %d; refusing", dll, c.name, c.va, before, c.def);
        int v = ConfValue(c);
        *p = v;
        int back = *(volatile int *)p;
        if (back != v)
            Die("%s: %s read-back failed", dll, c.name);
        char b[160];
        sprintf(b, "%s @%08lX: default %d, wrote %d, read back %d%s", c.name, c.va, before, v, back,
                c.conf ? "" : " (fixed: the rebuilt has the same compiled-in default)");
        lines.push_back(b);
        if (json)
        {
            *json += (first ? "\"" : ", \"") + std::string(c.name) + "\": " + std::to_string(v);
            first = false;
        }
    }
    if (json)
        *json += "}";
    return lines;
}

// Review fix 6: the rebuilt side's config values, measured in the loaded image. The globals' addresses
// come from the rebuilt DLL's own PDB (build/dll/<Dll>/<Dll>.pdb, matched exactly to the DLL by
// SYMOPT_EXACT_SYMBOLS); the values are read after DllMain has read database.conf.
static const struct { const char *name; const char *sym; } kRebuiltConfSyms[] =
{
    { "CountryCheck", "g_nCountryCheck" }, { "PCCheck", "g_nPCCheck" }, { "TimeGPCode", "g_nTimeGPCode" },
    { "ItemDBConnect", "g_nItemDBConnect" }, { "CommandTimeout", "g_nCommandTimeout" },
};

static std::string MeasureRebuiltConf(HMODULE h, const std::string &kind, const std::string &loadedPath,
                                      const std::string &pdbDir, std::vector<std::string> &lines)
{
    HANDLE proc = GetCurrentProcess();
    // No symbol server, ever: dbghelp would add these to the search path (symsrv may go online).
    for (const char *v : { "_NT_SYMBOL_PATH", "_NT_ALT_SYMBOL_PATH", "_NT_SYMCACHE_PATH", "_NT_SOURCE_PATH" })
        SetEnvironmentVariableA(v, nullptr);
#ifndef SYMOPT_DISABLE_SYMSRV_AUTODETECT
#define SYMOPT_DISABLE_SYMSRV_AUTODETECT 0x02000000
#endif
    SymSetOptions(SYMOPT_UNDNAME | SYMOPT_EXACT_SYMBOLS | SYMOPT_FAIL_CRITICAL_ERRORS | SYMOPT_DISABLE_SYMSRV_AUTODETECT |
                  SYMOPT_NO_PROMPTS);
    if (!SymInitialize(proc, pdbDir.c_str(), FALSE))
        Die("SymInitialize failed (%lu): rebuilt config cannot be measured", GetLastError());
    const IMAGE_NT_HEADERS32 *nt = (const IMAGE_NT_HEADERS32 *)((const BYTE *)h + ((const IMAGE_DOS_HEADER *)h)->e_lfanew);
    DWORD sizeImg = nt->OptionalHeader.SizeOfImage;
    if (!SymLoadModuleEx(proc, nullptr, loadedPath.c_str(), kind.c_str(), (DWORD64)(size_t)h, sizeImg, nullptr, 0))
        Die("SymLoadModuleEx failed (%lu): rebuilt config cannot be measured", GetLastError());
    IMAGEHLP_MODULE64 mi = {};
    mi.SizeOfStruct = sizeof(mi);
    if (!SymGetModuleInfo64(proc, (DWORD64)(size_t)h, &mi) || mi.SymType != SymPdb || mi.PdbUnmatched)
        Die("rebuilt %s: no exactly matching PDB loaded (type %d): config cannot be measured", kind.c_str(), (int)mi.SymType);
    std::string json = "{";
    bool first = true;
    for (auto &c : kConfInts)
    {
        if (kind != c.dll)
            continue;
        const char *sym = nullptr;
        for (auto &s : kRebuiltConfSyms)
            if (!strcmp(s.name, c.name))
                sym = s.sym;
        char buf[sizeof(SYMBOL_INFO) + 256] = {};
        SYMBOL_INFO *si = (SYMBOL_INFO *)buf;
        si->SizeOfStruct = sizeof(SYMBOL_INFO);
        si->MaxNameLen = 255;
        std::string q = kind + "!" + sym;
        if (!sym || !SymFromName(proc, q.c_str(), si))
            Die("rebuilt %s: symbol %s not found in the PDB: config cannot be measured", kind.c_str(), q.c_str());
        DWORD64 a = si->Address;
        if (a < (DWORD64)(size_t)h || a + 4 > (DWORD64)(size_t)h + sizeImg || si->Size != 4)
            Die("rebuilt %s: symbol %s at %llX (size %lu) outside the image or not an int", kind.c_str(), sym, a, si->Size);
        int v = *(volatile int *)(size_t)a;
        char b[200];
        sprintf(b, "%s: rebuilt %s @%08lX (PDB) measured %d", c.name, sym, (DWORD)a, v);
        lines.push_back(b);
        json += (first ? "\"" : ", \"") + std::string(c.name) + "\": " + std::to_string(v);
        first = false;
    }
    SymCleanup(proc);
    return json + "}";
}

// SHA-256 of a file (review fix 3: run output names the exact DLL bytes that were loaded).
static std::string FileSha256(const std::string &path)
{
    std::string data;
    if (!ReadFileAll(path, data))
        Die("cannot read %s for its SHA-256", path.c_str());
    BCRYPT_ALG_HANDLE alg = nullptr;
    BCRYPT_HASH_HANDLE hh = nullptr;
    unsigned char dig[32];
    if (BCryptOpenAlgorithmProvider(&alg, BCRYPT_SHA256_ALGORITHM, nullptr, 0) != 0 ||
        BCryptCreateHash(alg, &hh, nullptr, 0, nullptr, 0, 0) != 0 ||
        BCryptHashData(hh, (PUCHAR)data.data(), (ULONG)data.size(), 0) != 0 ||
        BCryptFinishHash(hh, dig, sizeof(dig), 0) != 0)
        Die("SHA-256 failed");
    BCryptDestroyHash(hh);
    BCryptCloseAlgorithmProvider(alg, 0);
    static const char *hx = "0123456789abcdef";
    std::string s;
    for (unsigned char c : dig)
        s += hx[c >> 4], s += hx[c & 15];
    return s;
}

static const char kOldFmt[] =
    "Provider=SQLOLEDB.1;Persist Security Info=False;Initial Catalog=%s;Data Source=(local)\\SQLEXPRESS";
static const char kNewFmt[] =
    "Provider=SQLOLEDB.1;Persist Security Info=False;Initial Catalog=%s;Data Source=%s";
static_assert(sizeof(kOldFmt) - 1 == 97, "old format string must be 97 bytes");

static void *Va(HMODULE h, DWORD va)
{
    return (BYTE *)h + (va - kImageBase);
}

static void WriteStr(HMODULE h, DWORD va, DWORD cap, const char *val)
{
    size_t n = strlen(val);
    if (n >= cap)
        Die("value too long for variable at %08lX", va);
    char *p = (char *)Va(h, va);
    memset(p, 0, cap);   // zero-fill: no part of the old value survives
    memcpy(p, val, n);
}

static bool CheckStr(HMODULE h, DWORD va, DWORD cap, const char *val)
{
    const char *p = (const char *)Va(h, va);
    return strlen(val) < cap && !memcmp(p, val, strlen(val) + 1);
}

// Same calling convention as __thiscall with 2 stack args: ecx = this, callee pops the stack.
typedef void *(__fastcall *PFN_SetString)(void *self, void *edxUnused, const char *psz, int len);

// Verifies the call site bytes "B9 <&g_LogPath> E8 <rel32 -> thunk>" and the thunk's "E9 jmp",
// then returns the thunk address (CString::SetString of the DLL's own MFC70 CString).
static PFN_SetString FindSetString(HMODULE h, const OrigLayout &L)
{
    const BYTE *site = (const BYTE *)Va(h, L.setStringSiteVa);
    DWORD imm = *(const DWORD *)(site + 1);
    if (site[0] != 0xB9 || imm != (DWORD)(size_t)Va(h, L.logPathVa) || site[5] != 0xE8)
        Die("%s: LogPath SetString call site bytes do not match", L.dll);
    LONG rel = *(const LONG *)(site + 6);
    const BYTE *target = site + 10 + rel;
    if (target != (const BYTE *)Va(h, L.setStringThunkVa) || target[0] != 0xE9)
        Die("%s: SetString thunk does not match", L.dll);
    return (PFN_SetString)target;
}

static void PatchFormat(HMODULE h, const OrigLayout &L)
{
    BYTE *p = (BYTE *)Va(h, L.fmtVa);
    if (memcmp(p, kOldFmt, sizeof(kOldFmt)))   // 97 bytes + NUL
        Die("%s: format string at %08lX does not match the expected 97 bytes; refusing to patch", L.dll, L.fmtVa);
    DWORD old = 0;
    if (!VirtualProtect(p, sizeof(kOldFmt), PAGE_READWRITE, &old))
        Die("%s: VirtualProtect failed (%lu)", L.dll, GetLastError());
    memset(p, 0, sizeof(kOldFmt));
    memcpy(p, kNewFmt, sizeof(kNewFmt));
    DWORD tmp = 0;
    VirtualProtect(p, sizeof(kOldFmt), old, &tmp);
    if (memcmp(p, kNewFmt, sizeof(kNewFmt)))
        Die("%s: format string read-back failed", L.dll);
}

// Writes all config sets, reads them back, then patches the format string, then redirects
// the log path. Order matters: see header comment.
static void ConfigureOriginal(HMODULE h, const OrigLayout &L, const std::string &server,
                              const std::string &login, const std::string &password,
                              const std::string &serverName, const std::string &logPath,
                              std::vector<std::string> *confLines = nullptr, std::string *confJson = nullptr)
{
    // Identify the image before touching anything: size of image, then the exact 97 format bytes
    // and the LogPath call site. A mismatch aborts with nothing written.
    const IMAGE_DOS_HEADER *dos = (const IMAGE_DOS_HEADER *)h;
    const IMAGE_NT_HEADERS32 *nt = (const IMAGE_NT_HEADERS32 *)((const BYTE *)h + dos->e_lfanew);
    if (nt->OptionalHeader.SizeOfImage != L.sizeOfImage)
        Die("%s: SizeOfImage %08lX is not the original's %08lX; refusing to patch", L.dll,
            nt->OptionalHeader.SizeOfImage, L.sizeOfImage);
    if (memcmp(Va(h, L.fmtVa), kOldFmt, sizeof(kOldFmt)))
        Die("%s: format string at %08lX does not match the expected 97 bytes; refusing to patch", L.dll, L.fmtVa);
    FindSetString(h, L);

    std::vector<DbSet> sets;
    if (!strcmp(L.dll, "Database"))
        sets.assign(kDbSets, kDbSets + sizeof(kDbSets) / sizeof(kDbSets[0]));
    else
        sets.push_back(kClanSet);
    for (auto &s : sets)
    {
        WriteStr(h, s.ip, 128, server.c_str());
        WriteStr(h, s.id, 128, login.c_str());
        WriteStr(h, s.pwd, 128, password.c_str());
        WriteStr(h, s.name, 128, s.dbName);
    }
    for (auto &s : sets)
    {
        if (!CheckStr(h, s.ip, 128, server.c_str()) || !CheckStr(h, s.id, 128, login.c_str()) ||
            !CheckStr(h, s.pwd, 128, password.c_str()) || !CheckStr(h, s.name, 128, s.dbName))
            Die("%s: config read-back failed for %s", L.dll, s.dbName);
    }
    WriteStr(h, L.serverNameVa, L.serverNameLen, serverName.c_str());
    std::vector<std::string> cl = WriteConfInts(h, L.dll, confJson);
    if (confLines)
        *confLines = cl;
    PatchFormat(h, L);
    PFN_SetString setString = FindSetString(h, L);
    setString(Va(h, L.logPathVa), nullptr, logPath.c_str(), (int)logPath.size());
    const char *now = *(const char **)Va(h, L.logPathVa);
    if (!now || strcmp(now, logPath.c_str()))
        Die("%s: log path redirect failed", L.dll);
}

static void WriteRebuiltConf(const std::string &dllName, const std::string &server, const std::string &login,
                             const std::string &password, const std::string &serverName, const std::string &logPath)
{
    // Section and key names are the existing interface of the rebuilt DLLs (database.conf.example).
    std::string t = "; written by dll-runner (phase 006-01); deleted right after LoadLibrary\r\n";
    // CountryCheck / PCCheck: same values the runner writes on the original (kConfInts).
    int cc = 0, pc = 0;
    for (auto &c : kConfInts)
        if (!strcmp(c.dll, "Database") && c.conf)
            (!strcmp(c.conf, "CountryCheck") ? cc : pc) = ConfValue(c);
    t += "[Common]\r\nServerName=" + serverName + "\r\nLogPath=" + logPath + "\r\nCountryCheck=" + std::to_string(cc) +
         "\r\nPCCheck=" + std::to_string(pc) + "\r\n";
    t += "[Default]\r\nServer=" + server + "\r\nAuth=sql\r\nUser=" + login + "\r\nPassword=" + password + "\r\n";
    for (auto &s : kDbSets)
        if (s.section)
            t += std::string("[") + s.section + "]\r\nDatabase=" + s.dbName + "\r\n";
    g_confPath = g_tmpDir + "\\database.conf";
    HANDLE hf = CreateFileA(g_confPath.c_str(), GENERIC_WRITE, 0, nullptr, CREATE_NEW, FILE_ATTRIBUTE_TEMPORARY, nullptr);
    if (hf == INVALID_HANDLE_VALUE)
        Die("cannot write database.conf (%lu)", GetLastError());
    DWORD w = 0;
    BOOL ok = WriteFile(hf, t.data(), (DWORD)t.size(), &w, nullptr);
    CloseHandle(hf);
    if (!ok || w != t.size())
        Die("cannot write database.conf");
    (void)dllName;
}

// ===========================================================================
// SQL markers (ODBC, comparison login)
// ===========================================================================
struct Marker
{
    SQLHENV env = SQL_NULL_HENV;
    SQLHDBC dbc = SQL_NULL_HDBC;
    bool on = false;

    std::string Diag(SQLSMALLINT type, SQLHANDLE h)
    {
        SQLCHAR state[8], msg[512];
        SQLINTEGER native = 0;
        SQLSMALLINT len = 0;
        if (SQLGetDiagRecA(type, h, 1, state, &native, msg, sizeof(msg), &len) == SQL_SUCCESS)
            return RedactText((const char *)msg);
        return "(no diagnostics)";
    }
    void Open(const std::string &server, const std::string &login, const std::string &password)
    {
        SQLAllocHandle(SQL_HANDLE_ENV, SQL_NULL_HANDLE, &env);
        SQLSetEnvAttr(env, SQL_ATTR_ODBC_VERSION, (SQLPOINTER)SQL_OV_ODBC3, 0);
        SQLAllocHandle(SQL_HANDLE_DBC, env, &dbc);
        std::string cs = "Driver={ODBC Driver 17 for SQL Server};Server=" + server + ";Database=master;UID=" + login +
                         ";PWD={" + password + "};";
        SQLRETURN r = SQLDriverConnectA(dbc, nullptr, (SQLCHAR *)cs.c_str(), SQL_NTS, nullptr, 0, nullptr, SQL_DRIVER_NOPROMPT);
        SecureZeroMemory(&cs[0], cs.size());
        if (!SQL_SUCCEEDED(r))
            Die("marker connection failed: %s", Diag(SQL_HANDLE_DBC, dbc).c_str());
        std::string inst = Query1("SELECT CAST(SERVERPROPERTY('InstanceName') AS varchar(128))");
        if (_stricmp(inst.c_str(), kTargetInstance))
            Die("connected instance is '%s', not %s: refusing", inst.c_str(), kTargetInstance);
        on = true;
    }
    std::string Query1(const char *sql)
    {
        SQLHSTMT st;
        SQLAllocHandle(SQL_HANDLE_STMT, dbc, &st);
        std::string res;
        if (SQL_SUCCEEDED(SQLExecDirectA(st, (SQLCHAR *)sql, SQL_NTS)) && SQL_SUCCEEDED(SQLFetch(st)))
        {
            char buf[256] = "";
            SQLLEN ind = 0;
            if (SQL_SUCCEEDED(SQLGetData(st, 1, SQL_C_CHAR, buf, sizeof(buf), &ind)) && ind > 0)
                res = buf;
        }
        SQLFreeHandle(SQL_HANDLE_STMT, st);
        return res;
    }
    void Mark(const std::string &text)
    {
        if (!on)
            return;
        // Marker text only contains [A-Za-z0-9:._-] (case ids and the tag are validated).
        // A marker that does not come back exactly would leave the SQL capture unsplittable: abort.
        std::string want = "cmpdll:" + text;
        std::string sql = "SELECT '" + want + "'";
        if (Query1(sql.c_str()) != want)
            Die("marker query failed (%s): aborting the run", text.c_str());
    }
    // Row count of one table for "expect_rows" (006-02), sent outside the case markers. Same
    // source as instance.py snapshot (partition row counts). The exact text is recognised and
    // dropped by instance.py capture-stop (ROWS_PROBE_RX). Parts are [A-Za-z0-9_] only (checked
    // by the caller). Returns -1 when the table does not exist (no error is raised).
    long long Rows(const std::string &db, const std::string &schema, const std::string &table)
    {
        std::string sql = "SELECT /*cmpdll-rows*/ CAST(SUM(p.rows) AS varchar(20)) FROM [" + db +
                          "].sys.partitions p WHERE p.object_id = OBJECT_ID(N'[" + db + "].[" + schema + "].[" + table +
                          "]') AND p.index_id IN (0, 1)";
        std::string r = Query1(sql.c_str());
        return r.empty() ? -1 : _atoi64(r.c_str());
    }
    void Close()
    {
        if (dbc != SQL_NULL_HDBC)
        {
            SQLDisconnect(dbc);
            SQLFreeHandle(SQL_HANDLE_DBC, dbc);
        }
        if (env != SQL_NULL_HENV)
            SQLFreeHandle(SQL_HANDLE_ENV, env);
        dbc = SQL_NULL_HDBC;
        env = SQL_NULL_HENV;
        on = false;
    }
};

// ===========================================================================
// Log capture: bytes appended to files under the log folder during one call
// ===========================================================================
static void ListFiles(const std::string &root, const std::string &rel, std::map<std::string, ULONGLONG> &out)
{
    WIN32_FIND_DATAA fd;
    std::string dir = rel.empty() ? root : root + "\\" + rel;
    HANDLE h = FindFirstFileA((dir + "\\*").c_str(), &fd);
    if (h == INVALID_HANDLE_VALUE)
        return;
    do
    {
        std::string n = fd.cFileName;
        if (n == "." || n == "..")
            continue;
        std::string r = rel.empty() ? n : rel + "\\" + n;
        if (fd.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY)
            ListFiles(root, r, out);
        else
            out[r] = ((ULONGLONG)fd.nFileSizeHigh << 32) | fd.nFileSizeLow;
    } while (FindNextFileA(h, &fd));
    FindClose(h);
}

struct LogChunk
{
    std::string file;
    std::vector<std::string> lines;
};

static std::vector<LogChunk> CollectLogs(const std::string &root, const std::map<std::string, ULONGLONG> &before)
{
    std::map<std::string, ULONGLONG> after;
    ListFiles(root, "", after);
    std::vector<LogChunk> res;
    for (auto &kv : after)
    {
        ULONGLONG from = 0;
        auto it = before.find(kv.first);
        if (it != before.end())
            from = it->second;
        if (kv.second <= from)
            continue;
        HANDLE h = CreateFileA((root + "\\" + kv.first).c_str(), GENERIC_READ,
                               FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, 0, nullptr);
        if (h == INVALID_HANDLE_VALUE)
            continue;
        LARGE_INTEGER off;
        off.QuadPart = (LONGLONG)from;
        SetFilePointerEx(h, off, nullptr, FILE_BEGIN);
        std::string data((size_t)(kv.second - from), '\0');
        DWORD got = 0;
        ReadFile(h, &data[0], (DWORD)data.size(), &got, nullptr);
        CloseHandle(h);
        data.resize(got);
        LogChunk c;
        c.file = kv.first;
        size_t s = 0;
        while (s < data.size())
        {
            size_t e = data.find('\n', s);
            std::string line = data.substr(s, e == std::string::npos ? std::string::npos : e - s);
            if (!line.empty() && line.back() == '\r')
                line.pop_back();
            c.lines.push_back(RedactText(line));
            if (e == std::string::npos)
                break;
            s = e + 1;
        }
        res.push_back(std::move(c));
    }
    return res;
}

// ===========================================================================
// Calling an export
// ===========================================================================
static const int kMaxDwords = 32;
static const size_t kCanary = 16;

typedef unsigned __int64 (__cdecl *PFN_Generic)(
    DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD,
    DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD, DWORD);

// cdecl: the caller pops, so passing more DWORDs than the export reads is harmless.
static int CallGuarded(FARPROC fn, const DWORD *a, unsigned __int64 *ret, DWORD *exc)
{
    __try
    {
        *ret = ((PFN_Generic)fn)(a[0], a[1], a[2], a[3], a[4], a[5], a[6], a[7], a[8], a[9], a[10], a[11], a[12],
                                 a[13], a[14], a[15], a[16], a[17], a[18], a[19], a[20], a[21], a[22], a[23],
                                 a[24], a[25], a[26], a[27], a[28], a[29], a[30], a[31]);
        return 1;
    }
    __except (*exc = GetExceptionCode(), EXCEPTION_EXECUTE_HANDLER)
    {
        return 0;
    }
}

struct ArgBuf
{
    int index;
    std::string type;
    std::string view;
    std::string preset;
    std::vector<unsigned char> mem;   // size + canary
    size_t size;
    BYTE *page = nullptr;             // view ptr: write-watched page the DLL gets instead of mem
    bool written = false;
    ~ArgBuf() { if (page) VirtualFree(page, 0, MEM_RELEASE); }
};

static bool ValidId(const std::string &s)
{
    if (s.empty() || s.size() > 64)
        return false;
    for (char c : s)
        if (!isalnum((unsigned char)c) && c != '-' && c != '_' && c != '.')
            return false;
    return true;
}

static void FillBuf(ArgBuf &b, const JVal &arg)
{
    const JVal *fields = arg.get("fields");
    if (!fields || fields->kind != JVal::Arr)
        return;
    for (auto &f : fields->a)
    {
        size_t off = (size_t)f.num("off", -1);
        if (off >= b.size)
            Die("field offset outside buffer");
        if (const JVal *v = f.get("str"))
        {
            size_t n = v->s.size();
            if (off + n > b.size)
                Die("field string outside buffer");
            memcpy(&b.mem[off], v->s.data(), n);   // NUL comes from the zero fill
        }
        else if (const JVal *v = f.get("i32"))
        {
            if (off + 4 > b.size)
                Die("field outside buffer");
            long long x = (long long)v->n;
            DWORD d = (DWORD)(x & 0xFFFFFFFF);
            memcpy(&b.mem[off], &d, 4);
        }
        else
            Die("unknown field kind");
    }
}

// ---------------------------------------------------------------------------
// 006-02 per-case helpers
// ---------------------------------------------------------------------------
// Templates {YYMM} {YY} {MM} {YYYYMMDD} from the local clock at the time of the call (the clock
// the DLL uses for its month tables). Same names as instance.py fill_templates.
static std::string FillTemplates(std::string s)
{
    time_t now = time(nullptr);
    struct tm lt;
    localtime_s(&lt, &now);
    char yymm[8], yy[4], mm[4], ymd[12];
    sprintf(yymm, "%02d%02d", lt.tm_year % 100, lt.tm_mon + 1);
    sprintf(yy, "%02d", lt.tm_year % 100);
    sprintf(mm, "%02d", lt.tm_mon + 1);
    sprintf(ymd, "%04d%02d%02d", lt.tm_year + 1900, lt.tm_mon + 1, lt.tm_mday);
    const std::pair<const char *, const char *> subst[] = { { "{YYMM}", yymm }, { "{YY}", yy }, { "{MM}", mm }, { "{YYYYMMDD}", ymd } };
    for (auto &p : subst)
    {
        size_t pos;
        while ((pos = s.find(p.first)) != std::string::npos)
            s.replace(pos, strlen(p.first), p.second);
    }
    return s;
}

static bool NamePart(const std::string &s)
{
    if (s.empty() || s.size() > 128)
        return false;
    for (char c : s)
        if (!isalnum((unsigned char)c) && c != '_')
            return false;
    return true;
}

// "DB.Table" or "DB.schema.Table" (templates filled) -> parts; Die on anything else.
static void SplitTable(const std::string &key, std::string &db, std::string &schema, std::string &table)
{
    std::string k = FillTemplates(key);
    size_t a = k.find('.'), b = k.find('.', a == std::string::npos ? a : a + 1);
    if (a == std::string::npos)
        Die("expect_rows key '%s': expected DB.Table or DB.schema.Table", key.c_str());
    db = k.substr(0, a);
    if (b == std::string::npos) { schema = "dbo"; table = k.substr(a + 1); }
    else { schema = k.substr(a + 1, b - a - 1); table = k.substr(b + 1); }
    if (!NamePart(db) || !NamePart(schema) || !NamePart(table))
        Die("expect_rows key '%s': bad name", key.c_str());
    if (!_stricmp(db.c_str(), "account"))
        Die("expect_rows key '%s': database `account` is never touched (K001)", key.c_str());
}

static std::string SystemTimeText(const unsigned char *m)
{
    const WORD *w = (const WORD *)m;   // wYear wMonth wDayOfWeek wDay wHour wMinute wSecond wMilliseconds
    char b[64];
    sprintf(b, "%04u-%02u-%02u %02u:%02u:%02u.%03u dow=%u", w[0], w[1], w[3], w[4], w[5], w[6], w[7], w[2]);
    return b;
}

// stdout of the DLL's own CRT (msvcr70 for an original, ucrtbase for a rebuilt), redirected to a
// file for one call with that CRT's _dup / _dup2 (a later SetStdHandle would not reach the CRT).
struct StdoutCapture
{
    int (__cdecl *dup)(int) = nullptr;
    int (__cdecl *dup2)(int, int) = nullptr;
    int (__cdecl *open)(const char *, int, ...) = nullptr;
    int (__cdecl *close)(int) = nullptr;
    int (__cdecl *flushall)(void) = nullptr;
    int saved = -1;
    std::string path, error;

    bool Begin(const std::string &crtName, const std::string &file)
    {
        HMODULE crt = GetModuleHandleA(crtName.c_str());
        if (!crt) { error = crtName + " not loaded"; return false; }
        *(FARPROC *)&dup = ::GetProcAddress(crt, "_dup");
        *(FARPROC *)&dup2 = ::GetProcAddress(crt, "_dup2");
        *(FARPROC *)&open = ::GetProcAddress(crt, "_open");
        *(FARPROC *)&close = ::GetProcAddress(crt, "_close");
        *(FARPROC *)&flushall = ::GetProcAddress(crt, "_flushall");
        if (!dup || !dup2 || !open || !close || !flushall) { error = crtName + ": CRT io functions not found"; return false; }
        path = file;
        fflush(stdout);
        flushall();
        saved = dup(1);
        int fd = open(path.c_str(), 0x0001 | 0x0100 | 0x0200 | 0x8000, 0x0080 | 0x0100);   // O_WRONLY|O_CREAT|O_TRUNC|O_BINARY
        if (saved < 0 || fd < 0) { error = "cannot open the capture file"; if (fd >= 0) close(fd); return false; }
        if (dup2(fd, 1) != 0) { error = "_dup2 failed"; close(fd); return false; }
        close(fd);
        return true;
    }
    std::string End()
    {
        std::string text;
        if (saved >= 0)
        {
            flushall();
            dup2(saved, 1);
            close(saved);
            saved = -1;
            ReadFileAll(path, text);
            DeleteFileA(path.c_str());
        }
        return text;
    }
};

// Per-case watchdog (nit 12): after "timeout" seconds (default 60) the runner records the case as
// timed out, records the cases not run, sends the outstanding markers, closes the output and
// exits 0, so the run is compared (a timeout is a DIFF) and run.sh still stops the instance.
struct RunState
{
    HANDLE out = INVALID_HANDLE_VALUE;
    int nOut = 0;
    std::vector<const JVal *> cases;   // this DLL's cases, in file order
    size_t cur = 0;
    Marker *mk = nullptr;
    std::string side, logRoot, outPath;
    HANDLE done = nullptr;
    DWORD ms = 0;
    volatile LONG state = 0;           // 0 running, 1 finished, 2 timed out
} g_run;

static void OutWrite(const std::string &s)
{
    DWORD w = 0;
    if (!WriteFile(g_run.out, s.data(), (DWORD)s.size(), &w, nullptr) || w != s.size())
    {
        static const char msg[] = "dll-runner: writing the output failed\n";
        WriteFile(GetStdHandle(STD_ERROR_HANDLE), msg, sizeof(msg) - 1, &w, nullptr);
        TerminateProcess(GetCurrentProcess(), 2);
    }
}

static void WriteCaseJson(const std::string &r)
{
    OutWrite(std::string(g_run.nOut ? ",\n" : "") + r);
    g_run.nOut++;
}

// Review fix 4: stub requests that were not inside a case's window (read before a case started, or
// after the last case) are kept, never dropped: "stray_wire" in the output trailer, a DIFF in compare.py.
static std::vector<std::string> g_strayWire;

static std::string TrailerJson()
{
    for (auto &w : ReadStubWire())   // late requests after the last case
        g_strayWire.push_back(w);
    std::string s = "\n  ],\n  \"stray_wire\": [";
    for (size_t i = 0; i < g_strayWire.size(); i++)
        s += (i ? ", " : "") + g_strayWire[i];
    return s + "]}\n";
}

static DWORD WINAPI WatchdogThread(LPVOID)
{
    if (WaitForSingleObject(g_run.done, g_run.ms) == WAIT_OBJECT_0)
        return 0;
    if (InterlockedCompareExchange(&g_run.state, 2, 0) != 0)
        return 0;
    const JVal &c = *g_run.cases[g_run.cur];
    std::string id = c.str("id");
    char num[64];
    sprintf(num, ", \"timeout\": %lu}", g_run.ms / 1000);
    g_run.mk->Mark(g_run.side + ":" + id + ":end");
    WriteCaseJson("    {\"id\": " + JsonEsc(id) + ", \"export\": " + JsonEsc(c.str("export")) + num);
    for (size_t j = g_run.cur + 1; j < g_run.cases.size(); j++)
    {
        std::string jid = g_run.cases[j]->str("id");
        g_run.mk->Mark(g_run.side + ":" + jid + ":begin");
        g_run.mk->Mark(g_run.side + ":" + jid + ":end");
        WriteCaseJson("    {\"id\": " + JsonEsc(jid) + ", \"export\": " + JsonEsc(g_run.cases[j]->str("export")) +
                      ", \"error\": " + JsonEsc("not run: case " + id + " timed out") + "}");
    }
    OutWrite(TrailerJson());
    CloseHandle(g_run.out);
    std::string msg = "dll-runner: case " + id + " timed out after " + std::to_string(g_run.ms / 1000) +
                      " s; remaining cases recorded as not run -> " + g_run.outPath + "\n";
    DWORD w = 0;
    WriteFile(GetStdHandle(STD_ERROR_HANDLE), msg.data(), (DWORD)msg.size(), &w, nullptr);
    DeleteConf();
    RemoveTree(g_run.logRoot);
    TerminateProcess(GetCurrentProcess(), 0);
    return 0;
}

static void ReleaseGuarded(void *p, DWORD *exc)
{
    __try
    {
        ((IUnknown *)p)->Release();
    }
    __except (*exc = GetExceptionCode(), EXCEPTION_EXECUTE_HANDLER)
    {
    }
}

static std::string g_crtName;   // CRT of the DLL under test, for stdout capture

static std::string RunCase(HMODULE h, const JVal &c, const std::string &logRoot, Marker &mk, const std::string &side)
{
    std::string id = c.str("id");
    std::string exportName = c.str("export");
    if (!ValidId(id))
        Die("bad case id '%s' (allowed: A-Z a-z 0-9 - _ ., max 64)", id.c_str());
    const JVal *args = c.get("args");
    std::vector<std::unique_ptr<ArgBuf>> bufs;
    DWORD a[kMaxDwords] = { 0 };
    int na = 0;
    if (args && args->kind == JVal::Arr)
    {
        int idx = 0;
        for (auto &arg : args->a)
        {
            std::string t = arg.str("type");
            if (na >= kMaxDwords - 2)
                Die("%s: too many arguments", id.c_str());
            if (t == "int" || t == "time32")
            {
                long long x = arg.num("value");
                a[na++] = (DWORD)(x & 0xFFFFFFFF);
            }
            else if (t == "i64")
            {
                long long x = arg.num("value");
                a[na++] = (DWORD)(x & 0xFFFFFFFF);
                a[na++] = (DWORD)((unsigned long long)x >> 32);
            }
            else if (t == "null")
            {
                a[na++] = 0;
            }
            else if (t == "raw")
            {
                const JVal *dw = arg.get("dwords");
                if (!dw || dw->kind != JVal::Arr)
                    Die("%s: raw needs dwords", id.c_str());
                for (auto &d : dw->a)
                {
                    if (na >= kMaxDwords)
                        Die("%s: too many arguments", id.c_str());
                    a[na++] = (DWORD)((long long)d.n & 0xFFFFFFFF);
                }
            }
            else if (t == "str" || t == "out" || t == "buf")
            {
                auto b = std::make_unique<ArgBuf>();
                b->index = idx;
                b->type = t;
                b->view = arg.str("view");
                b->preset = arg.str("preset");
                if (!b->view.empty() && b->view != "i32" && b->view != "ptr")
                    Die("%s: argument %d: view must be i32 or ptr", id.c_str(), idx);
                if (!b->preset.empty() && (b->preset != "SYSTEMTIME" || t != "buf"))
                    Die("%s: argument %d: only buf has a preset, and only SYSTEMTIME", id.c_str(), idx);
                std::string init = t == "str" ? arg.str("value") : arg.str("init");
                size_t size = (size_t)arg.num("size", b->preset == "SYSTEMTIME" ? 16 : 0);
                if (b->preset == "SYSTEMTIME" && size < 16)
                    Die("%s: argument %d: SYSTEMTIME needs 16 bytes", id.c_str(), idx);
                if (b->view == "ptr" && size < 4)
                    Die("%s: argument %d: view ptr needs 4 bytes", id.c_str(), idx);
                // Review fix 7: a ptr buffer starts as zeros only (Release must never run on cases-file bytes).
                if (b->view == "ptr" && (t != "out" || !init.empty() || arg.get("fields") || !b->preset.empty()))
                    Die("%s: argument %d: view ptr only on an out buffer without init / fields / preset", id.c_str(), idx);
                if (t == "buf" && init.size() > size)
                    Die("%s: argument %d: init longer than size", id.c_str(), idx);
                if (size == 0)
                    size = t == "str" ? init.size() + 1 : 0;
                if (size == 0)
                    Die("%s: argument %d needs a size", id.c_str(), idx);
                if (init.size() + 1 > size && t != "buf")
                    Die("%s: argument %d: initial text longer than size", id.c_str(), idx);
                b->size = size;
                b->mem.assign(size + kCanary, 0);
                memset(&b->mem[size], 0xCD, kCanary);
                memcpy(&b->mem[0], init.data(), init.size());
                if (t == "buf")
                    FillBuf(*b, arg);
                if (b->preset == "SYSTEMTIME" && arg.get("time"))
                {
                    // "time": "YYYY-MM-DD hh:mm:ss[.mmm]" -> SYSTEMTIME (wDayOfWeek computed).
                    SYSTEMTIME st = {};
                    unsigned y, mo, d, hh, mi, ss, ms = 0;
                    std::string tv = arg.str("time");
                    if (sscanf(tv.c_str(), "%u-%u-%u %u:%u:%u.%u", &y, &mo, &d, &hh, &mi, &ss, &ms) < 6)
                        Die("%s: argument %d: bad SYSTEMTIME time '%s'", id.c_str(), idx, tv.c_str());
                    st.wYear = (WORD)y; st.wMonth = (WORD)mo; st.wDay = (WORD)d; st.wHour = (WORD)hh;
                    st.wMinute = (WORD)mi; st.wSecond = (WORD)ss; st.wMilliseconds = (WORD)ms;
                    FILETIME ft;
                    if (!SystemTimeToFileTime(&st, &ft) || !FileTimeToSystemTime(&ft, &st))
                        Die("%s: argument %d: invalid SYSTEMTIME '%s'", id.c_str(), idx, tv.c_str());
                    memcpy(&b->mem[0], &st, 16);
                }
                // Review fix 1: the IP allow-list on the assembled bytes (init + fields + preset), so an
                // address cannot be put together from pieces. Any non-digit, non-dot byte (NUL too)
                // separates tokens, as for the DLL reading a C string.
                {
                    std::string bad = FirstBadIp(std::string((const char *)&b->mem[0], b->size));
                    if (!bad.empty())
                        Die("case '%s': argument %d: IP-like value outside the allow-list (127.0.0.0/8, 192.0.2.0/24, "
                            "198.51.100.0/24, 203.0.113.0/24) in the assembled buffer: refused", id.c_str(), idx);
                }
                if (b->view == "ptr")
                {
                    // Review fix 7: own write-watched page, so "the DLL wrote NULL" and "the DLL did not
                    // write" are told apart (GetWriteWatch after the call).
                    b->page = (BYTE *)VirtualAlloc(nullptr, 4096, MEM_RESERVE | MEM_COMMIT | MEM_WRITE_WATCH, PAGE_READWRITE);
                    if (!b->page)
                        Die("%s: argument %d: VirtualAlloc (write watch) failed (%lu)", id.c_str(), idx, GetLastError());
                    memcpy(b->page, &b->mem[0], b->size + kCanary);
                    a[na++] = (DWORD)(size_t)b->page;
                }
                else
                    a[na++] = (DWORD)(size_t)&b->mem[0];
                bufs.push_back(std::move(b));
            }
            else
                Die("%s: unknown argument type '%s'", id.c_str(), t.c_str());
            idx++;
        }
    }

    FARPROC fn = GetProcAddress(h, exportName.c_str());
    std::string o = "    {\"id\": " + JsonEsc(id) + ", \"export\": " + JsonEsc(exportName);
    if (!fn)
    {
        // Markers still go out, so the SQL capture keeps one begin/end pair per case.
        mk.Mark(side + ":" + id + ":begin");
        mk.Mark(side + ":" + id + ":end");
        return o + ", \"error\": \"export not found\"}";
    }

    // expect_rows: row count of each listed table, before the begin marker and after the end marker.
    struct RowsProbe { std::string key, db, schema, table; long long before = -1, after = -1; };
    std::vector<RowsProbe> rows;
    if (const JVal *er = c.get("expect_rows"))
        for (auto &kv : er->o)
        {
            RowsProbe r;
            r.key = kv.first;
            SplitTable(kv.first, r.db, r.schema, r.table);
            if (mk.on)
                r.before = mk.Rows(r.db, r.schema, r.table);
            rows.push_back(r);
        }

    SetCaseHttp(c.str("http"));
    for (auto &w : ReadStubWire())   // logged before this case began (a late request): kept as stray
        g_strayWire.push_back(w);
    long long tmo = c.num("timeout", 60);
    if (tmo < 1 || tmo > 3600)
        Die("%s: timeout must be 1..3600 seconds", id.c_str());
    bool wantStdout = c.get("stdout") && c.get("stdout")->kind == JVal::Bool && c.get("stdout")->b;

    std::map<std::string, ULONGLONG> before;
    ListFiles(logRoot, "", before);
    mk.Mark(side + ":" + id + ":begin");
    StdoutCapture cap;
    bool capOk = false;
    if (wantStdout)
        capOk = cap.Begin(g_crtName, g_tmpDir + "\\stdout-capture.txt");
    // Watchdog armed only around the export call: the marker connection is then idle.
    g_run.ms = (DWORD)tmo * 1000;
    g_run.state = 0;
    ResetEvent(g_run.done);
    HANDLE wd = CreateThread(nullptr, 0, WatchdogThread, nullptr, 0, nullptr);
    if (!wd)
        Die("cannot start the watchdog thread");
    LARGE_INTEGER f, t0, t1;
    QueryPerformanceFrequency(&f);
    QueryPerformanceCounter(&t0);
    __time32_t startEpoch = _time32(nullptr);
    unsigned __int64 ret = 0;
    DWORD exc = 0;
    for (auto &b : bufs)
        if (b->page && ResetWriteWatch(b->page, 4096) != 0)
            Die("%s: ResetWriteWatch failed", id.c_str());
    int ok = CallGuarded(fn, a, &ret, &exc);
    QueryPerformanceCounter(&t1);
    __time32_t endEpoch = _time32(nullptr);
    if (InterlockedCompareExchange(&g_run.state, 1, 0) != 0)
        Sleep(INFINITE);   // the watchdog fired first: it finishes the output and ends the process
    SetEvent(g_run.done);
    WaitForSingleObject(wd, INFINITE);
    CloseHandle(wd);
    for (auto &b : bufs)
        if (b->page)
        {
            PVOID hits[1];
            ULONG_PTR n = 1;
            DWORD gran = 0;
            if (GetWriteWatch(0, b->page, 4096, hits, &n, &gran) != 0)
                Die("%s: GetWriteWatch failed", id.c_str());
            b->written = n > 0;
            memcpy(&b->mem[0], b->page, b->size + kCanary);
        }
    std::string captured = wantStdout && capOk ? cap.End() : "";
    mk.Mark(side + ":" + id + ":end");
    for (auto &r : rows)
        if (mk.on)
            r.after = mk.Rows(r.db, r.schema, r.table);
    std::vector<LogChunk> logs = CollectLogs(logRoot, before);
    std::vector<std::string> wire = ReadStubWire();
    std::vector<std::string> calls = g_netCalls;
    g_netCalls.clear();
    SetCaseHttp("");
    VerifyNetHooks();

    char num[128];
    if (ok)
    {
        sprintf(num, ", \"ret\": %d", (int)(DWORD)ret);
        o += num;
        if (c.str("ret") == "i64")
        {
            sprintf(num, ", \"ret64\": %lld", (long long)ret);
            o += num;
        }
        o += ", \"exception\": null";
    }
    else
    {
        sprintf(num, ", \"ret\": null, \"exception\": \"0x%08lX\"", exc);
        o += num;
    }
    sprintf(num, ", \"elapsed_ms\": %.1f, \"t_start\": %ld, \"t_end\": %ld",
            (double)(t1.QuadPart - t0.QuadPart) * 1000.0 / (double)f.QuadPart, (long)startEpoch, (long)endEpoch);
    o += num;
    o += ",\n      \"buffers\": [";
    bool first = true;
    for (auto &b : bufs)
    {
        const unsigned char *m = b->mem.data();
        bool overflow = false;
        for (size_t i = 0; i < kCanary; i++)
            if (m[b->size + i] != 0xCD)
                overflow = true;
        size_t tl = strnlen((const char *)m, b->size);
        std::string text((const char *)m, tl);
        o += first ? "\n" : ",\n";
        first = false;
        sprintf(num, "        {\"arg\": %d, \"type\": ", b->index);
        std::string hex = RedactHex(m, b->size);
        if (b->view == "ptr")
        {
            // A COM interface pointer (e.g. ConnectSQLDB_Item's _ConnectionPtr): only NULL / non-NULL
            // is compared; the value never reaches the output. A non-NULL pointer is released.
            void *p = *(void **)m;
            text.clear();
            hex.replace(0, 8, "pppppppp");
            // "<NOT WRITTEN>": the DLL did not touch the page (write watch); the value is the initial 0
            // and is never released. "<NULL>": the DLL wrote, and the pointer is NULL.
            o += num + JsonEsc(b->type) + ", \"text\": \"\", \"ptr\": " +
                 (!b->written ? "\"<NOT WRITTEN>\"" : p ? "\"<PTR>\"" : "\"<NULL>\"");
            if (p && b->written)
            {
                DWORD rexc = 0;
                ReleaseGuarded(p, &rexc);
                if (rexc)
                {
                    sprintf(num, ", \"release_exception\": \"0x%08lX\"", rexc);
                    o += num;
                }
            }
        }
        else
            o += num + JsonEsc(b->type) + ", \"text\": " + JsonEsc(RedactText(text));
        if (b->view == "i32" && b->size >= 4)
        {
            sprintf(num, ", \"i32\": %d", *(const int *)m);
            o += num;
        }
        if (b->preset == "SYSTEMTIME")
            o += ", \"systemtime\": " + JsonEsc(SystemTimeText(m));
        o += ", \"hex\": " + JsonEsc(hex);
        o += overflow ? ", \"overflow\": true}" : ", \"overflow\": false}";
    }
    o += first ? "]" : "\n      ]";
    o += ",\n      \"log\": [";
    first = true;
    for (auto &lc : logs)
    {
        o += first ? "\n" : ",\n";
        first = false;
        o += "        {\"file\": " + JsonEsc(lc.file) + ", \"lines\": [";
        for (size_t i = 0; i < lc.lines.size(); i++)
            o += (i ? ", " : "") + JsonEsc(lc.lines[i]);
        o += "]}";
    }
    o += first ? "]" : "\n      ]";
    if (!c.str("http").empty() || !calls.empty() || !wire.empty())
    {
        o += ",\n      \"http\": {\"mode\": " + JsonEsc(c.str("http")) + ", \"stub\": " +
             (g_stubPort200 ? "true" : "false") + ", \"calls\": [";
        for (size_t i = 0; i < calls.size(); i++)
            o += (i ? ",\n        " : "\n        ") + calls[i];
        o += "], \"wire\": [";
        for (size_t i = 0; i < wire.size(); i++)
            o += (i ? ",\n        " : "\n        ") + wire[i];
        o += "]}";
    }
    if (wantStdout)
        o += capOk ? ",\n      \"stdout\": " + JsonEsc(RedactText(captured))
                   : ",\n      \"stdout\": null, \"stdout_error\": " + JsonEsc(cap.error);
    if (!rows.empty())
    {
        o += ",\n      \"rows\": {";
        for (size_t i = 0; i < rows.size(); i++)
        {
            const RowsProbe &r = rows[i];
            o += (i ? ", " : "") + JsonEsc(r.key) + ": {\"table\": " + JsonEsc(r.db + "." + r.schema + "." + r.table);
            if (mk.on)
                o += ", \"before\": " + (r.before < 0 ? std::string("null") : std::to_string(r.before)) +
                     ", \"after\": " + (r.after < 0 ? std::string("null") : std::to_string(r.after)) + "}";
            else
                o += ", \"before\": null, \"after\": null, \"unavailable\": \"no database (no markers)\"}";
        }
        o += "}";
    }
    o += "}";
    return o;
}

// ===========================================================================
// main
// ===========================================================================
static std::string ReadSecret(const std::string &path)
{
    std::string s;
    if (!ReadFileAll(path, s))
        Die("cannot read the secret file");
    while (!s.empty() && (s.back() == '\n' || s.back() == '\r' || s.back() == ' '))
        s.pop_back();
    if (s.size() < 16 || s.size() > 64)
        Die("secret file: unexpected length");
    for (char c : s)
        if (!isalnum((unsigned char)c) && c != '-' && c != '_' && c != '.')
            Die("secret file: unexpected character");
    return s;
}

static int PatchCheck(const std::string &dllPath, bool corruptTest)
{
    std::string name = BaseName(dllPath);
    const OrigLayout *L = nullptr;
    if (!_strnicmp(name.c_str(), "Database", 8)) L = &kOrigDatabase;
    else if (!_strnicmp(name.c_str(), "Clan", 4)) L = &kOrigClan;
    else Die("patch-check: file name must start with Database or Clan");
    std::string before;
    if (!ReadFileAll(dllPath, before))
        Die("cannot read %s", dllPath.c_str());
    MakeTempDir();
    std::string srvDir = DirOf(dllPath);
    std::string dllName = std::string(L->dll) + ".dll";
    CopyInto(dllPath, dllName);
    // Runtime of the original (VC7). Missing next to the DLL (e.g. a rebuilt DLL used to show the
    // mismatch refusal): skipped.
    for (const char *dep : { "msvcr70.dll", "mfc70.dll" })
        if (GetFileAttributesA((srvDir + "\\" + dep).c_str()) != INVALID_FILE_ATTRIBUTES)
            CopyInto(srvDir + "\\" + dep, dep);
    SetDllDirectoryA(g_tmpDir.c_str());
    HMODULE h = LoadLibraryA((g_tmpDir + "\\" + dllName).c_str());
    if (!h)
        Die("LoadLibrary failed (%lu)", GetLastError());
    printf("patch-check %s: loaded at %p (preferred %08lX)\n", L->dll, (void *)h, kImageBase);
    if (corruptTest)
    {
        // Self-test of the refusal: change one byte of the in-memory format string (never on disk);
        // ConfigureOriginal must then refuse before writing anything.
        BYTE *p = (BYTE *)Va(h, L->fmtVa);
        DWORD old = 0, tmp = 0;
        if (VirtualProtect(p, 1, PAGE_READWRITE, &old))
        {
            p[0] ^= 0x20;
            VirtualProtect(p, 1, old, &tmp);
            printf("  corrupt-format-test: flipped one in-memory byte of the format string; expecting a refusal\n");
        }
    }
    // No connection is made in this mode: dummy, non-secret values.
    std::string logDir = g_tmpDir + "\\Logs";
    CreateDirectoryA(logDir.c_str(), nullptr);
    std::vector<std::string> confLines;
    ConfigureOriginal(h, *L, kTarget, "patch_check_login", "patch-check-not-a-secret", "CmpServer", logDir, &confLines);
    printf("  config sets written and read back: OK\n");
    printf("  config ints (the rebuilt gets CountryCheck / PCCheck through database.conf, same values):\n");
    for (auto &l : confLines)
        printf("    %s\n", l.c_str());
    printf("  97-byte format string matched and patched in memory: OK (now ends with 'Data Source=%%s': %s)\n",
           strstr((const char *)Va(h, L->fmtVa), "Data Source=%s") ? "yes" : "no");
    printf("  log path redirected through the DLL's CString::SetString: OK\n");
    FreeLibrary(h);
    std::string copy, after;
    ReadFileAll(g_tmpDir + "\\" + dllName, copy);
    ReadFileAll(dllPath, after);
    bool same = copy == before && after == before;
    printf("  temp copy and source file byte-identical to the source before the run: %s\n", same ? "yes" : "NO");
    RemoveTree(g_tmpDir);
    return same ? 0 : 1;
}

// hook-test: load a DLL as for a run (no export is called, no SQL connection), install the
// network hooks, print the audit, then call the PATCHED SLOTS directly with no stub port:
// InternetOpenA must come back with a session opened DIRECT + OFFLINE, InternetConnectA must fail
// with ERROR_INTERNET_CANNOT_CONNECT and be recorded as refused, the module's GetProcAddress must
// answer the hooks, and every refusal stub (Winsock, urlmon) must refuse. The real InternetConnectA
// is never reached in this mode, and would not touch the network anyway (WinInet connects lazily).
static int HookTest(const std::string &side, const std::string &dllPath)
{
    std::string dllName = BaseName(dllPath);
    std::string kind = !_strnicmp(dllName.c_str(), "Database", 8) ? "Database" : !_strnicmp(dllName.c_str(), "Clan", 4) ? "Clan" : "";
    if (kind.empty() || (side != "original" && side != "rebuilt"))
        Die("hook-test <original|rebuilt> <Database*.dll|Clan*.dll>");
    MakeTempDir();
    std::string logDir = g_tmpDir + "\\Logs";
    CreateDirectoryA(logDir.c_str(), nullptr);
    CopyInto(dllPath, kind + ".dll");
    if (side == "original")
        for (const char *dep : { "msvcr70.dll", "mfc70.dll" })
            CopyInto(DirOf(dllPath) + "\\" + dep, dep);
    SetDllDirectoryA(g_tmpDir.c_str());
    HMODULE h = LoadLibraryA((g_tmpDir + "\\" + kind + ".dll").c_str());
    if (!h)
        Die("LoadLibrary failed (%lu)", GetLastError());
    if (side == "original")
        ConfigureOriginal(h, kind == "Database" ? kOrigDatabase : kOrigClan, kTarget, "hook_test_login",
                          "hook-test-not-a-secret", "CmpServer", kind == "Clan" ? logDir : logDir);
    InstallNetHooks();
    printf("hook-test %s %s: network import audit\n", side.c_str(), kind.c_str());
    for (auto &l : g_netAudit)
        printf("  %s\n", l.c_str());
    int bad = 0, tested = 0;
    SetCaseHttp("");   // no stub port: fail closed
    for (auto &s : g_slots)
    {
        void *v = *s.slot;
        g_netCalls.clear();
        if (v == (void *)H_InternetOpenA)
        {
            tested++;
            auto fn = (HINTERNET (WINAPI *)(LPCSTR, DWORD, LPCSTR, LPCSTR, DWORD))v;
            HINTERNET hs = fn("cmpdll-hook-test", INTERNET_OPEN_TYPE_PRECONFIG, nullptr, nullptr, 0);
            bool ok = hs && g_netCalls.size() == 1 && g_netCalls[0].find("INTERNET_FLAG_OFFLINE") != std::string::npos;
            printf("  call through %s: session %s, recorded %s -> %s\n", s.where.c_str(), hs ? "opened" : "NULL",
                   g_netCalls.empty() ? "nothing" : g_netCalls[0].c_str(), ok ? "PASS" : "FAIL");
            bad += !ok;
            g_netCalls.clear();
            if (hs)
                g_real.InternetCloseHandle(hs);
        }
        else if (v == (void *)H_InternetConnectA)
        {
            tested++;
            auto fn = (HINTERNET (WINAPI *)(HINTERNET, LPCSTR, INTERNET_PORT, LPCSTR, LPCSTR, DWORD, DWORD, DWORD_PTR))v;
            HINTERNET hs = g_real.InternetOpenA("cmpdll-hook-test", INTERNET_OPEN_TYPE_DIRECT, nullptr, nullptr, INTERNET_FLAG_OFFLINE);
            SetLastError(0);
            HINTERNET hc = fn(hs, "hook-test.invalid", 80, nullptr, nullptr, INTERNET_SERVICE_HTTP, 0, 1);
            DWORD le = GetLastError();
            bool ok = !hc && le == ERROR_INTERNET_CANNOT_CONNECT && g_netCalls.size() == 1 &&
                      g_netCalls[0].find("refused: fail-closed") != std::string::npos;
            printf("  call through %s: handle %s, error %lu, recorded %s -> %s\n", s.where.c_str(), hc ? "NON-NULL" : "NULL", le,
                   g_netCalls.empty() ? "nothing" : g_netCalls[0].c_str(), ok ? "PASS" : "FAIL");
            bad += !ok;
            if (hc)
                g_real.InternetCloseHandle(hc);
            if (hs)
                g_real.InternetCloseHandle(hs);
        }
        else if (v == (void *)H_GetProcAddress)
        {
            tested++;
            auto fn = (FARPROC (WINAPI *)(HMODULE, LPCSTR))v;
            bool ok = fn(g_real.wininet, "InternetConnectA") == (FARPROC)H_InternetConnectA &&
                      fn(g_real.wininet, "InternetOpenA") == (FARPROC)H_InternetOpenA &&
                      fn(g_real.wininet, "InternetOpenUrlA") == (FARPROC)R_InternetOpenUrlA &&
                      fn(g_real.wininet, "InternetCloseHandle") == ::GetProcAddress(g_real.wininet, "InternetCloseHandle") &&
                      fn(g_real.wininet, "InternetDial") == nullptr;
            // Review fix 5: Winsock by explicit allow-list; extra network DLLs refused entirely.
            HMODULE ws = LoadSystemDll("ws2_32.dll");
            HMODULE dns = LoadSystemDll("dnsapi.dll");
            HMODULE iph = LoadSystemDll("iphlpapi.dll");
            HMODULE msw = LoadSystemDll("mswsock.dll");
            bool ok2 = fn(ws, "getaddrinfo") == (FARPROC)R_getaddrinfo && fn(ws, "WSAIoctl") == nullptr &&
                       fn(ws, "gethostname") == nullptr && fn(ws, "socket") == ::GetProcAddress(ws, "socket") &&
                       fn(dns, "DnsQuery_A") == nullptr && fn(iph, "IcmpSendEcho") == nullptr &&
                       fn(msw, "AcceptEx") == nullptr;
            ok = ok && ok2;
            printf("  call through %s: hooks returned for InternetConnectA / InternetOpenA / InternetOpenUrlA, real "
                   "InternetCloseHandle, NULL for an unlisted name; ws2_32 getaddrinfo refusal, WSAIoctl / gethostname "
                   "NULL, socket real; dnsapi / iphlpapi / mswsock NULL -> %s\n", s.where.c_str(), ok ? "PASS" : "FAIL");
            bad += !ok;
        }
        else if (v == (void *)R_connect)
        {
            tested++;
            int r = ((int (WINAPI *)(UINT_PTR, const void *, int))v)((UINT_PTR)~0, nullptr, 0);
            bool ok = r == -1 && g_netCalls.size() == 1;
            printf("  call through %s: %d -> %s\n", s.where.c_str(), r, ok ? "PASS" : "FAIL");
            bad += !ok;
        }
        else if (v == (void *)R_gethostbyname)
        {
            tested++;
            void *r = ((void *(WINAPI *)(const char *))v)("hook-test.invalid");
            bool ok = !r && g_netCalls.size() == 1;
            printf("  call through %s: %s -> %s\n", s.where.c_str(), r ? "NON-NULL" : "NULL", ok ? "PASS" : "FAIL");
            bad += !ok;
        }
        else if (v == (void *)R_CreateURLMoniker)
        {
            tested++;
            void *out = (void *)1;
            HRESULT r = ((HRESULT (WINAPI *)(void *, LPCWSTR, void **))v)(nullptr, L"http://hook-test.invalid/", &out);
            bool ok = r == E_ACCESSDENIED && !out && g_netCalls.size() == 1;
            printf("  call through %s: hr 0x%08lX -> %s\n", s.where.c_str(), (unsigned long)r, ok ? "PASS" : "FAIL");
            bad += !ok;
        }
    }
    g_netCalls.clear();
    bool haveConnect = false;
    for (auto &s : g_slots)
        haveConnect |= *s.slot == (void *)H_InternetConnectA;
    printf("hook-test: %d slot call(s), %d failed%s\n", tested, bad,
           kind == "Database" && !haveConnect ? "; FAIL: no InternetConnectA slot found" : "");
    if (kind == "Database" && !haveConnect)
        bad++;
    fflush(stdout);
    // The DLL copy stays locked while loaded; the next runner start sweeps the folder.
    RemoveTree(logDir);
    TerminateProcess(GetCurrentProcess(), bad ? 1 : 0);
    return bad ? 1 : 0;
}

int main(int argc, char **argv)
{
    SetUnhandledExceptionFilter(CrashFilter);
    SetConsoleCtrlHandler(CtrlHandler, TRUE);
    atexit(Cleanup);
    if (argc >= 3 && !strcmp(argv[1], "patch-check"))
        return PatchCheck(argv[2], argc >= 4 && !strcmp(argv[3], "--corrupt-format-test"));
    if (argc == 4 && !strcmp(argv[1], "hook-test"))
        return HookTest(argv[2], argv[3]);
    if (argc == 4 && !strcmp(argv[1], "hmac-test"))
    {
        // Test vector check against instance.py (same HMAC for the GUID map). Dummy key only.
        printf("%s\n", HmacSha256Hex(argv[2], argv[3]).c_str());
        return 0;
    }
    if (argc < 6 || strcmp(argv[1], "run"))
    {
        fprintf(stderr, "usage:\n  dll-runner run <original|rebuilt> <dll path> <cases.json> <out.json> "
                        "--secret <file> [--tag <A|B>] [--guid-map <file>] [--server <name>] [--no-markers] "
                        "[--dll-filter <Database|Clan>] [--http-stub <ports file>]\n"
                        "  dll-runner patch-check <original dll path> [--corrupt-format-test]\n"
                        "  dll-runner hook-test <original|rebuilt> <dll path>\n"
                        "  dll-runner hmac-test <key> <text>\n");
        return 2;
    }
    std::string side = argv[2], dllPath = argv[3], casesPath = argv[4], outPath = argv[5];
    std::string secretPath, server = kTarget, dllFilter, tag;
    bool markers = true;
    for (int i = 6; i < argc; i++)
    {
        std::string a = argv[i];
        if (a == "--secret" && i + 1 < argc) secretPath = argv[++i];
        else if (a == "--server" && i + 1 < argc) server = argv[++i];
        else if (a == "--no-markers") markers = false;
        else if (a == "--dll-filter" && i + 1 < argc) dllFilter = argv[++i];
        else if (a == "--tag" && i + 1 < argc) tag = argv[++i];
        else if (a == "--guid-map" && i + 1 < argc) g_guidMapPath = argv[++i];
        else if (a == "--http-stub" && i + 1 < argc) LoadStub(argv[++i]);
        else Die("unknown option %s", a.c_str());
    }
    if (side != "original" && side != "rebuilt")
        Die("side must be original or rebuilt");
    if (markers && tag != "A" && tag != "B")
        Die("--tag A or --tag B is required with markers");
    // Marker side tag, checked by instance.py capture-stop: e.g. "A-original".
    std::string markSide = (tag.empty() ? std::string("X") : tag) + "-" + side;
    // Default-instance guard: only the comparison instance is accepted.
    if (!SameIgnoreCase(server, kTarget))
        Die("refusing server '%s': only %s is allowed (never the default instance)", server.c_str(), kTarget);
    if (secretPath.empty())
        Die("--secret <file> is required");
    g_secret = ReadSecret(secretPath);

    std::string text;
    if (!ReadFileAll(casesPath, text))
        Die("cannot read %s", casesPath.c_str());
    JParser jp{ text.data(), text.data() + text.size() };
    JVal root;
    if (!jp.parse(root) || root.kind != JVal::Obj)
        Die("cases file: JSON error: %s", jp.err.c_str());
    std::string serverName = "CmpServer";
    if (const JVal *cfg = root.get("config"))
    {
        if (cfg->kind != JVal::Obj)
            Die("cases file: \"config\" must be an object");
        serverName = cfg->str("server_name", "CmpServer");
        for (auto &kv : cfg->o)
        {
            if (kv.first == "server_name")
                continue;
            if (kv.first != "CountryCheck" && kv.first != "PCCheck")
                Die("cases file: config key '%s' is not supported (only server_name, CountryCheck, PCCheck: the "
                    "rebuilt reads no other config value)", kv.first.c_str());
            if (kv.second.kind != JVal::Num || kv.second.n != (double)(int)kv.second.n)
                Die("cases file: config %s must be an integer", kv.first.c_str());
            g_confOverride[kv.first] = (int)kv.second.n;
        }
    }
    for (char ch : serverName)
        if (ch == '\r' || ch == '\n' || ch == '[' || ch == ']')
            Die("bad server_name");

    std::string dllName = BaseName(dllPath);
    std::string kind = !_strnicmp(dllName.c_str(), "Database", 8) ? "Database" : !_strnicmp(dllName.c_str(), "Clan", 4) ? "Clan" : "";
    if (kind.empty())
        Die("DLL file name must start with Database or Clan");
    if (!dllFilter.empty() && dllFilter != kind)
        Die("--dll-filter %s does not match the DLL %s", dllFilter.c_str(), kind.c_str());

    // Validate the whole cases list before any DLL is loaded (review findings 2 and 7). Same rules
    // as instance.py capture-stop and compare.py: at least one case, every "dll" exactly Database or
    // Clan (no default), ids valid and unique across the whole file.
    const JVal *cases = root.get("cases");
    if (!cases || cases->kind != JVal::Arr || cases->a.empty())
        Die("cases file: no cases");
    std::vector<std::string> seen;
    for (auto &c : cases->a)
    {
        std::string id = c.str("id");
        if (!ValidId(id))
            Die("bad case id '%s' (allowed: A-Z a-z 0-9 - _ ., max 64)", id.c_str());
        for (auto &s : seen)
            if (s == id)
                Die("duplicate case id '%s'", id.c_str());
        seen.push_back(id);
        const JVal *dv = c.get("dll");
        if (!dv || dv->kind != JVal::Str || (dv->s != "Database" && dv->s != "Clan"))
            Die("case '%s': \"dll\" must be exactly \"Database\" or \"Clan\"", id.c_str());
        if (const JVal *args = c.get("args"))
        {
            CheckIpsIn(*args, id);
            // Review fix 1: the same check on each buffer as assembled (init + fields), before any DLL
            // is loaded; RunCase checks the final bytes again (incl. a SYSTEMTIME preset).
            int ai = 0;
            for (auto &arg : args->a)
            {
                std::string t = arg.str("type");
                if (t == "str" || t == "out" || t == "buf")
                {
                    std::string init = t == "str" ? arg.str("value") : arg.str("init");
                    size_t size = (size_t)arg.num("size", 0);
                    if (size == 0)
                        size = t == "str" ? init.size() + 1 : 16;
                    if (init.size() > size || size > (1u << 20))
                        Die("case '%s': argument %d: init longer than size, or size too large", id.c_str(), ai);
                    ArgBuf b;
                    b.size = size;
                    b.mem.assign(size + kCanary, 0);
                    memcpy(&b.mem[0], init.data(), init.size());
                    if (t == "buf")
                        FillBuf(b, arg);
                    std::string bad = FirstBadIp(std::string((const char *)&b.mem[0], b.size));
                    if (!bad.empty())
                        Die("case '%s': IP-like value outside the allow-list (127.0.0.0/8, 192.0.2.0/24, 198.51.100.0/24, "
                            "203.0.113.0/24) in the assembled argument %d: refused", id.c_str(), ai);
                }
                ai++;
            }
        }
        std::string rk = c.str("ret");
        if (c.get("ret") && rk != "i32" && rk != "i64")
            Die("case '%s': \"ret\" must be \"i32\" or \"i64\"", id.c_str());
        std::string hm = c.str("http");
        if (c.get("http") && hm != "200" && hm != "500" && hm != "refused")
            Die("case '%s': \"http\" must be \"200\", \"500\" or \"refused\"", id.c_str());
    }
    // Known GUIDs (case inputs, fixture): kept verbatim in the output.
    for (size_t st : FindGuids((const unsigned char *)text.data(), text.size()))
        g_fixtureGuids.push_back(LowerGuid((const unsigned char *)text.data() + st));
    LoadGuidMap();

    Marker mk;
    if (markers)
        mk.Open(server, kLogin, g_secret);   // refuses unless the instance is SQLEXPRESS2019

    MakeTempDir();
    std::string logRoot = g_tmpDir + "\\Logs";
    CreateDirectoryA(logRoot.c_str(), nullptr);
    std::string srvDir = DirOf(dllPath);
    CopyInto(dllPath, kind + ".dll");
    std::string dllLogPath = logRoot;
    if (side == "original")
    {
        CopyInto(srvDir + "\\msvcr70.dll", "msvcr70.dll");
        CopyInto(srvDir + "\\mfc70.dll", "mfc70.dll");
        if (kind == "Clan")
        {
            // Mirrors the rebuilt Clan.dll, which writes into <LogPath>\Clan.
            dllLogPath = logRoot + "\\Clan";
            CreateDirectoryA(dllLogPath.c_str(), nullptr);
        }
    }
    else
        WriteRebuiltConf(kind, server, kLogin, g_secret, serverName, logRoot);

    SetDllDirectoryA(g_tmpDir.c_str());
    std::map<std::string, ULONGLONG> none;
    HMODULE h = LoadLibraryA((g_tmpDir + "\\" + kind + ".dll").c_str());
    DWORD le = GetLastError();
    DeleteConf();   // rebuilt DLLs read database.conf only in DllMain
    if (!h)
        Die("LoadLibrary failed (%lu)", le);
    std::string confJson;
    if (side == "original")
    {
        ConfigureOriginal(h, kind == "Database" ? kOrigDatabase : kOrigClan, server, kLogin, g_secret, serverName, dllLogPath,
                          nullptr, &confJson);
        g_crtName = "msvcr70.dll";
    }
    else
    {
        g_crtName = "ucrtbase.dll";
        std::vector<std::string> ml;
        confJson = MeasureRebuiltConf(h, kind, g_tmpDir + "\\" + kind + ".dll", srvDir, ml);
        for (auto &l : ml)
            printf("  config %s\n", l.c_str());
    }
    std::string dllSha = FileSha256(g_tmpDir + "\\" + kind + ".dll");
    InstallNetHooks();   // before any export; see NetHooks
    std::vector<LogChunk> loadLogs = CollectLogs(logRoot, none);
    if (side == "rebuilt" && kind == "Database")
    {
        // The rebuilt logs the values it read from database.conf: they must be the ones written.
        for (auto &c : kConfInts)
            if (c.dll == kind && c.conf)
            {
                std::string want = std::string("DbConfig ") + c.conf + " " + std::to_string(ConfValue(c));
                bool found = false;
                for (auto &lc : loadLogs)
                    for (auto &l : lc.lines)
                        if (l.size() >= want.size() && l.compare(l.size() - want.size(), want.size(), want) == 0)
                            found = true;
                if (!found)
                    Die("rebuilt load log has no line ending '%s': config parity not shown", want.c_str());
            }
    }

    // Review fix 10: the output is written with WriteFile only (the watchdog thread finishes it while
    // the main thread may be inside the DLL; no CRT stdio lock involved).
    HANDLE out = CreateFileA(outPath.c_str(), GENERIC_WRITE, FILE_SHARE_READ, nullptr, CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (out == INVALID_HANDLE_VALUE)
        Die("cannot write %s", outPath.c_str());
    g_run.out = out;
    std::string hd = "{\"side\": " + JsonEsc(side) + ", \"dll\": " + JsonEsc(kind) + ", \"dll_file\": " + JsonEsc(dllName) +
                     ", \"server_name\": " + JsonEsc(serverName) + ",\n";
    hd += "  \"dll_sha256\": \"" + dllSha + "\",\n";
    hd += "  \"tmp_dir\": " + JsonEsc(g_tmpDir) + ", \"markers\": " + (markers ? "true" : "false") +
          ", \"marker_side\": " + JsonEsc(markSide) + ",\n";
    hd += "  \"config\": " + confJson + ", \"config_source\": " +
          (side == "original" ? "\"written and read back in the loaded image\"" : "\"measured in the loaded image (PDB addresses)\"") +
          ", \"http_stub\": " + (g_stubPort200 ? "true" : "false") + ",\n";
    hd += "  \"net_audit\": [";
    for (size_t i = 0; i < g_netAudit.size(); i++)
        hd += (i ? ", " : "") + JsonEsc(g_netAudit[i]);
    hd += "],\n  \"load_log\": [";
    for (size_t i = 0; i < loadLogs.size(); i++)
    {
        hd += std::string(i ? ", " : "") + "{\"file\": " + JsonEsc(loadLogs[i].file) + ", \"lines\": [";
        for (size_t j = 0; j < loadLogs[i].lines.size(); j++)
            hd += (j ? ", " : "") + JsonEsc(loadLogs[i].lines[j]);
        hd += "]}";
    }
    hd += "],\n  \"cases\": [\n";
    OutWrite(hd);
    g_run.mk = &mk;
    g_run.side = markSide;
    g_run.logRoot = logRoot;
    g_run.outPath = outPath;
    g_run.done = CreateEventA(nullptr, TRUE, FALSE, nullptr);
    for (auto &c : cases->a)
        if (c.str("dll") == kind)
            g_run.cases.push_back(&c);
    int crashed = 0;
    for (g_run.cur = 0; g_run.cur < g_run.cases.size(); g_run.cur++)
    {
        const JVal &c = *g_run.cases[g_run.cur];
        std::string r = RunCase(h, c, logRoot, mk, markSide);
        if (r.find("\"exception\": \"0x") != std::string::npos)
            crashed++;
        WriteCaseJson(r);
        printf("  %s %s %s done\n", side.c_str(), kind.c_str(), c.str("id").c_str());
    }
    int n = g_run.nOut;
    OutWrite(TrailerJson());
    CloseHandle(out);
    mk.Close();
    printf("dll-runner: %s %s: %d case(s), %d with an exception -> %s\n", side.c_str(), kind.c_str(), n, crashed, outPath.c_str());
    // The DLL logs may hold session GUIDs: delete them now. The DLL copy stays locked while loaded;
    // run.sh removes the rest of the temp folder (tmp_dir in the output) after this process ends.
    RemoveTree(logRoot);
    fflush(stdout);
    fflush(stderr);
    // Skip DLL detach code (ADO / MFC70 teardown) that is not under test and may block.
    // An exception inside an export is a recorded result, not a runner failure: exit 0.
    TerminateProcess(GetCurrentProcess(), 0);
    return 0;
}
