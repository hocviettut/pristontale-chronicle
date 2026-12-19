// Config.cpp - configure Database.dll from database.conf (D014, phase 007-01).
// INTENTIONALLY DIFFERS FROM ORIGINAL: original called GetRegistryInfo (0x10035EB0, removed) and used
// .data defaults (host, admin account, password). Here there are no built-in DB defaults; unconfigured
// DBs log an error and refuse to connect (DbConnFmt).
// Shared reader: source/SrcDll/Shared/DbConfig.cpp. Template: source/SrcDll/database.conf.example.
#include "DatabaseDll.h"
#include "../Shared/DbConfig.cpp"

static_assert(DB_STR_LEN == DBCONF_VAL_LEN, "g_sz* buffers must equal DBCONF_VAL_LEN");

// INI section -> buffer entry. GameManagement has no section: the original never read it from
// registry and no export connects to it (buffers remain empty).
static DbConfEntry s_dbs[] =
{
    { "AccountDB",    g_szAccountDBName,    g_szAccountIP,    g_szAccountID,    g_szAccountDBPWD,  DBCONF_AUTH_NONE },
    { "BillingDB",    g_szBillingDBName,    g_szBillingIP,    g_szBillingID,    g_szBillingPWD,    DBCONF_AUTH_NONE },
    { "LogDB",        g_szLogDBName,        g_szLogIP,        g_szLogID,        g_szLogPWD,        DBCONF_AUTH_NONE },   // GameLogDB
    { "BillingLogDB", g_szBillingLogDBName, g_szBillingLogIP, g_szBillingLogID, g_szBillingLogPWD, DBCONF_AUTH_NONE },
    { "PCDB",         g_szPCDBName,         g_szPCDBIP,       g_szPCDBID,       g_szPCDBPWD,       DBCONF_AUTH_NONE },   // PCRoom
    { "PCLogDB",      g_szPCLogDBName,      g_szPCLogIP,      g_szPCLogID,      g_szPCLogPWD,      DBCONF_AUTH_NONE },   // PCRoomLog
    { "ItemLogDB",    g_szItemLogDBName,    g_szItemLogIP,    g_szItemLogID,    g_szItemLogPWD,    DBCONF_AUTH_NONE },
    { "ClanDB",       g_szClanDBName,       g_szClanDBIP,     g_szClanDBID,     g_szClanDBPWD,     DBCONF_AUTH_NONE },
    { "SODDB",        g_szSODDBName,        g_szSODIP,        g_szSODID,        g_szSODPWD,        DBCONF_AUTH_NONE },   // Sod2Db
};

int LoadDbConfig(HMODULE hModule)
{
    DbConfFile f;
    char logPath[MAX_PATH];
    DbConfLocate(hModule, &f);
    int fromFile = DbConfReadLogPath(&f, logPath, sizeof(logPath));
    g_LogPath = logPath;
    DbConfLogHeader(&f, logPath, fromFile);
    DbConfReadCommon(&f, g_szServerName, sizeof(g_szServerName), &g_nCountryCheck, &g_nPCCheck);
    int nOk = DbConfReadDbs(&f, s_dbs, (int)(sizeof(s_dbs) / sizeof(s_dbs[0])));
    DefaultLogPrintf("DbConfig: %d/%d DBs configured\r\n", nOk, (int)(sizeof(s_dbs) / sizeof(s_dbs[0])));
    return nOk;
}

const char *DbConnFmt(const char *server)
{
    return DbConfConnFormat(s_dbs, (int)(sizeof(s_dbs) / sizeof(s_dbs[0])), server);
}
