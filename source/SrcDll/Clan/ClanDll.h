// ClanDll.h - shared declarations for rebuilt Clan.dll
// Rebuilt from server/Clan.dll (VC7.0, ~2003, MFC extension DLL) via IDA, 2026-12-10.
// Addresses in comments refer to the original binary (imagebase 0x10000000).
// Thunk -> function map: re/dump/Clan/thunks.md
// Do not include DatabaseDll.h: Clan owns separate globals and logging helpers.
#pragma once

#ifndef _USE_32BIT_TIME_T
#error "Clan.dll requires 32-bit time_t (VC7). Define _USE_32BIT_TIME_T in the project."
#endif

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <time.h>
#include <new>           // std::bad_alloc (D006)

// D013: ATL errors (CString OOM, invalid args, etc.) throw std::bad_alloc instead of
// CAtlException so D006's catch (std::bad_alloc &) catches them like the original:
// MFC70 mapped AtlThrow to CMemoryException / COleException, caught by CException*.
// Must appear before any ATL header. Measured: .planning/phases/005-rebuild-dll/005-02-SUMMARY.md.
#ifdef __ATLDEF_H__
#error "ATL header included before ClanDll.h: D013 AtlThrow override is ineffective."
#endif
#define _ATL_CUSTOM_THROW
namespace ATL
{
__declspec(noreturn) inline void WINAPI AtlThrow(HRESULT hr)
{
    (void)hr;
    throw std::bad_alloc();
}
}

#include <atlstr.h>      // CString (original used MFC70 CString)

#import "C:\\Program Files (x86)\\Common Files\\System\\ado\\msado15.dll" no_namespace rename("EOF", "EndOfFile")

#define DLLEXPORT extern "C" __declspec(dllexport)

// ---------------------------------------------------------------------------
// Config and connection string. INTENTIONALLY DIFFERS FROM ORIGINAL (D014, phase 007-01).
// Original: config variables had .data defaults (host, DB name, admin user, password),
// GetRegistryInfo (0x100099D0) overrode them from registry on load; the binary connection format
// string was patched to "Data Source=(local)\SQLEXPRESS" (IP parameter pushed but ignored).
// Rebuilt:
// - LoadDbConfig (Config.cpp) reads database.conf beside the DLL (shared with Database.dll:
//   [Common], [Default], [ClanDB]); no registry reads, no built-in DB defaults.
// - Call sites: sprintf(sz, DbConnFmt(g_szClanDBIP), g_szClanDBName, g_szClanDBIP). IP parameter
//   is now the real Data Source; format selects SQL vs Windows auth.
// - Unconfigured ClanDB: DbConnFmt returns nonexistent Provider so Open fails immediately without
//   network I/O; error enters the existing catch block.
// ---------------------------------------------------------------------------
int         LoadDbConfig(HMODULE hModule);           // Config.cpp, called in DllMain
const char *DbConnFmt(const char *server);           // Config.cpp

// ---------------------------------------------------------------------------
// Config globals (empty until LoadDbConfig fills them from [ClanDB]).
// ---------------------------------------------------------------------------
#define DB_STR_LEN 128

extern int  g_nCommandTimeout;               // 0x1001665C = 2 (put_CommandTimeout value)
extern char g_szClanDBIP[DB_STR_LEN];        // 0x10016660
extern char g_szClanDBID[DB_STR_LEN];        // 0x100166E0
extern char g_szClanDBPWD[DB_STR_LEN];       // 0x10016760
extern char g_szClanDBName[DB_STR_LEN];      // 0x100167E0

#define SERVER_NAME_LEN 100
extern char    g_szServerName[SERVER_NAME_LEN]; // 0x10016A98 ([Common] ServerName, "Error" if missing)
extern CString g_LogPath;                       // 0x10016C90 (<[Common] LogPath>\Clan; fallback <DLL dir>\Logs\Clan; orig "C:")

// Server names (Japanese Shift-JIS) compared against ServerName by exports.
// Written byte-by-byte with \x; string literal split before trailing digit so \x does not consume it.
#define SJIS_LUCIDY   "\x83\x8b\x83\x56\x83\x66\x83\x42"            // 0x100136C0 ルシディ
#define SJIS_SOPETIO  "\x83\x5c\x83\x79\x83\x65\x83\x42\x83\x49"    // 0x10013694 ソペティオ
#define SJIS_AWELL    "\x83\x41\x83\x45\x83\x46\x83\x8b"            // 0x1001366C アウェル
#define SJIS_LUCIDY4  SJIS_LUCIDY "4"                               // 0x10013644
#define SJIS_LUCIDY5  SJIS_LUCIDY "5"                               // 0x1001361C
#define SJIS_LUCIDY6  SJIS_LUCIDY "6"                               // 0x100135F4
#define SJIS_LUCIDY7  SJIS_LUCIDY "7"                               // 0x100135CC
#define SJIS_LUCIDY8  SJIS_LUCIDY "8"                               // 0x100135A4

