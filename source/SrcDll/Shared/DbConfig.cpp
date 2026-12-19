// DbConfig.cpp - shared database.conf reader (D014, 007-01). Project-written.
// Database/Config.cpp and Clan/Config.cpp #include this file directly (vcxproj builds *.cpp
// per project directory); tools/test-conf compiles it standalone. See DbConfig.h and database.conf.example.
//
// Rules:
// - Required per DB: Database (per-section only), Server, Auth (per-section, else [Default]);
//   Auth=sql also requires User and Password. Missing any required field => DB is "unconfigured".
// - User / Password inherit AS A PAIR: if the DB section sets either User or Password, both come
//   from that section (never mix a per-DB User with [Default] Password).
// - Empty values count as missing. Values exceeding buffer size are rejected (logged, treated as
//   missing), never truncated. Server / Database containing ; " ' { } =, control chars, or
//   leading/trailing spaces/tabs are rejected (prevents connection-string injection and empty Data Source).
// - UTF-8 file with BOM right before '[' on line 1: Windows skips the first section; log a warning.
// - If file LogPath directory cannot be created: fall back to <DLL dir>\Logs and warn (avoids
//   retried directory/sleep overhead under the loader lock on every log line).
// - Never log password values: log only "yes" / "no".
// - Unconfigured DB: buffers stay empty and DbConfConnFormat returns DBCONF_FMT_NONE, whose nonexistent
//   Provider makes ADO Connection::Open throw _com_error immediately without loading SQL drivers or
//   opening default local SQL instances (e.g. an unrelated `account` database, K001).
#include "DbConfig.h"
#include "../../Shared/SqlSafe.h"     // SafeCopy / SqlFormat (phase 009 Step 3c); standalone, also for tools/test-conf
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// Phase 009 Step 3c: size of the "missing" / "invalid" item lists of DbConfReadDbs. The longest list is
// "Database (...), Server (...), Auth (...)" = 154 characters (was char[128], cut by strncat).
#define DBCONF_LIST_LEN   256

const char DBCONF_FMT_SQL[] =
    "Provider=SQLOLEDB.1;Persist Security Info=False;Initial Catalog=%s;Data Source=%s";
const char DBCONF_FMT_WINDOWS[] =
    "Provider=SQLOLEDB.1;Integrated Security=SSPI;Persist Security Info=False;Initial Catalog=%s;Data Source=%s";
const char DBCONF_FMT_NONE[] =
    "Provider=ZeroPT.Unconfigured.NoConnect;Initial Catalog=%s;Data Source=%s";

// Max connection string: longest format minus 4 bytes ("%s%s") + two 127-byte values + NUL.
// Must fit the smallest caller buffer (szConnect[512] in K1.cpp; others are 1024).
static_assert(sizeof(DBCONF_FMT_SQL) <= sizeof(DBCONF_FMT_WINDOWS), "longest format check");
static_assert(sizeof(DBCONF_FMT_NONE) <= sizeof(DBCONF_FMT_WINDOWS), "longest format check");
static_assert(sizeof(DBCONF_FMT_WINDOWS) - 4 + 2 * (DBCONF_VAL_LEN - 1) <= DBCONF_CONN_MIN,
              "max formatted connection string exceeds 512-byte caller buffer");

static const char SEC_COMMON[]  = "Common";
static const char SEC_DEFAULT[] = "Default";

void DbConfSetPath(DbConfFile *f, const char *confPath, const char *dir)
{
    memset(f, 0, sizeof(*f));
    if (strlen(confPath) >= sizeof(f->path) || strlen(dir) >= sizeof(f->dir))
        return;
    strcpy(f->path, confPath);
    strcpy(f->dir, dir);
    f->ok = 1;
    DWORD a = GetFileAttributesA(f->path);
    f->exists = (a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY)) ? 1 : 0;
    // UTF-8 BOM right before '[' causes GetPrivateProfileStringA to see "\xEF\xBB\xBF[Section]"
    // and silently ignore the first section. Record this so DbConfLogHeader can warn.
    if (f->exists)
    {
        HANDLE h = CreateFileA(f->path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL,
                               OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
        if (h != INVALID_HANDLE_VALUE)
        {
            unsigned char b[4] = { 0 };
            DWORD got = 0;
            if (ReadFile(h, b, sizeof(b), &got, NULL) && got == 4
                && b[0] == 0xEF && b[1] == 0xBB && b[2] == 0xBF && b[3] == '[')
                f->bomSection = 1;
            CloseHandle(h);
        }
    }
}

