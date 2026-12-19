// test_conf.cpp - test harness for 007-01 (D014). Build and run: bash tools/test-conf/run.sh
//
//   test-conf read <workdir> [<database.conf.example>]
//       Tests source/SrcDll/Shared/DbConfig.cpp directly (standalone, without DLLs) across cases:
//       missing file, missing [Default], DB missing Database, invalid Auth, Auth=windows,
//       Auth=sql missing Password, 200-byte values, [Default] inheritance, disallowed chars,
//       quoted whitespace (Server=" "...), template file, BOM before '[' on line 1, uncreatable LogPath.
//   test-conf load <build/dll dir> <workdir> [--no-control]
//       Copies freshly built Database.dll / Clan.dll into a temp dir WITHOUT .conf, loads them,
//       calls a connecting export: must return error immediately, log error, load no SQL drivers,
//       and open no TCP connections. Also tests DLLs WITH .conf (GetPrivateProfileStringA in DllMain).
//       Control case (skip with --no-control): .conf pointing to tcp:127.0.0.1,1 (closed port)
//       to prove the SQL-module detector detects driver loads.
//
// Never prints passwords: prints lengths only. Also asserts test passwords never appear in logs.
// Exits 0 if all checks pass.
#define WIN32_LEAN_AND_MEAN
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <iphlpapi.h>
#include <stdio.h>
#include <stdarg.h>
#include <string.h>
#include <string>
#include <vector>
#include <fstream>
#include <sstream>
#include "../../source/SrcDll/Shared/DbConfig.h"

static int g_nFail = 0;
static int g_nPass = 0;
static std::string g_log;

static void Check(bool ok, const char *fmt, ...)
{
    char buf[1024];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(buf, sizeof(buf), fmt, ap);
    va_end(ap);
    printf("  [%s] %s\n", ok ? "PASS" : "FAIL", buf);
    if (ok)
        ++g_nPass;
    else
        ++g_nFail;
}

// Callback invoked by DbConfig.cpp (in DLLs, routes to default log file).
void DefaultLogPrintf(const char *fmt, ...)
{
    char buf[2048];
    va_list ap;
    va_start(ap, fmt);
    vsnprintf(buf, sizeof(buf), fmt, ap);
    va_end(ap);
    g_log += buf;
    std::string s(buf);
    while (!s.empty() && (s.back() == '\n' || s.back() == '\r'))
        s.pop_back();
    printf("      log| %s\n", s.c_str());
}

static bool WriteText(const std::string &path, const std::string &text)
{
    FILE *fp = fopen(path.c_str(), "wb");
    if (!fp)
        return false;
    fwrite(text.data(), 1, text.size(), fp);
    fclose(fp);
    return true;
}

