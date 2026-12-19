// DatabaseDll.h - shared declarations for rebuilt Database.dll
// Rebuilt from server/Database.dll (VC7.0, 2002-2003) via IDA, 2026-12-10.
// Addresses in comments refer to the original binary (imagebase 0x10000000).
// Thunk -> function map: re/dump/Database/thunks.md
#pragma once

#ifndef _USE_32BIT_TIME_T
#error "Database.dll requires 32-bit time_t (VC7). Define _USE_32BIT_TIME_T in the project."
#endif

#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <new>           // std::bad_alloc (D006)

// D013: ATL errors (CString OOM, invalid args, etc.) throw std::bad_alloc instead of
// CAtlException so D006's catch (std::bad_alloc &) catches them like the original:
// MFC70 mapped AtlThrow to CMemoryException / COleException, caught by CException*.
// Must appear before any ATL header. Measured: 005-02-SUMMARY.
#ifdef __ATLDEF_H__
#error "ATL header included before DatabaseDll.h: D013 AtlThrow override is ineffective."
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
// GetRegistryInfo (0x10035EB0) overrode them from registry on load; the binary connection format
// string was patched to "Data Source=(local)\SQLEXPRESS" (IP parameter pushed but ignored).
// Rebuilt:
// - LoadDbConfig (Config.cpp) reads database.conf beside the DLL; no registry reads, no built-in
//   defaults. Template: source/SrcDll/database.conf.example.
// - Call sites keep sprintf(sz, DbConnFmt(<IP>), <database>, <IP>): DbConnFmt picks SQL vs Windows
//   auth format matching the DB owning <IP>. <IP> is now the real Data Source.
// - Unconfigured DB: DbConnFmt returns nonexistent Provider so Open throws immediately without
//   network I/O; error enters the existing catch block (export fails as if disconnected).
// ---------------------------------------------------------------------------
int         LoadDbConfig(HMODULE hModule);           // Config.cpp, called in DllMain
const char *DbConnFmt(const char *server);           // Config.cpp

// ---------------------------------------------------------------------------
// Config globals (128 bytes each as in original; empty until LoadDbConfig populates them).
// Section name in database.conf noted above each group.
// ---------------------------------------------------------------------------
#define DB_STR_LEN 128

// AccountDB   ([AccountDB])
extern char g_szAccountIP[DB_STR_LEN];       // 0x1005E660
extern char g_szAccountID[DB_STR_LEN];       // 0x1005E6E0
extern char g_szAccountDBPWD[DB_STR_LEN];    // 0x1005E760
extern char g_szAccountDBName[DB_STR_LEN];   // 0x1005F0E8
// BillingDB   ([BillingDB])
extern char g_szBillingIP[DB_STR_LEN];       // 0x1005E7E0
extern char g_szBillingID[DB_STR_LEN];       // 0x1005E860
extern char g_szBillingPWD[DB_STR_LEN];      // 0x1005E8E0
extern char g_szBillingDBName[DB_STR_LEN];   // 0x1005F168
// GameLogDB   ([LogDB])
extern char g_szLogIP[DB_STR_LEN];           // 0x1005E960
extern char g_szLogID[DB_STR_LEN];           // 0x1005E9E0
extern char g_szLogPWD[DB_STR_LEN];          // 0x1005EA60
extern char g_szLogDBName[DB_STR_LEN];       // 0x1005F268
// BillingLogDB ([BillingLogDB])
extern char g_szBillingLogIP[DB_STR_LEN];    // 0x1005EAE0
extern char g_szBillingLogID[DB_STR_LEN];    // 0x1005EB60
extern char g_szBillingLogPWD[DB_STR_LEN];   // 0x1005EBE0
extern char g_szBillingLogDBName[DB_STR_LEN]; // 0x1005F1E8
// GameManagement (no section in .conf: original never read from registry, no export connects)
extern char g_szGameManagementIP[DB_STR_LEN];     // 0x1005EC60
extern char g_szGameManagementID[DB_STR_LEN];     // 0x1005ECE0
extern char g_szGameManagementPWD[DB_STR_LEN];    // 0x1005ED60
extern char g_szGameManagementDBName[DB_STR_LEN]; // 0x1005F2E8
// PCRoom      ([PCDB])
extern char g_szPCDBIP[DB_STR_LEN];          // 0x1005EDE0
extern char g_szPCDBID[DB_STR_LEN];          // 0x1005EE60
extern char g_szPCDBPWD[DB_STR_LEN];         // 0x1005EEE0
extern char g_szPCDBName[DB_STR_LEN];        // 0x1005F368
// PCRoomLog   ([PCLogDB])
extern char g_szPCLogIP[DB_STR_LEN];         // 0x1005EF60
extern char g_szPCLogID[DB_STR_LEN];         // 0x1005EFE0
extern char g_szPCLogPWD[DB_STR_LEN];        // 0x1005F060
extern char g_szPCLogDBName[DB_STR_LEN];     // 0x1005F3E8
// ITEMLogDB   ([ItemLogDB])
extern char g_szItemLogDBName[DB_STR_LEN];   // 0x1005F468
extern char g_szItemLogIP[DB_STR_LEN];       // 0x1005F4E8
extern char g_szItemLogID[DB_STR_LEN];       // 0x1005F568
extern char g_szItemLogPWD[DB_STR_LEN];      // 0x1005F5E8
// Sod2Db      ([SODDB])
extern char g_szSODDBName[DB_STR_LEN];       // 0x1005F668
extern char g_szSODIP[DB_STR_LEN];           // 0x1005F6E8
extern char g_szSODID[DB_STR_LEN];           // 0x1005F768
extern char g_szSODPWD[DB_STR_LEN];          // 0x1005F7E8
// ClanDB      ([ClanDB])
extern char g_szClanDBName[DB_STR_LEN];      // 0x1005F868
extern char g_szClanDBIP[DB_STR_LEN];        // 0x1005F8E8
extern char g_szClanDBID[DB_STR_LEN];        // 0x1005F968
extern char g_szClanDBPWD[DB_STR_LEN];       // 0x1005F9E8

