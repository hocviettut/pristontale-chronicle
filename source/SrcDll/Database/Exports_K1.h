// Exports_K1.h - export prototypes for part K1, wave 2 (005-03).
// Implementations: K1.cpp. Arity and types derived from disassembly ([ebp+arg_N]) and intra-DLL callers.
#pragma once

// 0x10007E00. Disassembly reads only first 5 args; three call sites in SQLLogon push 7 (add esp, 1Ch).
// Kept at 7 params like Exports_G6a_extern.h. lpszGuid writes to column SNo.
DLLEXPORT int SetStartDayTime2(char *lpszUserID, time_t tStartTime, int nPCRNo,
							   char *lpszServerName, char *lpszGuid, char *lpszIP,
							   char *lpszGPCode);

// 0x10008370. Returns __int64 (edx:eax), matching LPFN_SiegeMoney in DllServer.cpp.
DLLEXPORT __int64 SiegeMoney(char *lpszPID, char *GameLogonID, __int64 lpszSiegeMoney, int Gubun);

// 0x10009B60. Matches LPFN_SiegeMoneyTax in DllServer.cpp.
DLLEXPORT int SiegeMoneyTax(char *lpszClanMarkNum, __int64 lpszMx, __int64 lpszAg, __int64 lpszSh,
							__int64 lpszPo1, __int64 lpszPo2, __int64 lpszPo3, __int64 lpszFo,
							__int64 lpszWp, __int64 lpszSk, __int64 lpszTt, __int64 lpszTax);

DLLEXPORT int GetUseID(char *lpszUserID);                                       // 0x1000A5B0

// 0x1000AE70. UNCERTAIN: param 2 (arg_4) is unread; type inferred.
DLLEXPORT int GetUserUseTime(char *lpszUserID, int nUnused, char *lpszServerName, char *lpszGPCode);

DLLEXPORT int GetGameUserRNo(char *lpszUserID);                                 // 0x1000B8C0
DLLEXPORT int GetGameUserInfo(char *lpszUserID);                                // 0x1000C0E0

// 0x1000C900. lpszStartDay / lpszEndDay receive "%d" (time_t).
// Phase 009 Step 3c: out-buffer contract. No caller anywhere (World.exe or this DLL, K025); the values are
// "%d" of a 32-bit time_t (at most 11 characters), not a column, so callers pass GETGAMER_DAY_OUT bytes.
#define GETGAMER_DAY_OUT			12
DLLEXPORT int GetGamer(char *lpszGameID, int nActive, char *lpszPortal, char *lpszStartDay, char *lpszEndDay);

// 0x1000D670. lpszChannel receives TABLE_NAME (or "0"). Returns 1 if PRISTONTALE_ID is non-null.
// Phase 009 Step 3c: out-buffer contract. World.exe does not call it (K025); the smallest caller buffer
// in this DLL is 50 (K8.cpp and Logon.cpp szChannel2 / szChannel[50]; Logon.cpp SQLLogon 51, K7.cpp 256).
// TABLE_NAME is varchar(20), so it always fits; a longer value gives "0" and 0, as no row does.
#define SEARCHCHANNEL_CHANNEL_OUT	50
DLLEXPORT int SearchChannelDetail(char *lpszUserID, char *lpszChannel);

DLLEXPORT int SetGamerActive(char *lpszGameID, int nActive, char *lpszPortal);   // 0x1000E110

// 0x1000E7D0. Callers (PCUse, SQLLogout) push (userid, g_szServerName).
DLLEXPORT int GetPCUseTime(char *lpszUserID, char *lpszServerName);