static std::string ReadText(const std::string &path)
{
    std::ifstream in(path, std::ios::binary);
    std::stringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

// ---------------------------------------------------------------------------
// Part 1: reader tests
// ---------------------------------------------------------------------------
static const char *SECTIONS[9] = { "AccountDB", "BillingDB", "LogDB", "BillingLogDB", "PCDB",
                                   "PCLogDB", "ItemLogDB", "ClanDB", "SODDB" };
static char s_name[9][DBCONF_VAL_LEN], s_srv[9][DBCONF_VAL_LEN], s_user[9][DBCONF_VAL_LEN], s_pwd[9][DBCONF_VAL_LEN];
static DbConfEntry s_dbs[9];
static char s_serverName[52];          // = SERVER_NAME_LEN in Database.dll
static int  s_cc, s_pc;
static char s_logPath[MAX_PATH];

// Test passwords used across cases: must never appear in logs.
static const char PW_DEFAULT[] = "TestPass_Default_731";
static const char PW_OWN[]     = "TestPass_Own_942";

static int Idx(const char *sec)
{
    for (int i = 0; i < 9; ++i)
        if (strcmp(SECTIONS[i], sec) == 0)
            return i;
    return -1;
}

static void RunReader(const std::string &dir, const std::string &confPath)
{
    for (int i = 0; i < 9; ++i)
    {
        memset(s_name[i], 'X', DBCONF_VAL_LEN);    // garbage fill: reader must clear
        memset(s_srv[i], 'X', DBCONF_VAL_LEN);
        memset(s_user[i], 'X', DBCONF_VAL_LEN);
        memset(s_pwd[i], 'X', DBCONF_VAL_LEN);
        s_dbs[i] = DbConfEntry{ SECTIONS[i], s_name[i], s_srv[i], s_user[i], s_pwd[i], 99 };
    }
    s_cc = s_pc = -7;
    g_log.clear();
    DbConfFile f;
    DbConfSetPath(&f, confPath.c_str(), dir.c_str());
    int fromFile = DbConfReadLogPath(&f, s_logPath, sizeof(s_logPath));
    DbConfLogHeader(&f, s_logPath, fromFile);
    DbConfReadCommon(&f, s_serverName, sizeof(s_serverName), &s_cc, &s_pc);
    int n = DbConfReadDbs(&f, s_dbs, 9);
    printf("      => %d/9 DBs configured\n", n);
    for (int i = 0; i < 9; ++i)
    {
        const DbConfEntry &e = s_dbs[i];
        if (e.auth != DBCONF_AUTH_NONE)
            printf("      %-12s auth=%s server=%s database=%s user=%s password=%u bytes\n", e.section,
                   e.auth == DBCONF_AUTH_SQL ? "sql" : "windows", e.server, e.database, e.user,
                   (unsigned)strlen(e.password));
    }
}

static const DbConfEntry &E(const char *sec) { return s_dbs[Idx(sec)]; }

static bool Empty(const DbConfEntry &e)
{
    return e.database[0] == 0 && e.server[0] == 0 && e.user[0] == 0 && e.password[0] == 0;
}

static void CheckNone(const char *sec, const char *logNeedle)
{
    const DbConfEntry &e = E(sec);
    Check(e.auth == DBCONF_AUTH_NONE && Empty(e), "[%s] unconfigured, all buffers empty", sec);
    Check(DbConfConnFormat(s_dbs, 9, e.server) == DBCONF_FMT_NONE, "[%s] DbConfConnFormat = no-connect format", sec);
    if (logNeedle)
    {
        std::string want = std::string("[") + sec + "] UNCONFIGURED";
        size_t p = g_log.find(want);
        bool ok = p != std::string::npos && g_log.find(logNeedle, p) != std::string::npos
                  && g_log.find(logNeedle, p) < g_log.find('\n', p);
        Check(ok, "[%s] log contains \"%s\"", sec, logNeedle);
    }
}

static void CheckNoPasswordInLog()
{
    Check(g_log.find(PW_DEFAULT) == std::string::npos && g_log.find(PW_OWN) == std::string::npos,
          "log does not contain test passwords");
}

static std::string Repeat(char c, size_t n) { return std::string(n, c); }

static int CmdRead(const std::string &work, const std::string &examplePath)
{
    std::string dir = work + "\\read";
    CreateDirectoryA(work.c_str(), NULL);
    CreateDirectoryA(dir.c_str(), NULL);
    std::string conf = dir + "\\database.conf";
    const std::string defaultSql = std::string("[Default]\r\nServer=(local)\\SQLEXPRESS\r\nAuth=sql\r\nUser=zeropt_game\r\nPassword=")
                                   + PW_DEFAULT + "\r\n";

    // Formats: no SQLOLEDB in no-connect string; max formatted length fits in 512 bytes.
    printf("\n== Connection string formats\n");
    Check(strstr(DBCONF_FMT_NONE, "SQLOLEDB") == NULL && strstr(DBCONF_FMT_NONE, "Provider=") != NULL,
          "DBCONF_FMT_NONE has no SQLOLEDB (nonexistent Provider)");
    Check(strstr(DBCONF_FMT_WINDOWS, "Integrated Security=SSPI") != NULL, "DBCONF_FMT_WINDOWS has Integrated Security=SSPI");
    Check(strstr(DBCONF_FMT_SQL, "Integrated Security") == NULL, "DBCONF_FMT_SQL has no Integrated Security");
    {
        std::string v(DBCONF_VAL_LEN - 1, 'a');
        char sz[4096];
        int n1 = sprintf(sz, DBCONF_FMT_WINDOWS, v.c_str(), v.c_str());
        int n2 = sprintf(sz, DBCONF_FMT_SQL, v.c_str(), v.c_str());
        int n3 = sprintf(sz, DBCONF_FMT_NONE, v.c_str(), v.c_str());
        Check(n1 < 512 && n2 < 512 && n3 < 512,
              "max connection string (two 127-byte values): windows %d, sql %d, none %d bytes (+1 NUL) < 512 min buffer", n1, n2, n3);
    }

    printf("\n== Case 1: missing file\n");
    DeleteFileA(conf.c_str());
    RunReader(dir, conf);
    for (int i = 0; i < 9; ++i)
        CheckNone(SECTIONS[i], NULL);
    Check(g_log.find("MISSING FILE") != std::string::npos, "log records MISSING FILE");
    Check(strcmp(s_serverName, "Error") == 0, "ServerName = \"Error\"");
    Check(s_cc == 0 && s_pc == 0, "CountryCheck = 0, PCCheck = 0");
    Check(_stricmp(s_logPath, (dir + "\\Logs").c_str()) == 0, "LogPath = <dir>\\Logs (%s)", s_logPath);
    {
        DWORD a = GetFileAttributesA(s_logPath);
        Check(a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_DIRECTORY), "Logs directory created");
    }
    Check(DbConfConnFormat(s_dbs, 9, "unknown ptr") == DBCONF_FMT_NONE, "unknown server pointer: no-connect format");

    printf("\n== Case 2: missing [Default]\n");
    WriteText(conf, std::string("; test\r\n[Common]\r\nServerName=Test1\r\nCountryCheck=1\r\nPCCheck=2\r\n")
                    + "[AccountDB]\r\nDatabase=AccountDB\r\n"
                    + "[BillingDB]\r\nDatabase=BillingDB\r\nServer=(local)\\SQLEXPRESS\r\nAuth=sql\r\nUser=u1\r\nPassword=" + PW_OWN + "\r\n");
    RunReader(dir, conf);
    CheckNone("AccountDB", "Missing: Server, Auth");
    Check(E("BillingDB").auth == DBCONF_AUTH_SQL && strcmp(E("BillingDB").user, "u1") == 0
          && strcmp(E("BillingDB").password, PW_OWN) == 0, "[BillingDB] complete in own section: sql, user u1");
    Check(DbConfConnFormat(s_dbs, 9, E("BillingDB").server) == DBCONF_FMT_SQL, "[BillingDB] sql format");
    CheckNone("ClanDB", "Missing: Database, Server, Auth");
    Check(strcmp(s_serverName, "Test1") == 0 && s_cc == 1 && s_pc == 2, "ServerName Test1, CountryCheck 1, PCCheck 2");
    CheckNoPasswordInLog();

    printf("\n== Case 3: DB missing Database\n");
    WriteText(conf, "; test\r\n" + defaultSql + "[AccountDB]\r\nServer=(local)\\OTHER\r\n");
    RunReader(dir, conf);
    CheckNone("AccountDB", "Missing: Database");
    CheckNone("BillingDB", "Missing: Database");
    CheckNoPasswordInLog();

    printf("\n== Case 4: invalid Auth value\n");
    WriteText(conf, std::string("; test\r\n[Default]\r\nServer=(local)\\SQLEXPRESS\r\nAuth=window\r\nUser=u\r\nPassword=")
                    + PW_DEFAULT + "\r\n[AccountDB]\r\nDatabase=AccountDB\r\n[ClanDB]\r\nDatabase=ClanDB\r\nAuth=SQL\r\n");
    RunReader(dir, conf);
    CheckNone("AccountDB", "Invalid: Auth");
    Check(E("ClanDB").auth == DBCONF_AUTH_SQL, "[ClanDB] Auth=SQL (case-insensitive) overrides [Default]");
    Check(g_log.find("window\r") == std::string::npos && g_log.find("=window ") == std::string::npos,
          "log does not print invalid Auth value");
    CheckNoPasswordInLog();

    printf("\n== Case 5: Auth=windows\n");
    WriteText(conf, std::string("; test\r\n[Default]\r\nServer=(local)\\SQLEXPRESS\r\nAuth=windows\r\nUser=u\r\nPassword=")
                    + PW_DEFAULT + "\r\n[AccountDB]\r\nDatabase=AccountDB\r\n"
                    + "[ClanDB]\r\nDatabase=ClanDB\r\nAuth=sql\r\nUser=c\r\nPassword=" + PW_OWN + "\r\n");
    RunReader(dir, conf);
    Check(E("AccountDB").auth == DBCONF_AUTH_WINDOWS && E("AccountDB").user[0] == 0 && E("AccountDB").password[0] == 0,
          "[AccountDB] windows, User / Password empty (ignores [Default])");
    Check(DbConfConnFormat(s_dbs, 9, E("AccountDB").server) == DBCONF_FMT_WINDOWS, "[AccountDB] Integrated Security=SSPI format");
    {
        char sz[512];
        sprintf(sz, DbConfConnFormat(s_dbs, 9, E("AccountDB").server), E("AccountDB").database, E("AccountDB").server);
        printf("      conn string: %s\n", sz);
        Check(strcmp(sz, "Provider=SQLOLEDB.1;Integrated Security=SSPI;Persist Security Info=False;"
                         "Initial Catalog=AccountDB;Data Source=(local)\\SQLEXPRESS") == 0, "windows connection string exact");
    }
    Check(E("ClanDB").auth == DBCONF_AUTH_SQL && strcmp(E("ClanDB").user, "c") == 0, "[ClanDB] own Auth=sql: user c");
    CheckNoPasswordInLog();

    printf("\n== Case 6: Auth=sql missing Password\n");
    WriteText(conf, "; test\r\n" + defaultSql + "[AccountDB]\r\nDatabase=AccountDB\r\nUser=other\r\n"
                    + "[BillingDB]\r\nDatabase=BillingDB\r\n"
                    + "[LogDB]\r\nDatabase=GameLogDB\r\nPassword=" + PW_OWN + "\r\n");
    RunReader(dir, conf);
    CheckNone("AccountDB", "Missing: Password");
    CheckNone("LogDB", "Missing: User");
    Check(E("BillingDB").auth == DBCONF_AUTH_SQL && strcmp(E("BillingDB").user, "zeropt_game") == 0
          && strcmp(E("BillingDB").password, PW_DEFAULT) == 0, "[BillingDB] inherits User / Password pair from [Default]");
    CheckNoPasswordInLog();

    printf("\n== Case 7: 200-byte values (and 127 / 128 boundary)\n");
    WriteText(conf, "; test\r\n[Common]\r\nServerName=" + Repeat('s', 200) + "\r\nLogPath=" + Repeat('l', 300) + "\r\n"
                    + defaultSql
                    + "[AccountDB]\r\nDatabase=AccountDB\r\nUser=u\r\nPassword=" + Repeat('p', 200) + "\r\n"
                    + "[BillingDB]\r\nDatabase=BillingDB\r\nServer=" + Repeat('a', 200) + "\r\n"
                    + "[PCDB]\r\nDatabase=" + Repeat('d', 200) + "\r\n"
                    + "[LogDB]\r\nDatabase=" + Repeat('g', 127) + "\r\n"
                    + "[PCLogDB]\r\nDatabase=" + Repeat('h', 128) + "\r\n"
                    + "[ClanDB]\r\nDatabase=ClanDB\r\n");
    RunReader(dir, conf);
    CheckNone("AccountDB", "Invalid: Password");
    CheckNone("BillingDB", "Invalid: Server");
    CheckNone("PCDB", "Invalid: Database");
    CheckNone("PCLogDB", "Invalid: Database");
    Check(E("LogDB").auth == DBCONF_AUTH_SQL && strlen(E("LogDB").database) == 127, "[LogDB] 127-byte Database accepted");
    Check(E("ClanDB").auth == DBCONF_AUTH_SQL, "[ClanDB] unaffected");
    Check(strcmp(s_serverName, "Error") == 0, "ServerName 200 bytes (> 51): rejected, using \"Error\"");
    Check(_stricmp(s_logPath, (dir + "\\Logs").c_str()) == 0 && g_log.find("too long, using default") != std::string::npos,
          "LogPath 300 bytes: rejected, using default");
    Check(g_log.find(Repeat('p', 50)) == std::string::npos, "log does not contain 200-byte password");
    CheckNoPasswordInLog();

    printf("\n== Case 8: [Default] inheritance\n");
    {
        std::string t = "; test\r\n" + defaultSql;
        const char *names[9] = { "AccountDB", "BillingDB", "GameLogDB", "BillingLogDB", "PCRoom",
                                 "PCRoomLog", "ItemLogDB", "ClanDB", "SoD2DB" };
        for (int i = 0; i < 9; ++i)
            t += std::string("[") + SECTIONS[i] + "]\r\nDatabase=" + names[i] + "\r\n";
        WriteText(conf, t);
        RunReader(dir, conf);
        bool all = true;
        for (int i = 0; i < 9; ++i)
        {
            const DbConfEntry &e = s_dbs[i];
            all = all && e.auth == DBCONF_AUTH_SQL && strcmp(e.server, "(local)\\SQLEXPRESS") == 0
                  && strcmp(e.user, "zeropt_game") == 0 && strcmp(e.password, PW_DEFAULT) == 0
                  && strcmp(e.database, names[i]) == 0
                  && DbConfConnFormat(s_dbs, 9, e.server) == DBCONF_FMT_SQL;
        }
        Check(all, "9/9 DBs inherit Server / Auth / User / Password from [Default], per-DB Database");
        CheckNoPasswordInLog();
    }

    printf("\n== Case 9: disallowed characters in Server / Database\n");
    WriteText(conf, "; test\r\n" + defaultSql
                    + "[AccountDB]\r\nDatabase=AccountDB\r\nServer=(local);Integrated Security=SSPI\r\n"
                    + "[BillingDB]\r\nDatabase=Billing\"DB\r\n"
                    + "[ClanDB]\r\nDatabase=ClanDB ; inline comment\r\n");
    RunReader(dir, conf);
    CheckNone("AccountDB", "Invalid: Server (disallowed character");
    CheckNone("BillingDB", "Invalid: Database (disallowed character");
    CheckNone("ClanDB", "Invalid: Database (disallowed character");

    printf("\n== Case 9b: quoted whitespace (Server=\" \", Database=\" \", Server=\" x\")\n");
    WriteText(conf, "; test\r\n" + defaultSql
                    + "[AccountDB]\r\nDatabase=AccountDB\r\nServer=\" \"\r\n"
                    + "[BillingDB]\r\nDatabase=\" \"\r\n"
                    + "[LogDB]\r\nDatabase=GameLogDB\r\nServer=\" x\"\r\n"
                    + "[PCDB]\r\nDatabase=\"PCRoom\t\"\r\n"
                    + "[ClanDB]\r\nDatabase=\"ClanDB\"\r\n");
    RunReader(dir, conf);
    CheckNone("AccountDB", "Invalid: Server (disallowed character or leading/trailing whitespace)");
    CheckNone("BillingDB", "Invalid: Database (disallowed character or leading/trailing whitespace)");
    CheckNone("LogDB", "Invalid: Server (disallowed character or leading/trailing whitespace)");
    CheckNone("PCDB", "Invalid: Database (disallowed character or leading/trailing whitespace)");
    Check(E("ClanDB").auth == DBCONF_AUTH_SQL && strcmp(E("ClanDB").database, "ClanDB") == 0,
          "[ClanDB] Database=\"ClanDB\" (quoted, no spaces): accepted, quotes stripped");
    {
        // No SQLOLEDB format may have empty or space-leading Data Source.
        bool ok = true;
        for (int i = 0; i < 9; ++i)
            if (DbConfConnFormat(s_dbs, 9, s_dbs[i].server) != DBCONF_FMT_NONE)
                ok = ok && s_dbs[i].server[0] != 0 && s_dbs[i].server[0] != ' ';
        Check(ok, "every SQLOLEDB-formatted DB has non-empty Server not starting with space");
    }

    printf("\n== Case 12: UTF-8 BOM right before [Common] on line 1\n");
    WriteText(conf, "\xEF\xBB\xBF[Common]\r\nServerName=Test12\r\n" + defaultSql + "[AccountDB]\r\nDatabase=AccountDB\r\n");
    RunReader(dir, conf);
    Check(g_log.find("WARNING: file has UTF-8 BOM") != std::string::npos, "log warns about BOM, first section ignored");
    Check(strcmp(s_serverName, "Error") == 0, "[Common] actually skipped by Windows (ServerName = Error): warning accurate");
    Check(E("AccountDB").auth == DBCONF_AUTH_SQL, "subsequent sections still read");
    WriteText(conf, "\xEF\xBB\xBF; comment\r\n[Common]\r\nServerName=Test12\r\n");
    RunReader(dir, conf);
    Check(g_log.find("WARNING: file has UTF-8 BOM") == std::string::npos && strcmp(s_serverName, "Test12") == 0,
          "BOM + comment on line 1: no warning, [Common] read properly");

    printf("\n== Case 13: uncreatable LogPath directory\n");
    WriteText(conf, "; test\r\n[Common]\r\nLogPath=" + dir + "\\bad<name>\r\n");
    RunReader(dir, conf);
    Check(_stricmp(s_logPath, (dir + "\\Logs").c_str()) == 0, "falls back to <dir>\\Logs (%s)", s_logPath);
    Check(g_log.find("failed to create LogPath") != std::string::npos, "log warns LogPath creation failed");

    if (!examplePath.empty())
    {
        printf("\n== Case 10: database.conf.example template (with Server, Password filled), with and without BOM\n");
        std::string ex = ReadText(examplePath);
        Check(!ex.empty(), "template readable");
        std::string t = ex;
        size_t p = t.find("\nServer=\n");
        size_t q = t.find("\nPassword=\n");
        if (p == std::string::npos) { p = t.find("\nServer=\r\n"); }
        if (q == std::string::npos) { q = t.find("\nPassword=\r\n"); }
        Check(p != std::string::npos && q != std::string::npos, "template has empty Server= and Password=");
        if (p != std::string::npos && q != std::string::npos)
        {
            t.insert(q + 10, PW_DEFAULT);          // after "\nPassword="
            t.insert(p + 8, "(local)\\SQLEXPRESS"); // after "\nServer=" (p < q)
            WriteText(conf, t);
            RunReader(dir, conf);
            int n = 0;
            for (int i = 0; i < 9; ++i)
                n += s_dbs[i].auth == DBCONF_AUTH_SQL;
            Check(n == 9, "filled template: 9/9 DBs configured (sql)");
            Check(strcmp(E("LogDB").database, "GameLogDB") == 0 && strcmp(E("SODDB").database, "SoD2DB") == 0,
                  "[LogDB] = GameLogDB, [SODDB] = SoD2DB");
            Check(strcmp(s_serverName, "Error") == 0 && s_cc == 0 && s_pc == 0, "default ServerName Error, CountryCheck / PCCheck 0");
            CheckNoPasswordInLog();
            WriteText(conf, "\xEF\xBB\xBF" + t);
            RunReader(dir, conf);
            n = 0;
            for (int i = 0; i < 9; ++i)
                n += s_dbs[i].auth == DBCONF_AUTH_SQL;
            Check(n == 9, "template saved as UTF-8 with BOM: still 9/9");
        }
        printf("\n== Case 11: untouched template (empty Server, Password)\n");
        WriteText(conf, ex);
        RunReader(dir, conf);
        int n = 0;
        for (int i = 0; i < 9; ++i)
            n += s_dbs[i].auth != DBCONF_AUTH_NONE;
        Check(n == 0, "untouched template: 0/9 DBs configured (no connect)");
    }
    DeleteFileA(conf.c_str());
    return 0;
}