#define SERVER_NAME_LEN 52                   // 0x10060218..0x1006024C = 0x34 bytes (UNCERTAIN: maybe char[50] + padding)
extern char    g_szServerName[SERVER_NAME_LEN]; // 0x10060218 ([Common] ServerName, "Error" if missing)
extern CString g_LogPath;                    // 0x10060090 ([Common] LogPath; fallback <DLL dir>\Logs; orig "C:\Logs")
extern int     g_nCountryCheck;              // 0x10060250 ([Common] CountryCheck, default 0)
extern int     g_nPCCheck;                   // 0x10060254 ([Common] PCCheck, default 0)
extern int     g_nCommandTimeout;            // 0x1005F0E0 = 200 (seconds), passed to put_CommandTimeout (vtbl+44)

extern int     g_nTimeGPCode;                // 0x1006024C, set to 1 when GPCode[5] == 'T' (SQLLogon, PCSearchGPCode, PCSearchIP); unread

// Global strings in .bss, passed only by address in the DLL (no direct stores; callees may write them).
// Named after usage (PCCheck, PCUse, GameLog lines). Sizes inferred from address spacing (UNCERTAIN).
extern char g_szGPCode[40];      // 0x100600FC  GetGPCode(g_szGPCode,..), PCIPChangeLog(..,g_szGPCode,..)
extern char g_szCharName[80];    // 0x10060124  UserUseTime(.., g_szCharName, ..) in PCUse
extern char g_szUserID[44];      // 0x10060174  SetBilling/SetGameUserGPCode/PCUPDateRegIP in PCCheck
extern char g_szIP[80];          // 0x100601A0  PCSearchIP(g_szIP, ..) in PCCheck
extern char g_szUnknown1F0[40];  // 0x100601F0  printed only in GameLog line (UNCERTAIN: meaning unknown)
// Shared ItemLogDB connection (LogITEMRecord/_old, LogITEMTradeRecord/_old, LogITEMPostRecord,
// ServerExit). Defined in Globals.cpp; callers must not redefine.
// Type _ConnectionPtr confirmed. Static dtor 0x1004D910 (atexit) is "if (p) p->Release()"
// (~_com_ptr_t pattern); all other calls go through E_POINTER check (operator->) and Release() in
// ServerExit 0x100294E0. No references outside those 6 LogITEM* / ServerExit functions and that dtor.
// g_nItemDBConnect: never written, always 0 (.text scan). Passed as unused arg 1 to
// ConnectSQLDB_Item and tested ">= 0" (always true) in LogITEM*.
// ConnectSQLDB_Item returns 1 (opened), 0 (failed), -1 (exception); all callers ignore return value.
extern int            g_nItemDBConnect;      // 0x10060274 always 0
extern char           g_szItemDBConn[1024];  // 0x10060278 ItemLogDB connection string (sprintf in ConnectSQLDB_Item)
extern _ConnectionPtr g_pItemDBConn;         // 0x10060678 shared ItemLogDB connection
// 0x10060260 AFX_EXTENSION_MODULE (MFC, omitted).

