// DbConfig.h - shared database.conf reader for Database.dll and Clan.dll.
// D014 (phase 007-01): replaces registry lookups from the original DLLs. Project-written.
//
// - database.conf sits next to the DLL (path resolved via GetModuleFileNameA on the DLL itself).
// - INI format read with GetPrivateProfileStringA. Template: source/SrcDll/database.conf.example.
// - No built-in DB defaults (server, database name, user, password).
//   If any required field is missing, that DB stays "unconfigured": DbConfConnFormat returns a
//   connection string with a nonexistent Provider so ADO Open fails immediately without network I/O.
//
// Kept free of DLL headers (no ATL, no #import) so tools/test-conf can compile it standalone.
// Each DLL has a thin Config.cpp that #includes DbConfig.cpp.
#pragma once
#include <windows.h>
#include <stddef.h>

#define DBCONF_FILE_NAME  "database.conf"
#define DBCONF_VAL_LEN    128     // matches DB_STR_LEN in both DLLs: values > 127 bytes are rejected
#define DBCONF_READ_LEN   1024    // larger read buffer to detect oversized values without truncation
#define DBCONF_CONN_MIN   512     // smallest caller connection buffer (K1.cpp, szConnect[512])

enum
{
    DBCONF_AUTH_NONE    = 0,      // unconfigured: do not connect
    DBCONF_AUTH_WINDOWS = 1,      // Integrated Security=SSPI, User / Password empty
    DBCONF_AUTH_SQL     = 2       // SQL authentication: User + Password
};

// One database entry: pointers to g_sz* buffers (DBCONF_VAL_LEN bytes each) owned by the DLL.
struct DbConfEntry
{
    const char *section;          // INI section name, e.g. "AccountDB"
    char       *database;         // g_szXxxDBName  (Initial Catalog)
    char       *server;           // g_szXxxIP      (Data Source; legacy name kept for K*.cpp)
    char       *user;             // g_szXxxID
    char       *password;         // password
    int         auth;             // DBCONF_AUTH_*
};

struct DbConfFile
{
    char path[MAX_PATH];          // <DLL dir>\database.conf
    char dir[MAX_PATH];           // DLL directory without trailing '\'
    int  ok;                      // 1: DLL path resolved
    int  exists;                  // 1: file exists
    int  bomSection;              // 1: file starts with UTF-8 BOM immediately before '[' (first section skipped)
};

// Log callback (in DLLs: default "<LogPath>\YYYYMMDD.log"; test harness defines its own).
void DefaultLogPrintf(const char *fmt, ...);

// Locate config file beside the DLL. Sets and returns f->ok.
int  DbConfLocate(HMODULE hModule, DbConfFile *f);
// Use an explicit path (test harness).
void DbConfSetPath(DbConfFile *f, const char *confPath, const char *dir);

// [Common] LogPath; defaults to "<DLL dir>\Logs" if missing or invalid. Does not log (LogPath unknown yet).
// Creates the directory if missing. Returns 1 (from file), 0 (missing: default), -1 (too long: default),
// or -2 (file LogPath directory creation failed: default).
int  DbConfReadLogPath(const DbConfFile *f, char *out, size_t outSize);
// Create directory recursively. Returns 1 if the directory exists afterwards.
int  DbConfMakeDirs(const char *path);
// Log config path and LogPath status. Call after the DLL sets LogPath.
void DbConfLogHeader(const DbConfFile *f, const char *logPath, int logPathFromFile);
// [Common] ServerName (missing: "Error"), CountryCheck, PCCheck (missing: 0).
// countryCheck / pcCheck may be NULL (unused by Clan.dll).
void DbConfReadCommon(const DbConfFile *f, char *serverName, size_t serverNameSize,
                      int *countryCheck, int *pcCheck);
// Read all DB sections (inheriting [Default]), fill buffers, and log summary. Returns configured DB count.
int  DbConfReadDbs(const DbConfFile *f, DbConfEntry *dbs, int n);
// Return format string for sprintf(sz, fmt, <database>, <server>) matching the DB whose server pointer == server.
// Unfound or unconfigured: returns nonexistent-Provider format (never connects).
const char *DbConfConnFormat(const DbConfEntry *dbs, int n, const char *server);

// Format constants (verified by tools/test-conf).
extern const char DBCONF_FMT_SQL[];
extern const char DBCONF_FMT_WINDOWS[];
extern const char DBCONF_FMT_NONE[];