int DbConfLocate(HMODULE hModule, DbConfFile *f)
{
    char mod[MAX_PATH];
    memset(f, 0, sizeof(*f));
    DWORD n = GetModuleFileNameA(hModule, mod, MAX_PATH);
    if (n == 0 || n >= MAX_PATH)
        return 0;
    char *slash = strrchr(mod, '\\');
    if (slash == NULL)
        return 0;
    *slash = '\0';
    char path[MAX_PATH];
    if (strlen(mod) + 1 + strlen(DBCONF_FILE_NAME) >= MAX_PATH)
        return 0;
    // Phase 009 Step 3c: bounded format (the check above already makes it fit); no fit: no path, as above.
    if (!SqlFormat(path, sizeof(path), "%s\\%s", mod, DBCONF_FILE_NAME))
        return 0;
    DbConfSetPath(f, path, mod);
    return f->ok;
}

// Read one key. Returns 1 (present, copied to out), 0 (missing or empty), or -1 (exceeds outSize - 1:
// rejected, logged if doLog). out is always NUL-terminated and cleared to "" unless returning 1.
static int ReadValue(const DbConfFile *f, const char *sec, const char *key,
                     char *out, size_t outSize, int doLog)
{
    char buf[DBCONF_READ_LEN];
    out[0] = '\0';
    if (!f->ok || !f->exists)
        return 0;
    DWORD n = GetPrivateProfileStringA(sec, key, "", buf, sizeof(buf), f->path);
    int r;
    if (n == 0)
        r = 0;
    // Phase 009 Step 3c: GetPrivateProfileStringA cuts a value longer than buf to sizeof(buf) - 1
    // characters and returns that count, so such a count is refused too (a cut value is never taken,
    // even for an outSize above sizeof(buf) - 1). The copy is SafeCopy (never truncates; "" on failure).
    else if ((size_t)n >= outSize || (size_t)n >= sizeof(buf) - 1 || !SafeCopy(out, outSize, buf))
    {
        out[0] = '\0';
        r = -1;
        if (doLog)
            DefaultLogPrintf("DbConfig [%s] %s: value too long (max %u bytes), ignored\r\n",
                             sec, key, (unsigned)(outSize - 1));
    }
    else
    {
        r = 1;
    }
    SecureZeroMemory(buf, sizeof(buf));     // may hold a password
    return r;
}

// Server / Database go into the connection string: block key-injection delimiters and leading/trailing
// spaces/tabs (including quoted spaces like Server=" "). OLE DB can strip "Data Source= " to empty,
// which silently targets the default local SQL instance (K001).
static int IsSafeConnValue(const char *s)
{
    size_t len = strlen(s);
    if (len == 0 || s[0] == ' ' || s[0] == '\t' || s[len - 1] == ' ' || s[len - 1] == '\t')
        return 0;
    for (; *s; ++s)
    {
        unsigned char c = (unsigned char)*s;
        if (c < 0x20 || c == 0x7F || strchr(";\"'{}=", c) != NULL)
            return 0;
    }
    return 1;
}

// Create directory including parents. Returns 1 if the directory exists afterwards.
int DbConfMakeDirs(const char *path)
{
    char tmp[MAX_PATH];
    size_t len = strlen(path);
    if (len == 0 || len >= sizeof(tmp))
        return 0;
    strcpy(tmp, path);
    for (size_t i = 1; i < len; ++i)
    {
        if ((tmp[i] == '\\' || tmp[i] == '/') && tmp[i - 1] != ':' && tmp[i - 1] != '\\')
        {
            char c = tmp[i];
            tmp[i] = '\0';
            CreateDirectoryA(tmp, NULL);
            tmp[i] = c;
        }
    }
    CreateDirectoryA(tmp, NULL);
    DWORD a = GetFileAttributesA(tmp);
    return (a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_DIRECTORY)) ? 1 : 0;
}

static void DefaultLogPath(const DbConfFile *f, char *out, size_t outSize)
{
    // Phase 009 Step 3c: bounded format; the length check (kept, so the same paths take "Logs") already
    // makes it fit. No fit: "Logs", as for a long dir.
    if (f->ok && strlen(f->dir) + 6 < outSize && SqlFormat(out, outSize, "%s\\Logs", f->dir))
        return;
    if (outSize > 4)
        strcpy(out, "Logs");
    else
        out[0] = '\0';
}

int DbConfReadLogPath(const DbConfFile *f, char *out, size_t outSize)
{
    int r = ReadValue(f, SEC_COMMON, "LogPath", out, outSize, 0);   // LogPath not ready yet: cannot log here
    // Fall back to default if the configured LogPath cannot be created, so log calls do not stall
    // retrying (5 x 100 ms) while holding the DLL loader lock.
    // Phase 009 Step 3c: same calls in the same order as before, with one DefaultLogPath call site
    // (the inventory resolves its (out, outSize) pair through a single caller site).
    if (r > 0 && !DbConfMakeDirs(out))
        r = -2;
    if (r <= 0)
    {
        DefaultLogPath(f, out, outSize);
        DbConfMakeDirs(out);
    }
    return r;
}