// ---------------------------------------------------------------------------
// Part 2: loading rebuilt DLLs
// ---------------------------------------------------------------------------
static const char *SQL_MODULES[] = { "sqloledb.dll", "dbnetlib.dll", "msoledbsql.dll", "msoledbsql19.dll",
                                     "sqlncli11.dll", "sqlncli10.dll", "sqlncli.dll", "dbmslpcn.dll" };

static std::string LoadedSqlModules()
{
    std::string s;
    for (const char *m : SQL_MODULES)
        if (GetModuleHandleA(m) != NULL)
            s += std::string(s.empty() ? "" : ", ") + m;
    return s;
}

// Count TCP sockets (IPv4 + IPv6) in this process; *n1433 = count targeting port 1433.
static int OwnTcpConnections(int *n1433)
{
    DWORD pid = GetCurrentProcessId();
    int n = 0;
    *n1433 = 0;
    for (ULONG af : { (ULONG)AF_INET, (ULONG)AF_INET6 })
    {
        DWORD size = 0;
        GetExtendedTcpTable(NULL, &size, FALSE, af, TCP_TABLE_OWNER_PID_ALL, 0);
        std::vector<char> buf(size + 4096);
        size = (DWORD)buf.size();
        if (GetExtendedTcpTable(buf.data(), &size, FALSE, af, TCP_TABLE_OWNER_PID_ALL, 0) != NO_ERROR)
            continue;
        if (af == AF_INET)
        {
            MIB_TCPTABLE_OWNER_PID *t = (MIB_TCPTABLE_OWNER_PID *)buf.data();
            for (DWORD i = 0; i < t->dwNumEntries; ++i)
                if (t->table[i].dwOwningPid == pid)
                {
                    ++n;
                    if (ntohs((u_short)t->table[i].dwRemotePort) == 1433)
                        ++*n1433;
                }
        }
        else
        {
            MIB_TCP6TABLE_OWNER_PID *t = (MIB_TCP6TABLE_OWNER_PID *)buf.data();
            for (DWORD i = 0; i < t->dwNumEntries; ++i)
                if (t->table[i].dwOwningPid == pid)
                {
                    ++n;
                    if (ntohs((u_short)t->table[i].dwRemotePort) == 1433)
                        ++*n1433;
                }
        }
    }
    return n;
}