// ---------------------------------------------------------------------------
// Logging. Each pair writes to "<LogPath>\<name><YYYYMMDD>.log", prefixed with "%02d%02d%02d|" (HHMMSS).
//   xxxPrint(str)        original formats "%02d%02d%02d|%s\r\n"
//   xxxPrintf(fmt, ...)  original writes "%02d%02d%02d|" followed by formatted message
// Original Clan.dll dump contains only these 5 functions. UNCERTAIN: whether other log functions
// (Log, LogError, BillingDB, GameManagement) were linker-stripped or never existed in Clan.dll.
// ---------------------------------------------------------------------------
void DefaultLogPrintf(const char *fmt, ...);             // 0x10004290 (prefix "")
void BillingDBErrorPrint(const char *str);               // 0x10004450 "BillingDBError"
void BillingDBErrorPrintf(const char *fmt, ...);         // 0x10004590 "BillingDBError"
void GameManagementErrorPrint(const char *str);          // 0x10004750 "GameManagementError"
void GameManagementErrorPrintf(const char *fmt, ...);    // 0x10004890 "GameManagementError"

// ---------------------------------------------------------------------------
// Non-exported utility helpers
// ---------------------------------------------------------------------------
// GetRegistryInfo (0x100099D0) removed: replaced by LoadDbConfig (D014).
char *FormatAlloc(const char *fmt, va_list args);        // 0x10002460 (allocated with new[], caller delete[])
char *EncodeShort(char *dst, const char *src);           // 0x10002950 (unreferenced; returns dst or NULL)
char *DecodeShort(char *dst, const char *src);           // 0x10002AD0 (unreferenced; returns dst or NULL)

// ---------------------------------------------------------------------------
// Exported functions (cdecl). World.exe signatures: SrcServer/src/Server/DllServer.cpp.
// ---------------------------------------------------------------------------
// Phase 009: out-buffer contract of GetServerName: szServerName holds SERVER_NAME_LEN bytes (the size of
// g_szServerName). Only this DLL calls it (World.exe does not import it, K025); every caller passes
// char[SERVER_NAME_LEN].
DLLEXPORT void GetServerName(char *szServerName);                                   // 0x100022B0
DLLEXPORT int  GetTicket();                                                         // 0x100022E0
DLLEXPORT int  ClanUserTicKet(char *lpszuserid, char *lpszChName, char *lpszIP,
                              int TicketNum, int gubun);                            // 0x10004AA0
DLLEXPORT int  ClanUserMarkNum(char *lpszuserid, char *lpszChName);                 // 0x100050D0
DLLEXPORT int  GetClanIDX(char *lpszuserid, char *lpszChName);                      // 0x10005F20
DLLEXPORT int  GetClanSubIDX(char *lpszuserid, char *lpszChName);                   // 0x10006A60
DLLEXPORT int  GetClanMainIDX(char *lpszuserid, char *lpszClanZang);                // 0x100075D0
DLLEXPORT int  ClanPointInsert(char *lpszuserid, char *lpszChName, char *lpszIP,
                               int TicketNum, int Cpoint);                          // 0x10008140
DLLEXPORT int  ClanUserLevel(char *lpszuserid, char *lpszChName, char *lpszIP,
                             int TicketNum, int ChLv);                              // 0x10008AA0
DLLEXPORT int  ClanPointDelete(char *lpszuserid, char *lpszChName);                 // 0x10009400
// Phase 009: out-buffer contract of ClanUserTicKets: lpszChName is rewritten in place (first ' doubled)
// and holds CLAN_CHNAME_LEN bytes: World.exe passes sCLAN_EVENT.szName[NAME_SIZE] (32, DllServer.cpp).
#define CLAN_CHNAME_LEN 32
DLLEXPORT int  ClanUserTicKets(char *lpszuserid, char *lpszChName, char *lpszIP,
                               int TicketNum, int gubun, int CharType, int CharLevel); // 0x10009DD0