void DbConfLogHeader(const DbConfFile *f, const char *logPath, int logPathFromFile)
{
    if (!f->ok)
        DefaultLogPrintf("DbConfig: failed to resolve DLL path: all DBs unconfigured, will not connect\r\n");
    else if (!f->exists)
        DefaultLogPrintf("DbConfig: MISSING FILE %s: all DBs unconfigured, will not connect\r\n", f->path);
    else
        DefaultLogPrintf("DbConfig: reading %s\r\n", f->path);
    if (f->bomSection)
        DefaultLogPrintf("DbConfig WARNING: file has UTF-8 BOM immediately before '[' on line 1: first section is IGNORED. "
                         "Save without BOM, or start line 1 with a comment (;)\r\n");
    DefaultLogPrintf("DbConfig LogPath %s%s\r\n", logPath,
                     logPathFromFile > 0 ? "" :
                     logPathFromFile == -1 ? " (file value too long, using default)" :
                     logPathFromFile == -2 ? " (WARNING: failed to create LogPath directory from file, using default)" :
                     " (default)");
}

void DbConfReadCommon(const DbConfFile *f, char *serverName, size_t serverNameSize,
                      int *countryCheck, int *pcCheck)
{
    char buf[32];
    int r = ReadValue(f, SEC_COMMON, "ServerName", serverName, serverNameSize, 1);
    if (r <= 0)
    {
        strncpy(serverName, "Error", serverNameSize - 1);     // matches original behavior when missing
        serverName[serverNameSize - 1] = '\0';
        if (r == 0)
            DefaultLogPrintf("DbConfig [%s] ServerName missing, using \"Error\"\r\n", SEC_COMMON);
    }
    DefaultLogPrintf("DbConfig ServerName %s\r\n", serverName);

    if (countryCheck != NULL)
    {
        r = ReadValue(f, SEC_COMMON, "CountryCheck", buf, sizeof(buf), 1);
        *countryCheck = (r > 0) ? atoi(buf) : 0;
        DefaultLogPrintf("DbConfig CountryCheck %d%s\r\n", *countryCheck, r > 0 ? "" : " (default)");
    }
    if (pcCheck != NULL)
    {
        r = ReadValue(f, SEC_COMMON, "PCCheck", buf, sizeof(buf), 1);
        *pcCheck = (r > 0) ? atoi(buf) : 0;
        DefaultLogPrintf("DbConfig PCCheck %d%s\r\n", *pcCheck, r > 0 ? "" : " (default)");
    }
}

// Phase 009 Step 3c: appends ", " + item (or item to an empty list) whole, never cut (was strncat into
// the space left). The lists are DBCONF_LIST_LEN bytes, which every set of items fits; an item that
// did not fit would be left out whole (false), the list keeps its earlier items, and the first item
// (at most 60 characters) always fits, so a list with an item is never empty.
static bool AddItem(char *list, size_t size, const char *item)
{
    char tmp[DBCONF_LIST_LEN];
    if (!SqlFormat(tmp, sizeof(tmp), "%s%s%s", list, list[0] != '\0' ? ", " : "", item)
        || strlen(tmp) >= size)
        return false;
    return SafeCopy(list, size, tmp);
}

