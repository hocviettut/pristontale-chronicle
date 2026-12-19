// Exports_K4.h - export prototypes for part K4, wave 2 (005-03).
// Implementations: K4.cpp. Arity and types derived from disassembly (cdecl, [ebp+arg_N]).
#pragma once

// Item log packets: LOGITEM, LOGGIFTITEM, LOGITEM_TRADE in LogItem.h (merged 005-03).

// 0x1001CA40. UsePeriod of PC bang at IP lpszIP (RegIPAddress, Active='1').
// Returns: UsePeriod; -1 if no row / NULL; 0 on ADO error.
DLLEXPORT int PCSearchIPTime(char *lpszIP);
// 0x1001D250. Like PCSearchIPTime, querying by RNo.
DLLEXPORT int PCSearchRNoTime(int nRNo);

// 0x1001DA60, 0x1001E400, 0x1001EA40, 0x1001F0B0: PCUseCount family (PCRoom DB).
// Param names 3-7 inferred from PCUseCountLog INSERT (same arg order). First three use only
// nRNo, lpszUserID (table prefix + log), lpszServerName (copied locally, unused), and lpszFlag (atoi, log).
DLLEXPORT int PCUseCountSearch(int nRNo, char *lpszUserID, char *lpszGameLogonID, char *lpszIP,
							   char *lpszServerName, char *lpszGPCode, int nUsePeriod, char *lpszFlag);
DLLEXPORT int PCUseCountInsert(int nRNo, char *lpszUserID, char *lpszGameLogonID, char *lpszIP,
							   char *lpszServerName, char *lpszGPCode, int nUsePeriod, char *lpszFlag);
DLLEXPORT int PCUseCountUpdate(int nRNo, char *lpszUserID, char *lpszGameLogonID, char *lpszIP,
							   char *lpszServerName, char *lpszGPCode, int nUsePeriod, char *lpszFlag);
DLLEXPORT int PCUseCountLog(int nRNo, char *lpszUserID, char *lpszGameLogonID, char *lpszIP,
							char *lpszServerName, char *lpszGPCode, int nUsePeriod, int nFlag);

// 0x1001FB80. Matches LPFN_SetGameUser in DllServer.cpp. lpszCID unused.
DLLEXPORT int SetGameUser(char *lpszPID, char *lpszCID, char *ServerName, char *pFlag);
// 0x100200A0. tTime: written to EditDay (localtime). StartDay receives server name (var_278 copy),
// not time (100201F9-10020229; original bug, preserved per D005).
DLLEXPORT int SetGameUser2(char *lpszPID, char *lpszServerName, char *pFlag, int nRNo, time_t tTime);

// 0x10020680. Sends HTTP GET to testuser.asp. Returns 0, or 2 on network error.
DLLEXPORT int SetCIInfo(char *lpszUserID);

// 0x10020A20. Opens ItemLogDB connection into *ppConn (usually &g_pItemDBConn).
// Returns: 1 opened (State != 0); 0 CreateInstance failed or closed after Open; -1 exception.
// nUnused: callers push g_nItemDBConnect, unread.
DLLEXPORT int ConnectSQLDB_Item(int nUnused, _ConnectionPtr *ppConn);

// 0x10020CD0. Gift item code (GiveYouItem, Flag='1'). Returns 1 and copies ItemCode to lpszItemCode;
// missing returns -1 and sets lpszItemCode = "-1".
// Phase 009: out-buffer contract = its only caller's buffer (LogITEMPostRecord, szItemCode[15]);
// GiveYouItem.ItemCode is an int (11 characters at most), so a value always fits.
#define GETGIVEYOUITEM_ITEMCODE_OUT	15
DLLEXPORT int GetGiveYouItem(int nGNo, char *lpszUserID, char *lpszServer, char *lpszItemCode);
// 0x10021540. Marks gift claimed (Flag='2'). Returns 0 (even after Execute), or -1 on error.
DLLEXPORT int SetGiveYouItem(int nGNo, char *lpszUserID, char *lpszServer);

// 0x10021A90, 0x10022650. Logs items to S?LogITEM<YY><MM> in ItemLogDB
// (shared connection g_pItemDBConn). lpszPID unused. Original leaves return value unset.
DLLEXPORT int LogITEMPostRecord(char *lpszPID, LOGGIFTITEM *lpGiftItem);
DLLEXPORT int LogITEMTradeRecord(char *lpszPID, LOGITEM_TRADE *lpLogItem);