// ---------------------------------------------------------------------------
// Catch block convention: most functions have two catch handlers:
//   catch (_com_error e)      -> log error (preserved)
//   catch (CException *e)     -> MFC. D006: replaced with catch (std::bad_alloc &), keeping body
//                                (log text, return value) and dropping virtual slot 0 call on e.
//                                Tagged "// D006". Check real CATCH types in re/dump/Database/funcs/*.txt.
//                                Other exception types (e.g. CInternetException* in SODRecord_Web) are not D006.
// ---------------------------------------------------------------------------

// ---------------------------------------------------------------------------
// Logging. Each pair writes to "<LogPath>\<name><YYYYMMDD>.log", prefixed with "%02d%02d%02d|" (HHMMSS).
//   xxxPrint(str)        original formats "%02d%02d%02d|%s\r\n"
//   xxxPrintf(fmt, ...)  original formats "%02d%02d%02d|" then appends formatted string
// ---------------------------------------------------------------------------
void DefaultLogPrint(const char *str);                   // 0x10006900
void DefaultLogPrintf(const char *fmt, ...);             // 0x10006A40
void LogPrint(const char *str);                          // 0x10006C00 "Log"
void LogPrintf(const char *fmt, ...);                    // 0x10006D40
void LogErrorPrint(const char *str);                     // 0x10006F00 "LogError"
void LogErrorPrintf(const char *fmt, ...);               // 0x10007040
void BillingDBPrint(const char *str);                    // 0x10007200 "BillingDB"
void BillingDBPrintf(const char *fmt, ...);              // 0x10007340
void BillingDBErrorPrint(const char *str);               // 0x10007500 "BillingDBError"
void BillingDBErrorPrintf(const char *fmt, ...);         // 0x10007640
void GameManagementPrint(const char *str);               // 0x10007800 "GameManagement"
void GameManagementPrintf(const char *fmt, ...);         // 0x10007940
void GameManagementErrorPrint(const char *str);          // 0x10007B00 "GameManagementError"
void GameManagementErrorPrintf(const char *fmt, ...);    // 0x10007C40

// ---------------------------------------------------------------------------
// Non-exported utility helpers
// ---------------------------------------------------------------------------
// GetRegistryInfo (0x10035EB0) removed: replaced by LoadDbConfig (D014).
// Table prefix by userid[0]: '0'-'9' -> "[0...]", 'A'-'Z' (toupper) -> "<C>...", else -> "[9...]".
void GetGameUserTable(const char *userid, char *out);       // 0x10003A60 "%cGameUser"
void GetPersonalMemberTable(const char *userid, char *out); // 0x10003B00 "%cPersonalMember"
void GetChannelTable(const char *userid, char *out);        // 0x10003BD0 "%cChannel"
void  SafeFree(void **pp);                                  // 0x100038D0 free(*pp), *pp = NULL
// Trim ' ', '\t', '\r', '\n' in place; returns str (NULL if str is NULL or empty).
char *TrimLeft(char *str);                                  // 0x10003910 (via malloc copy)
char *TrimRight(char *str);                                 // 0x100039B0
char *TrimString(char *str);                                // 0x10003A20 TrimLeft then TrimRight (SQLLogon)
// Billing goods code from leading char (D/M -> "PTP-RU%s", G -> "PTG-RU%s", H -> "PTP-RT%s",
// else or len < 4 -> "0"). unused is copied to a local buffer and ignored.
void MakeBillingGoodsCode(const char *code, const char *unused, char *out); // 0x10003C90 (GetBillingNum)
// GM IP backdoor login; REMOVED, always returns 0 (see Utils.cpp).
int  IsDevBypassLogin(const char *password, const char *ip); // 0x10004060 (SQLLogon)
// Split IP range "a.b.c.d-e": prefix = "a.b.c", startOut/endOut = "%d" (min, max).
int  SplitIPRange(const char *ipRange, char *prefix, char *startOut, char *endOut); // 0x100045A0 (GetCountryIP, PCInsIPList), returns start != 0
// Append GameLog line to LogPrintf: "%d|guid|UserID|CharName|datetime|..|GPCode|IP\r\n".
void LogGameGuidLine(GUID guid, int flag);                  // 0x10035630 (GameLog_old, GameLogTime_old)
void LogGameGuidLineStr(const char *guid, int flag);        // 0x100357F0 (GameLog, GameLogTime)
// Format string into operator new buffer (caller operator delete[]). NULL on error/empty.
// Original 0x10004A40 estimated buffer length dynamically.
char *FormatStringAlloc(const char *fmt, va_list args);     // 0x10004A40

// ---------------------------------------------------------------------------
// Exported functions (including cross-export calls). Full declarations in Exports.h.
// ---------------------------------------------------------------------------
#include "LogItem.h"   // LogITEM* packet structs, used in Exports_K4/K5/K7.h
#include "Exports.h"