int DbConfReadDbs(const DbConfFile *f, DbConfEntry *dbs, int n)
{
    int nOk = 0;
    for (int i = 0; i < n; ++i)
    {
        DbConfEntry *e = &dbs[i];
        const char *sec = e->section;
        char database[DBCONF_VAL_LEN], server[DBCONF_VAL_LEN], user[DBCONF_VAL_LEN], pass[DBCONF_VAL_LEN];
        char auth[16];
        char missing[DBCONF_LIST_LEN] = "";     // phase 009 Step 3c: was 128 (see AddItem)
        char invalid[DBCONF_LIST_LEN] = "";
        int  nAuth = DBCONF_AUTH_NONE;
        int  r;

        e->auth = DBCONF_AUTH_NONE;
        memset(e->database, 0, DBCONF_VAL_LEN);
        memset(e->server,   0, DBCONF_VAL_LEN);
        memset(e->user,     0, DBCONF_VAL_LEN);
        memset(e->password, 0, DBCONF_VAL_LEN);
        user[0] = pass[0] = '\0';

        // Database: per-section only (unique DB name per entry).
        r = ReadValue(f, sec, "Database", database, sizeof(database), 1);
        if (r == 0)
            AddItem(missing, sizeof(missing), "Database");
        else if (r < 0)
            AddItem(invalid, sizeof(invalid), "Database");
        else if (!IsSafeConnValue(database))
            AddItem(invalid, sizeof(invalid), "Database (disallowed character or leading/trailing whitespace)");

        // Server: per-section, falling back to [Default].
        r = ReadValue(f, sec, "Server", server, sizeof(server), 1);
        if (r == 0)
            r = ReadValue(f, SEC_DEFAULT, "Server", server, sizeof(server), 1);
        if (r == 0)
            AddItem(missing, sizeof(missing), "Server");
        else if (r < 0)
            AddItem(invalid, sizeof(invalid), "Server");
        else if (!IsSafeConnValue(server))
            AddItem(invalid, sizeof(invalid), "Server (disallowed character or leading/trailing whitespace)");

        // Auth: per-section, falling back to [Default]. Accepts "windows" or "sql" (case-insensitive).
        r = ReadValue(f, sec, "Auth", auth, sizeof(auth), 1);
        if (r == 0)
            r = ReadValue(f, SEC_DEFAULT, "Auth", auth, sizeof(auth), 1);
        if (r == 0)
            AddItem(missing, sizeof(missing), "Auth");
        else if (r > 0 && _stricmp(auth, "windows") == 0)
            nAuth = DBCONF_AUTH_WINDOWS;
        else if (r > 0 && _stricmp(auth, "sql") == 0)
            nAuth = DBCONF_AUTH_SQL;
        else
            AddItem(invalid, sizeof(invalid), "Auth (only windows or sql allowed)");   // do not log value

        // User / Password: required when Auth=sql; inherited as a pair.
        if (nAuth == DBCONF_AUTH_SQL)
        {
            int ru = ReadValue(f, sec, "User", user, sizeof(user), 1);
            int rp = ReadValue(f, sec, "Password", pass, sizeof(pass), 1);
            if (ru == 0 && rp == 0)
            {
                ru = ReadValue(f, SEC_DEFAULT, "User", user, sizeof(user), 1);
                rp = ReadValue(f, SEC_DEFAULT, "Password", pass, sizeof(pass), 1);
            }
            if (ru == 0)
                AddItem(missing, sizeof(missing), "User");
            else if (ru < 0)
                AddItem(invalid, sizeof(invalid), "User");
            if (rp == 0)
                AddItem(missing, sizeof(missing), "Password");
            else if (rp < 0)
                AddItem(invalid, sizeof(invalid), "Password");
        }

        if (missing[0] != '\0' || invalid[0] != '\0')
        {
            DefaultLogPrintf("DbConfig [%s] UNCONFIGURED, will not connect.%s%s%s%s\r\n", sec,
                             missing[0] ? " Missing: " : "", missing,
                             invalid[0] ? " Invalid: " : "", invalid);
        }
        else
        {
            // Phase 009 Step 3c: kept as strcpy (accept-list candidate): each source is a char[DBCONF_VAL_LEN]
            // filled by ReadValue (refuses, never cuts, a value over DBCONF_VAL_LEN - 1); each e->x points to
            // a g_sz*[DB_STR_LEN] array, and both Config.cpp files static_assert DB_STR_LEN == DBCONF_VAL_LEN.
            strcpy(e->database, database);
            strcpy(e->server, server);
            if (nAuth == DBCONF_AUTH_SQL)
            {
                strcpy(e->user, user);
                strcpy(e->password, pass);
            }
            e->auth = nAuth;
            ++nOk;
            DefaultLogPrintf("DbConfig [%s] Server=%s Database=%s Auth=%s User=%s Password=%s\r\n",
                             sec, e->server, e->database,
                             nAuth == DBCONF_AUTH_SQL ? "sql" : "windows",
                             nAuth == DBCONF_AUTH_SQL ? e->user : "-",
                             nAuth == DBCONF_AUTH_SQL ? "yes" : "no");
        }
        SecureZeroMemory(pass, sizeof(pass));
    }
    return nOk;
}

const char *DbConfConnFormat(const DbConfEntry *dbs, int n, const char *server)
{
    for (int i = 0; i < n; ++i)
    {
        const DbConfEntry *e = &dbs[i];
        if (e->server != server)
            continue;
        if (e->server[0] == '\0' || e->database[0] == '\0')
            return DBCONF_FMT_NONE;
        if (e->auth == DBCONF_AUTH_SQL)
            return DBCONF_FMT_SQL;
        if (e->auth == DBCONF_AUTH_WINDOWS)
            return DBCONF_FMT_WINDOWS;
        return DBCONF_FMT_NONE;
    }
    return DBCONF_FMT_NONE;
}
