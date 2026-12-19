// Config.cpp - configure Clan.dll from database.conf (D014, phase 007-01).
// INTENTIONALLY DIFFERS FROM ORIGINAL: original called GetRegistryInfo (0x100099D0, removed) and used
// .data defaults (host, admin account, password; LogPath "C:"). Here there are no built-in DB defaults;
// unconfigured DBs log an error and refuse to connect (DbConnFmt).
// Shared file with Database.dll: Clan reads [Common] ServerName, LogPath, [Default], and [ClanDB].
// Clan logs go to <LogPath>\Clan (see LoadDbConfig).
// Shared reader: source/SrcDll/Shared/DbConfig.cpp. Template: source/SrcDll/database.conf.example.
#include "ClanDll.h"
#include "../../Shared/SqlSafe.h"
#include "../Shared/DbConfig.cpp"

static_assert(DB_STR_LEN == DBCONF_VAL_LEN, "g_sz* buffers must equal DBCONF_VAL_LEN");

static DbConfEntry s_dbs[] =
{
    { "ClanDB", g_szClanDBName, g_szClanDBIP, g_szClanDBID, g_szClanDBPWD, DBCONF_AUTH_NONE },
};

int LoadDbConfig(HMODULE hModule)
{
    DbConfFile f;
    char logPath[MAX_PATH];
    DbConfLocate(hModule, &f);
    int fromFile = DbConfReadLogPath(&f, logPath, sizeof(logPath));
    // Clan writes logs to <LogPath>\Clan: both DLLs share identical log filenames (e.g. "<date>.log",
    // "BillingDBError<date>.log") and open with FILE_SHARE_READ, so sharing one directory makes Clan
    // drop a line while Database waits 100 ms. Originals separated them too (Database "C:\Logs", Clan "C:").
    // If the subdirectory cannot be created, fall back to <LogPath>.
    if (strlen(logPath) + 6 < sizeof(logPath))
    {
        char clanPath[MAX_PATH];
        // Phase 009 Step 3c: bounded format (the length check above already makes it fit); if it did not
        // fit, the log would stay in <LogPath>, as when the folder cannot be made.
        if (SqlFormat(clanPath, sizeof(clanPath), "%s\\Clan", logPath) && DbConfMakeDirs(clanPath))
            strcpy(logPath, clanPath);
    }
    g_LogPath = logPath;
    DbConfLogHeader(&f, logPath, fromFile);
    DbConfReadCommon(&f, g_szServerName, sizeof(g_szServerName), NULL, NULL);
    int nOk = DbConfReadDbs(&f, s_dbs, (int)(sizeof(s_dbs) / sizeof(s_dbs[0])));
    DefaultLogPrintf("DbConfig (Clan): %d/%d DBs configured\r\n", nOk, (int)(sizeof(s_dbs) / sizeof(s_dbs[0])));
    return nOk;
}

const char *DbConnFmt(const char *server)
{
    return DbConfConnFormat(s_dbs, (int)(sizeof(s_dbs) / sizeof(s_dbs[0])), server);
}