// Concatenate all *.log files in directory.
static std::string ReadLogs(const std::string &dir)
{
    std::string all;
    WIN32_FIND_DATAA fd;
    HANDLE h = FindFirstFileA((dir + "\\*.log").c_str(), &fd);
    if (h == INVALID_HANDLE_VALUE)
        return all;
    do
    {
        all += "---- " + std::string(fd.cFileName) + "\n" + ReadText(dir + "\\" + fd.cFileName);
    } while (FindNextFileA(h, &fd));
    FindClose(h);
    return all;
}

static void PrintMatchingLines(const std::string &text, const char *needle)
{
    std::istringstream in(text);
    std::string line;
    while (std::getline(in, line))
        if (line.find(needle) != std::string::npos)
        {
            while (!line.empty() && line.back() == '\r')
                line.pop_back();
            printf("      log| %s\n", line.c_str());
        }
}

typedef int  (__cdecl *PFN_DbGetServerName)(char *);
typedef void (__cdecl *PFN_ClanGetServerName)(char *);
typedef int  (__cdecl *PFN_GetUseID)(char *);
typedef int  (__cdecl *PFN_GetClanIDX)(char *, char *);

static const char USERID_TEST[] = "test-no-connect";

// Call connecting DLL export. Returns export result and elapsed ms.
static int CallConnectExport(HMODULE h, bool clan, double *ms)
{
    char uid[64], ch[64];
    strcpy(uid, USERID_TEST);
    strcpy(ch, "test");
    LARGE_INTEGER f, a, b;
    QueryPerformanceFrequency(&f);
    QueryPerformanceCounter(&a);
    int r = -12345;
    if (clan)
    {
        PFN_GetClanIDX p = (PFN_GetClanIDX)GetProcAddress(h, "GetClanIDX");
        if (p)
            r = p(uid, ch);
    }
    else
    {
        PFN_GetUseID p = (PFN_GetUseID)GetProcAddress(h, "GetUseID");
        if (p)
            r = p(uid);
    }
    QueryPerformanceCounter(&b);
    *ms = (double)(b.QuadPart - a.QuadPart) * 1000.0 / (double)f.QuadPart;
    return r;
}

