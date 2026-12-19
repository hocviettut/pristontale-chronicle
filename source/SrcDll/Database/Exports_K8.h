// Exports_K8.h - export prototypes for part K8, wave 2 (005-03).
// Implementations: K8.cpp. Arity and types derived from disassembly (arg_N, usage) and
// cross-checked with LPFN_* typedefs in DllServer.cpp. time_t: 4 bytes (_USE_32BIT_TIME_T), by value.
#pragma once

// 0x1003ED00. Reads RegIPAddress row (PCRoom) by userid / GPCode / RNo then inserts IPChangeLog
// (PCInsIPChangeLog). lpszRNo is numeric string (atoi). Returns 1 if 1 row read, else 0.
// Caller: PCCheck (pushes 3 args).
DLLEXPORT int PCIPChangeLog(char *lpszUserID, char *lpszGPCode, char *lpszRNo);

// 0x10041780. Like GameLog, but GUID passed by value (16 bytes) and formatted as string.
// Original leaves return value unset; eax stays 0 along all paths.
DLLEXPORT int GameLog_old(char *lpszPID, int lpszCharType, char *lpszCID, char *lpszGPCode,
						  char *lpszIP, GUID m_guid, int m_nServerPacket, int m_nClientPacket,
						  int nFlag);

// 0x10041E90. Matches LPFN_GameLog. nFlag 1: insert LogonLog<YY><MM>; > 1: insert LogoutLog<YY><MM>
// (GameLogDB); then logs a line to Log file. Empty m_guid: no-op. Returns 0.
DLLEXPORT int GameLog(char *lpszPID, int lpszCharType, char *lpszCID, char *lpszGPCode,
					  char *lpszIP, char *m_guid, int m_nServerPacket, int m_nClientPacket,
					  int nFlag);

// 0x100424C0. Like GameLog_old, timestamp from SYSTEMTIME passed by value (16 bytes).
DLLEXPORT int GameLogTime_old(char *lpszPID, int lpszCharType, char *lpszCID, char *lpszGPCode,
							  char *lpszIP, GUID m_guid, SYSTEMTIME stTime, int m_nServerPacket,
							  int m_nClientPacket, int nFlag);

// 0x10042B90. Like GameLog, timestamp from SYSTEMTIME passed by value (16 bytes).
// Does not skip empty m_guid (unlike GameLog).
DLLEXPORT int GameLogTime(char *lpszPID, int lpszCharType, char *lpszCID, char *lpszGPCode,
						  char *lpszIP, char *m_guid, SYSTEMTIME stTime, int m_nServerPacket,
						  int m_nClientPacket, int nFlag);

// 0x10043180. Matches LPFN_CharLog. Updates max Exp (GetGameUserMX / SetGameUserMX) then inserts
// CharGameRecordLg (GameLogDB) for nFlag 1/2/3. lpszServerName unused (original calls GetServerName). Returns 0.
DLLEXPORT int CharLog(char *lpszPID, int lpszCharType, char *lpszLID, char *lpszGPCode,
					  char *lpszIP, char *lpszServerName, int lpszGameLevel, int lpszExp,
					  int lpszGameMoney, int nFlag);

// 0x10043920. Matches LPFN_SQLLogout. lpszDisuseDay is 4-byte time_t by value
// (World.exe v142 pushed 8 bytes: see time_t finding in 005-01-PLAN). Always returns 1.
DLLEXPORT int SQLLogout(char *lpszPID, char *lpszCID, char *lpszIP, char *lpszGPCode,
						time_t lpszDisuseDay, int lpszUsePeriod, char *s_guid, int PCRNo);

// 0x10044080. Checks PC bang from g_szIP / g_szGPCode / g_szUserID (.bss); if expiring within 90s,
// switches billing plan. Reads only param 6 (atoi). Returns 0.
// UNCERTAIN: first 5 params unread, types and names inferred; no callers found in server code.
DLLEXPORT int PCCheck(char *lpszArg1, char *lpszArg2, char *lpszArg3, char *lpszArg4,
					  char *lpszArg5, char *lpszLeftTime);
