// Globals.cpp - global variables of Database.dll. Addresses refer to original binary.
// Group G0 infrastructure, 2026-12-10.
// D014 (007-01), INTENTIONALLY DIFFERS FROM ORIGINAL: DB config globals have no built-in defaults
// (original .data held default host, DB name, user, password). LoadDbConfig (Config.cpp) fills
// them from database.conf; unconfigured DBs stay empty and never connect.
#include "DatabaseDll.h"

// AccountDB
char g_szAccountIP[DB_STR_LEN];            // 0x1005E660
char g_szAccountID[DB_STR_LEN];            // 0x1005E6E0
char g_szAccountDBPWD[DB_STR_LEN];         // 0x1005E760
char g_szAccountDBName[DB_STR_LEN];        // 0x1005F0E8
// BillingDB
char g_szBillingIP[DB_STR_LEN];            // 0x1005E7E0
char g_szBillingID[DB_STR_LEN];            // 0x1005E860
char g_szBillingPWD[DB_STR_LEN];           // 0x1005E8E0
char g_szBillingDBName[DB_STR_LEN];        // 0x1005F168
// GameLogDB
char g_szLogIP[DB_STR_LEN];                // 0x1005E960
char g_szLogID[DB_STR_LEN];                // 0x1005E9E0
char g_szLogPWD[DB_STR_LEN];               // 0x1005EA60
char g_szLogDBName[DB_STR_LEN];            // 0x1005F268
// BillingLogDB
char g_szBillingLogIP[DB_STR_LEN];         // 0x1005EAE0
char g_szBillingLogID[DB_STR_LEN];         // 0x1005EB60
char g_szBillingLogPWD[DB_STR_LEN];        // 0x1005EBE0
char g_szBillingLogDBName[DB_STR_LEN];     // 0x1005F1E8
// GameManagement (original never read from registry, no export connects; no .conf section)
char g_szGameManagementIP[DB_STR_LEN];     // 0x1005EC60
char g_szGameManagementID[DB_STR_LEN];     // 0x1005ECE0
char g_szGameManagementPWD[DB_STR_LEN];    // 0x1005ED60
char g_szGameManagementDBName[DB_STR_LEN]; // 0x1005F2E8
// PCRoom
char g_szPCDBIP[DB_STR_LEN];               // 0x1005EDE0
char g_szPCDBID[DB_STR_LEN];               // 0x1005EE60
char g_szPCDBPWD[DB_STR_LEN];              // 0x1005EEE0
char g_szPCDBName[DB_STR_LEN];             // 0x1005F368
// PCRoomLog
char g_szPCLogIP[DB_STR_LEN];              // 0x1005EF60
char g_szPCLogID[DB_STR_LEN];              // 0x1005EFE0
char g_szPCLogPWD[DB_STR_LEN];             // 0x1005F060
char g_szPCLogDBName[DB_STR_LEN];          // 0x1005F3E8
// ITEMLogDB
char g_szItemLogDBName[DB_STR_LEN];        // 0x1005F468
char g_szItemLogIP[DB_STR_LEN];            // 0x1005F4E8
char g_szItemLogID[DB_STR_LEN];            // 0x1005F568
char g_szItemLogPWD[DB_STR_LEN];           // 0x1005F5E8
// Sod2Db
char g_szSODDBName[DB_STR_LEN];            // 0x1005F668
char g_szSODIP[DB_STR_LEN];                // 0x1005F6E8
char g_szSODID[DB_STR_LEN];                // 0x1005F768
char g_szSODPWD[DB_STR_LEN];               // 0x1005F7E8
// ClanDB
char g_szClanDBName[DB_STR_LEN];           // 0x1005F868
char g_szClanDBIP[DB_STR_LEN];             // 0x1005F8E8
char g_szClanDBID[DB_STR_LEN];             // 0x1005F968
char g_szClanDBPWD[DB_STR_LEN];            // 0x1005F9E8

// 0x1005F0E0 = 0xC8. All ADO functions set pConn->CommandTimeout = g_nCommandTimeout (vtbl+44).
int g_nCommandTimeout = 200;

// .bss (zero-initialized)
char    g_szServerName[SERVER_NAME_LEN];   // 0x10060218
CString g_LogPath;                         // 0x10060090 (assigned by LoadDbConfig, D014)
int     g_nCountryCheck;                   // 0x10060250
int     g_nPCCheck;                        // 0x10060254
int     g_nTimeGPCode;                     // 0x1006024C

char g_szGPCode[40];                       // 0x100600FC
char g_szCharName[80];                     // 0x10060124
char g_szUserID[44];                       // 0x10060174
char g_szIP[80];                           // 0x100601A0
char g_szUnknown1F0[40];                   // 0x100601F0

// Shared ItemLogDB connection used by LogITEM* (pre-declared before wave 2, 005-03).
int            g_nItemDBConnect;           // 0x10060274
char           g_szItemDBConn[1024];       // 0x10060278
_ConnectionPtr g_pItemDBConn;              // 0x10060678