static std::string GetServerNameOf(HMODULE h, bool clan)
{
    char buf[256] = "";
    if (clan)
    {
        PFN_ClanGetServerName p = (PFN_ClanGetServerName)GetProcAddress(h, "GetServerName");
        if (p)
            p(buf);
    }
    else
    {
        PFN_DbGetServerName p = (PFN_DbGetServerName)GetProcAddress(h, "GetServerName");
        if (p)
            p(buf);
    }
    return buf;
}

static int CmdLoad(const std::string &dllRoot, const std::string &work, bool control)
{
    CreateDirectoryA(work.c_str(), NULL);
    const char *names[2] = { "Database", "Clan" };
    HMODULE loaded[2] = { NULL, NULL };

    printf("\n== Load DLLs WITHOUT database.conf, call connecting export\n");
    Check(LoadedSqlModules().empty(), "before load: no SQL modules loaded (%s)", LoadedSqlModules().c_str());
    for (int k = 0; k < 2; ++k)
    {
        bool clan = (k == 1);
        std::string dir = work + "\\no-conf-" + names[k];
        CreateDirectoryA(dir.c_str(), NULL);
        std::string src = dllRoot + "\\" + names[k] + "\\" + names[k] + ".dll";
        std::string dst = dir + "\\" + names[k] + ".dll";
        DeleteFileA((dir + "\\" + DBCONF_FILE_NAME).c_str());
        Check(CopyFileA(src.c_str(), dst.c_str(), FALSE) != 0, "%s: copy %s", names[k], src.c_str());
        Check(GetFileAttributesA((dir + "\\" + DBCONF_FILE_NAME).c_str()) == INVALID_FILE_ATTRIBUTES,
              "%s: directory has no %s", names[k], DBCONF_FILE_NAME);
        HMODULE h = LoadLibraryA(dst.c_str());
        Check(h != NULL, "%s: LoadLibrary (err %lu)", names[k], h ? 0UL : GetLastError());
        if (!h)
            continue;
        loaded[k] = h;
        std::string sn = GetServerNameOf(h, clan);
        Check(sn == "Error", "%s: GetServerName = \"%s\" (expected \"Error\")", names[k], sn.c_str());
        double ms = 0;
        int r = CallConnectExport(h, clan, &ms);
        Check(r == 0, "%s: %s returned %d (expected 0, fast _com_error catch)", names[k], clan ? "GetClanIDX" : "GetUseID", r);
        Check(ms < 2000.0, "%s: returned in %.1f ms (< 2000 ms, no connect wait)", names[k], ms);
        std::string mods = LoadedSqlModules();
        Check(mods.empty(), "%s: no SQL driver loaded (sqloledb, dbnetlib, msoledbsql, sqlncli...)%s%s",
              names[k], mods.empty() ? "" : ": LOADED ", mods.c_str());
        int n1433 = 0;
        int nTcp = OwnTcpConnections(&n1433);
        Check(nTcp == 0 && n1433 == 0, "%s: process has zero TCP connections (%d, to port 1433: %d)", names[k], nTcp, n1433);
        // Clan logs to Logs\Clan subdirectory (same log filenames as Database.dll).
        std::string logDir = dir + (clan ? "\\Logs\\Clan" : "\\Logs");
        std::string logs = ReadLogs(logDir);
        Check(!logs.empty(), "%s: logs present in %s", names[k], logDir.c_str());
        if (clan)
            Check(ReadLogs(dir + "\\Logs").empty(), "Clan: no log files in <LogPath> root (only in <LogPath>\\Clan)");
        Check(logs.find("MISSING FILE") != std::string::npos, "%s: log records MISSING FILE", names[k]);
        Check(logs.find("UNCONFIGURED") != std::string::npos, "%s: log records UNCONFIGURED", names[k]);
        bool hasErr = false;
        {
            std::istringstream in(logs);
            std::string line;
            while (std::getline(in, line))
                if (line.find(USERID_TEST) != std::string::npos && line.find("Provider") != std::string::npos)
                    hasErr = true;
        }
        Check(hasErr, "%s: export error log contains query and \"Provider ...\" error", names[k]);
        PrintMatchingLines(logs, "DbConfig");
        PrintMatchingLines(logs, USERID_TEST);
    }
    // After both calls: still no SQL driver loaded.
    Check(LoadedSqlModules().empty(), "after both DLLs: still no SQL modules in process");
    for (int k = 0; k < 2; ++k)
        if (loaded[k])
            FreeLibrary(loaded[k]);

    printf("\n== Load DLLs WITH database.conf (GetPrivateProfileStringA in DllMain)\n");
    for (int k = 0; k < 2; ++k)
    {
        bool clan = (k == 1);
        std::string dir = work + "\\with-conf-" + names[k];
        CreateDirectoryA(dir.c_str(), NULL);
        std::string src = dllRoot + "\\" + names[k] + "\\" + names[k] + ".dll";
        std::string dst = dir + "\\" + names[k] + ".dll";
        CopyFileA(src.c_str(), dst.c_str(), FALSE);
        // Port 1 on 127.0.0.1: not SQL Server; closed port fails immediately.
        std::string t = std::string("; test 007-01\r\n[Common]\r\nServerName=TestRun\r\nLogPath=") + dir + "\\LogsOut\r\n"
                        "[Default]\r\nServer=tcp:127.0.0.1,1\r\nAuth=windows\r\n"
                        "[AccountDB]\r\nDatabase=Missing_AccountDB\r\n[ClanDB]\r\nDatabase=Missing_ClanDB\r\n";
        WriteText(dir + "\\" + DBCONF_FILE_NAME, t);
        HMODULE h = LoadLibraryA(dst.c_str());
        Check(h != NULL, "%s: LoadLibrary", names[k]);
        if (!h)
            continue;
        std::string sn = GetServerNameOf(h, clan);
        Check(sn == "TestRun", "%s: GetServerName = \"%s\" (read from .conf in DllMain)", names[k], sn.c_str());
        std::string logDir = dir + (clan ? "\\LogsOut\\Clan" : "\\LogsOut");
        std::string logs = ReadLogs(logDir);
        Check(logs.find("DbConfig: reading ") != std::string::npos, "%s: logs at .conf LogPath (%s)", names[k], logDir.c_str());
        Check(logs.find(clan ? "[ClanDB] Server=tcp:127.0.0.1,1 Database=Missing_ClanDB Auth=windows"
                             : "[AccountDB] Server=tcp:127.0.0.1,1 Database=Missing_AccountDB Auth=windows") != std::string::npos,
              "%s: log records configured DB (Auth=windows)", names[k]);
        PrintMatchingLines(logs, "DbConfig");
        if (control)
        {
            double ms = 0;
            int r = CallConnectExport(h, clan, &ms);
            std::string mods = LoadedSqlModules();
            printf("      control: export returned %d in %.1f ms; SQL modules: %s\n", r, ms, mods.empty() ? "(none)" : mods.c_str());
            Check(!mods.empty(), "%s: control (configured DB, closed port 1): sqloledb loaded -> detector works", names[k]);
            logs = ReadLogs(logDir);
            PrintMatchingLines(logs, USERID_TEST);
        }
        FreeLibrary(h);
    }
    return 0;
}

// 007-02: test SQLLogon / SQLLogout on deployed DLL (beside real database.conf), against live DB.
// acctFile: single line "userid password" (build/secrets/test-account.txt). Never prints password.
// Uses shared World.exe <-> DLL declarations (D015): signature mismatch fails build.
#include "../../source/Shared/DllAbi.h"
typedef LPFN_SQLLogon PFN_SQLLogon;
typedef LPFN_SQLLogout PFN_SQLLogout;

static int CallLogon(PFN_SQLLogon f, const char *uid, const char *pw, char *gp, __time32_t *dis, int *per,
                     char *guid, int *rno)
{
    char u[64], p[64], ip[16] = "127.0.0.1";
    int gubun = 0;
    strcpy_s(u, uid);
    strcpy_s(p, pw);
    *dis = 0; *per = 0; *rno = 0;
    gp[0] = 0; guid[0] = 0;
    return f(u, p, ip, gp, (char *)dis, (char *)per, guid, (char *)rno, (char *)&gubun);
}

static int CmdLogin(const std::string &dll, const std::string &acctFile)
{
    std::ifstream in(acctFile);
    std::string uid, pw;
    in >> uid >> pw;
    Check(!uid.empty() && !pw.empty(), "read test account from %s", acctFile.c_str());
    HMODULE h = LoadLibraryA(dll.c_str());
    Check(h != NULL, "LoadLibrary %s (err %lu)", dll.c_str(), h ? 0UL : GetLastError());
    if (!h || uid.empty())
        return 1;
    PFN_SQLLogon fIn = (PFN_SQLLogon)GetProcAddress(h, "SQLLogon");
    PFN_SQLLogout fOut = (PFN_SQLLogout)GetProcAddress(h, "SQLLogout");
    Check(fIn && fOut, "exports SQLLogon, SQLLogout present");
    if (!fIn || !fOut)
        return 1;
    char gp[1024], guid[256];
    __time32_t dis;
    int per, rno;

    printf("\n== SQLLogon test account %s, valid password\n", uid.c_str());
    int r = CallLogon(fIn, uid.c_str(), pw.c_str(), gp, &dis, &per, guid, &rno);
    Check(r == 1, "SQLLogon returned %d (expected 1); GPCode \"%s\", DisuseDay %ld, UsePeriod %d, PCRNo %d",
          r, gp, (long)dis, per, rno);
    if (r == 1)
    {
        char u[64], cid[4] = "", ip[16] = "127.0.0.1";
        strcpy_s(u, uid.c_str());
        int r2 = fOut(u, cid, ip, gp, dis, per, guid, rno);
        Check(r2 == 1, "SQLLogout returned %d (expected 1)", r2);
    }

    printf("\n== SQLLogon wrong password\n");
    std::string wrong = pw + "x";
    r = CallLogon(fIn, uid.c_str(), wrong.c_str(), gp, &dis, &per, guid, &rno);
    Check(r == -2, "SQLLogon returned %d (expected -2: wrong password)", r);

    printf("\n== SQLLogon unknown userid\n");
    r = CallLogon(fIn, "kzz9nouser", pw.c_str(), gp, &dis, &per, guid, &rno);
    Check(r != 1 && r <= 0, "SQLLogon returned %d (expected <= 0, not 1)", r);
    FreeLibrary(h);
    return 0;
}

int main(int argc, char **argv)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    if (argc >= 3 && strcmp(argv[1], "read") == 0)
        CmdRead(argv[2], argc >= 4 ? argv[3] : "");
    else if (argc >= 4 && strcmp(argv[1], "load") == 0)
        CmdLoad(argv[2], argv[3], !(argc >= 5 && strcmp(argv[4], "--no-control") == 0));
    else if (argc >= 4 && strcmp(argv[1], "login") == 0)
        CmdLogin(argv[2], argv[3]);
    else
    {
        printf("Usage:\n  test-conf read <workdir> [<database.conf.example>]\n"
               "  test-conf load <build\\dll dir> <workdir> [--no-control]\n"
               "  test-conf login <server\\Database.dll> <\"userid password\" file> (live DB, 007-02)\n");
        return 2;
    }
    printf("\nResult: %d passed, %d failed\n", g_nPass, g_nFail);
    return g_nFail ? 1 : 0;
}
