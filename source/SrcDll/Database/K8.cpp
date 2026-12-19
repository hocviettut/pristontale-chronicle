// K8.cpp - part K8 (005-03): PCIPChangeLog, GameLog_old, GameLog, GameLogTime_old, GameLogTime,
// CharLog, SQLLogout, PCCheck.
// Reconstructed from server/Database.dll (VC7) per re/dump/Database/funcs, 2026-12-11.
// Faithful reconstruction: preserves original behavior, including bugs. Fixes will follow in a later step.
//
// Connections: GameLog* / CharLog use g_szLogDBName / g_szLogIP / g_szLogID / g_szLogPWD
// (0x1005F268 / 0x1005E960 / 0x1005E9E0 / 0x1005EA60); PCIPChangeLog uses g_szPCDB*
// (0x1005F368 / 0x1005EDE0 / 0x1005EE60 / 0x1005EEE0). Verified against push operands in machine code.
#include "DatabaseDll.h"
#include "../../Shared/SqlSafe.h"

// Original checks "has value" with two comparisons: vt != VT_NULL then vt != VT_EMPTY.
#define VT_HAS_VALUE(v)		((v).vt != VT_NULL && (v).vt != VT_EMPTY)

// ===========================================================================
// 0x1003ED00, size 0x21F5
// Reads active RegIPAddress row (Active='1') for userid / GPCode / RNo in PCRoom,
// then copies columns to IPChangeLog via PCInsIPChangeLog(..., 1).
// Returns: 1 if exactly 1 row read (PCInsIPChangeLog called)
//          0 if no row, object creation / connection open failure, or ADO error (catch)
// ===========================================================================
DLLEXPORT int PCIPChangeLog(char *lpszUserID, char *lpszGPCode, char *lpszRNo)
{
	_ConnectionPtr pConn = NULL;	// var_24
	_RecordsetPtr pRs = NULL;		// var_18
	char szConnect[1024] = "";		// var_5B8
	int bRowOK = 0;					// var_4C

	// Declaration order matches VariantInit order in original (= destructor order).
	_variant_t vRNo;				// var_F8
	_variant_t vMinNum;				// var_1A8
	_variant_t vGPCode;				// var_198
	_variant_t vIPAddress1;			// var_D8
	_variant_t vIPAddress2;			// var_B8
	_variant_t vIPAddress3;			// var_178
	_variant_t vBonusIP;			// var_138
	_variant_t vIPCount;			// var_168
	_variant_t vAddIPCount;			// var_148
	_variant_t vRegistDay;			// var_A8
	_variant_t vDisuseDay;			// var_128
	_variant_t vUsePeriod;			// var_E8
	_variant_t vIdx;				// var_118
	_variant_t vPMNo;				// var_C8
	_variant_t vPPMNo;				// var_158
	_variant_t vPid;				// var_188
	_variant_t vFlag;				// var_108

	_bstr_t bstrIPAddress1 = "";	// var_60
	_bstr_t bstrIPAddress2 = "";	// var_68
	_bstr_t bstrIPAddress3 = "";	// var_50
	_bstr_t bstrBonusIP = "";		// var_74
	_bstr_t bstrRegistDay = "";		// var_64
	_bstr_t bstrDisuseDay = "";		// var_5C
	int nUsePeriod = 0;				// var_98
	_bstr_t bstrPMNo = "";			// var_54
	_bstr_t bstrPPMNo = "";			// var_70
	_bstr_t bstrPid = "";			// var_58
	_bstr_t bstrFlag = "";			// var_6C

	// Original reassigns vt = VT_EMPTY for all 17 vars (redundant, kept per machine code).
	vRNo.vt = VT_EMPTY;
	vMinNum.vt = VT_EMPTY;
	vGPCode.vt = VT_EMPTY;
	vIPAddress1.vt = VT_EMPTY;
	vIPAddress2.vt = VT_EMPTY;
	vIPAddress3.vt = VT_EMPTY;
	vBonusIP.vt = VT_EMPTY;
	vIPCount.vt = VT_EMPTY;
	vAddIPCount.vt = VT_EMPTY;
	vRegistDay.vt = VT_EMPTY;
	vDisuseDay.vt = VT_EMPTY;
	vUsePeriod.vt = VT_EMPTY;
	vIdx.vt = VT_EMPTY;
	vPMNo.vt = VT_EMPTY;
	vPPMNo.vt = VT_EMPTY;
	vPid.vt = VT_EMPTY;
	vFlag.vt = VT_EMPTY;

	// Original pushed extra g_szPCDBIP though format string has only one %s; now Data Source (D014, see DatabaseDll.h).
	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);

	char szQuery[2048] = "";		// var_DB8
	// Phase 009: a rejected query returns 0, as the catch path does (nothing is open yet).
	if (!SqlFormat(szQuery, sizeof(szQuery),
		" SELECT TOP 1 RNo, MinNum, GPCode, IPAddress1, IPAddress2, IPAddress3, BonusIP,  IPCount, AddIPCount, CONVERT(char(19), RegistDay, 120) AS RegistDay ,  CONVERT(char(19), DisuseDay, 120) AS DisuseDay, UsePeriod,  Idx, PMNo, PPMNo, Pid, Flag FROM RegIPAddress  WHERE userid = '%s' AND GPCode = '%s' AND RNo = %d AND Active='1'  ORDER BY RNo ASC",
		SqlLit(lpszUserID), SqlLit(lpszGPCode), atoi(lpszRNo)))
		return 0;

	try
	{
		HRESULT hrCon = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (FAILED(hrCon) || FAILED(hrRs))
		{
			DefaultLogPrint("DB open Error \r\n");
			// Original prints two lines when corresponding HRESULT SUCCEEDS (inverted sense); preserved.
			if (SUCCEEDED(hrCon))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);

			if (pConn->State == adStateClosed)
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
			else
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);

				if (pRs->RecordCount == 1)
				{
					vRNo        = pRs->Fields->GetItem("RNo")->Value;
					vMinNum     = pRs->Fields->GetItem("MinNum")->Value;
					vGPCode     = pRs->Fields->GetItem("GPCode")->Value;
					vIPAddress1 = pRs->Fields->GetItem("IPAddress1")->Value;
					vIPAddress2 = pRs->Fields->GetItem("IPAddress2")->Value;
					vIPAddress3 = pRs->Fields->GetItem("IPAddress3")->Value;
					vBonusIP    = pRs->Fields->GetItem("BonusIP")->Value;
					vIPCount    = pRs->Fields->GetItem("IPCount")->Value;
					vAddIPCount = pRs->Fields->GetItem("AddIPCount")->Value;
					vRegistDay  = pRs->Fields->GetItem("RegistDay")->Value;
					vDisuseDay  = pRs->Fields->GetItem("DisuseDay")->Value;
					vUsePeriod  = pRs->Fields->GetItem("UsePeriod")->Value;
					vIdx        = pRs->Fields->GetItem("Idx")->Value;
					vPMNo       = pRs->Fields->GetItem("PMNo")->Value;
					vPPMNo      = pRs->Fields->GetItem("PPMNo")->Value;
					vPid        = pRs->Fields->GetItem("Pid")->Value;
					vFlag       = pRs->Fields->GetItem("Flag")->Value;
					bRowOK = 1;
				}
				else
				{
					bRowOK = 0;
				}
			}
		}
	}
	catch (_com_error e)	// FuncInfo: caught by value, funclet 0x10040A5D
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		return 0;			// funclet jumps directly to variable cleanup, returns 0 (no Close)
	}
	// D006: original catches CException* (MFC70), funclet 0x10040CB4: logs then calls virtual slot 0 on e
	// (discards result, no Delete()): omit that call. Then returns 0 like the branch above.
	catch (std::bad_alloc &)
	{
		DefaultLogPrintf("DB Error CException %s\r\n", szQuery);
		return 0;
	}

	if (pRs)
	{
		if (pRs->State == adStateOpen)
			pRs->Close();
		pRs.Release();
	}
	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	if (!bRowOK)
		return 0;

	// Outside try block (as in original): conversion errors here are not caught.
	_bstr_t bstrMinNum(vMinNum);	// no NULL check (as in original)
	_bstr_t bstrGPCode(vGPCode);	// no NULL check (as in original)
	if (VT_HAS_VALUE(vIPAddress1))
		bstrIPAddress1 = vIPAddress1;
	if (VT_HAS_VALUE(vIPAddress2))
		bstrIPAddress2 = vIPAddress2;
	if (VT_HAS_VALUE(vIPAddress3))
		bstrIPAddress3 = vIPAddress3;
	if (VT_HAS_VALUE(vBonusIP))
		bstrBonusIP = vBonusIP;
	// Original converts type (operator int, VT_INT) and discards result; converts again in PCInsIPChangeLog call.
	int nIPCount = vIPCount;
	int nAddIPCount = vAddIPCount;
	if (VT_HAS_VALUE(vRegistDay))
		bstrRegistDay = vRegistDay;
	if (VT_HAS_VALUE(vDisuseDay))
		bstrDisuseDay = vDisuseDay;
	if (VT_HAS_VALUE(vUsePeriod))
		nUsePeriod = vUsePeriod;
	int nIdx = vIdx;
	int nRNo = vRNo;
	(void)nIPCount;
	(void)nAddIPCount;
	(void)nIdx;
	(void)nRNo;
	if (VT_HAS_VALUE(vPMNo))
		bstrPMNo = vPMNo;
	if (VT_HAS_VALUE(vPPMNo))
		bstrPPMNo = vPPMNo;
	if (VT_HAS_VALUE(vPid))
		bstrPid = vPid;
	if (VT_HAS_VALUE(vFlag))
		bstrFlag = vFlag;

	PCInsIPChangeLog(lpszUserID, (char *)bstrMinNum, (char *)bstrGPCode,
					 (char *)bstrIPAddress1, (char *)bstrIPAddress2, (char *)bstrIPAddress3,
					 (char *)bstrBonusIP, (int)vIPCount, (int)vAddIPCount,
					 (char *)bstrRegistDay, (char *)bstrDisuseDay, nUsePeriod,
					 (int)vIdx, (int)vRNo, (char *)bstrPMNo, (char *)bstrPPMNo,
					 (char *)bstrPid, (char *)bstrFlag, 1);
	return 1;
}

// ===========================================================================
// 0x10041780, size 0x596
// Like GameLog; GUID passed by value, formatted into szUid as SNo.
// Does not check empty GUID. Returns 0 (original has no explicit return; eax is always 0).
// ===========================================================================
DLLEXPORT int GameLog_old(char *lpszPID, int lpszCharType, char *lpszCID, char *lpszGPCode,
						  char *lpszIP, GUID m_guid, int m_nServerPacket, int m_nClientPacket,
						  int nFlag)
{
	char szUid[1024];				// var_A94 (uninitialized)

	DefaultLogPrint("GameLog_old");
	// Original passes 11 GUID parts TWICE to sprintf (22 args, trailing 11 redundant); preserved.
	// Phase 009: bounded builders (D026); a failed piece returns 0 before any connection opens.
	if (!SqlFormat(szUid, sizeof(szUid), "%08lX-%04X-%04x-%02X%02X-%02X%02X%02X%02X%02X%02X",
			m_guid.Data1, m_guid.Data2, m_guid.Data3,
			m_guid.Data4[0], m_guid.Data4[1], m_guid.Data4[2], m_guid.Data4[3],
			m_guid.Data4[4], m_guid.Data4[5], m_guid.Data4[6], m_guid.Data4[7],
			m_guid.Data1, m_guid.Data2, m_guid.Data3,
			m_guid.Data4[0], m_guid.Data4[1], m_guid.Data4[2], m_guid.Data4[3],
			m_guid.Data4[4], m_guid.Data4[5], m_guid.Data4[6], m_guid.Data4[7]))
		return 0;
	DefaultLogPrintf("szUid [%s] \r\n", szUid);

	time_t tNow;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	int nYear = ptm->tm_year + 1900;
	int nMon = ptm->tm_mon + 1;
	int nDay = ptm->tm_mday;
	int nHour = ptm->tm_hour;
	int nMin = ptm->tm_min;
	int nSec = ptm->tm_sec;

	char szYear[10] = "";			// var_44
	char szYY[10] = "";				// var_34
	char szTable[40] = "";			// var_84
	char szConnect[1024] = "";		// var_694
	char szQuery[2096] = "";		// var_12C4

	if (!SqlFormat(szYear, sizeof(szYear), "%04d", nYear))
		return 0;
	strncpy(szYY, szYear + 2, 2);	// last 2 digits of year
	char szTime[512] = "";			// var_294
	szYY[2] = '\0';
	if (!SqlFormat(szTime, sizeof(szTime), "%02d-%02d-%04d %02d:%02d:%02d", nMon, nDay, nYear, nHour, nMin, nSec))
		return 0;

	// Original pushed extra g_szLogIP though format string has only one %s; now Data Source (D014, see DatabaseDll.h).
	sprintf(szConnect, DbConnFmt(g_szLogIP), g_szLogDBName, g_szLogIP);

	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_38, unused
	bool bSqlFailed = false;		// phase 009: SqlFormat rejected the query

	try
	{
		if (SUCCEEDED(pConn.CreateInstance(__uuidof(Connection))))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szLogID, g_szLogPWD, adConnectUnspecified);

			if (pConn->State)
			{
				if (nFlag == 1)
				{
					if (!SqlFormat(szTable, sizeof(szTable), "LogonLog%s%02d", szYY, nMon) ||
						!SqlFormat(szQuery, sizeof(szQuery),
						"insert into %s(SNo, GameLogonID,GPCode, UserID, CharType, LogonTime, ServerName, IP ) values('%s','%s','%s','%s', %d, '%s','%s','%s')",
						szTable, SqlLit(szUid), SqlLit(lpszCID), SqlLit(lpszGPCode), SqlLit(lpszPID), lpszCharType, SqlLit(szTime),
						SqlLit(g_szServerName), SqlLit(lpszIP)))
					{
						bSqlFailed = true;
					}
					else
					{
						VARIANT vRecordsAffected;
						VariantInit(&vRecordsAffected);
						pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
				}
				else if (nFlag > 1)
				{
					if (!SqlFormat(szTable, sizeof(szTable), "LogoutLog%s%02d", szYY, nMon) ||
						!SqlFormat(szQuery, sizeof(szQuery),
						"insert into %s(SNo, LogoutTime, SPacket, CPacket) values('%s','%s',%d ,%d )",
						szTable, SqlLit(szUid), SqlLit(szTime), m_nServerPacket, m_nClientPacket))
					{
						bSqlFailed = true;
					}
					else
					{
						VARIANT vRecordsAffected;
						VariantInit(&vRecordsAffected);
						pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
				}
				// A rejected query takes the failed-Execute path: no guid log line, then close.
				if (bSqlFailed)
					DefaultLogPrint("Log Error: SQL argument rejected\r\n");
				else
					LogGameGuidLine(m_guid, nFlag);
			}
		}
	}
	catch (_com_error e)	// FuncInfo: caught by value, funclet 0x10041C0C
	{
		DefaultLogPrintf("Log Error %s %s \r\n", (const char *)e.Description(), szQuery);
	}
	// D006: original catches CException* (MFC70), funclet 0x10041C58: only calls virtual slot 0 on e
	// (discards result, no Delete()): omit that call, empty body.
	catch (std::bad_alloc &)
	{
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return 0;
}

// ===========================================================================
// 0x10041E90, size 0x4E3
// nFlag 1: insert LogonLog<YY><MM>; nFlag > 1: insert LogoutLog<YY><MM> (GameLogDB).
// Once connection opens, also writes a line to Log file (LogGameGuidLineStr), for all nFlag.
// Empty m_guid: returns immediately. Returns 0 (original has no explicit return; eax is always 0).
// ===========================================================================
DLLEXPORT int GameLog(char *lpszPID, int lpszCharType, char *lpszCID, char *lpszGPCode,
					  char *lpszIP, char *m_guid, int m_nServerPacket, int m_nClientPacket,
					  int nFlag)
{
	if (!strcmp(m_guid, ""))
		return 0;

	time_t tNow;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	int nYear = ptm->tm_year + 1900;
	int nMon = ptm->tm_mon + 1;
	int nDay = ptm->tm_mday;
	int nHour = ptm->tm_hour;
	int nMin = ptm->tm_min;
	int nSec = ptm->tm_sec;

	char szYear[10] = "";			// var_44
	char szYY[10] = "";				// var_30
	char szTable[40] = "";			// var_84
	char szConnect[1024] = "";		// var_694
	char szQuery[2096] = "";		// var_EC4

	if (!SqlFormat(szYear, sizeof(szYear), "%04d", nYear))
		return 0;
	strncpy(szYY, szYear + 2, 2);	// last 2 digits of year
	char szTime[512] = "";			// var_294
	szYY[2] = '\0';
	if (!SqlFormat(szTime, sizeof(szTime), "%02d-%02d-%04d %02d:%02d:%02d", nMon, nDay, nYear, nHour, nMin, nSec))
		return 0;

	// Original pushed extra g_szLogIP though format string has only one %s; now Data Source (D014, see DatabaseDll.h).
	sprintf(szConnect, DbConnFmt(g_szLogIP), g_szLogDBName, g_szLogIP);

	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_38, unused
	bool bSqlFailed = false;		// phase 009: SqlFormat rejected the query

	try
	{
		if (SUCCEEDED(pConn.CreateInstance(__uuidof(Connection))))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szLogID, g_szLogPWD, adConnectUnspecified);

			if (pConn->State)
			{
				if (nFlag == 1)
				{
					if (!SqlFormat(szTable, sizeof(szTable), "LogonLog%s%02d", szYY, nMon) ||
						!SqlFormat(szQuery, sizeof(szQuery),
						"insert into %s(SNo, GameLogonID,GPCode, UserID, CharType, LogonTime, ServerName, IP ) values('%s','%s','%s','%s', %d, '%s','%s','%s')",
						szTable, SqlLit(m_guid), SqlLit(lpszCID), SqlLit(lpszGPCode), SqlLit(lpszPID), lpszCharType, SqlLit(szTime),
						SqlLit(g_szServerName), SqlLit(lpszIP)))
					{
						bSqlFailed = true;
					}
					else
					{
						VARIANT vRecordsAffected;
						VariantInit(&vRecordsAffected);
						pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
				}
				else if (nFlag > 1)
				{
					if (!SqlFormat(szTable, sizeof(szTable), "LogoutLog%s%02d", szYY, nMon) ||
						!SqlFormat(szQuery, sizeof(szQuery),
						"insert into %s(SNo, LogoutTime, SPacket, CPacket) values('%s','%s',%d ,%d )",
						szTable, SqlLit(m_guid), SqlLit(szTime), m_nServerPacket, m_nClientPacket))
					{
						bSqlFailed = true;
					}
					else
					{
						VARIANT vRecordsAffected;
						VariantInit(&vRecordsAffected);
						pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
				}
				// A rejected query takes the failed-Execute path: no guid log line, then close.
				if (bSqlFailed)
					DefaultLogPrint("Log Error: SQL argument rejected\r\n");
				else
					LogGameGuidLineStr(m_guid, nFlag);
			}
		}
	}
	catch (_com_error e)	// FuncInfo: caught by value, funclet 0x1004226B
	{
		DefaultLogPrintf("Log Error %s %s \r\n", (const char *)e.Description(), szQuery);
	}
	// D006: original catches CException* (MFC70), funclet 0x100422B7: only calls virtual slot 0 on e
	// (discards result, no Delete()): omit that call, empty body.
	catch (std::bad_alloc &)
	{
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return 0;
}

// ===========================================================================
// 0x100424C0, size 0x56A
// Like GameLog_old; date-time taken from stTime (SYSTEMTIME by value), does not use system clock.
// Returns 0 (original has no explicit return; eax is always 0).
// ===========================================================================
DLLEXPORT int GameLogTime_old(char *lpszPID, int lpszCharType, char *lpszCID, char *lpszGPCode,
							  char *lpszIP, GUID m_guid, SYSTEMTIME stTime, int m_nServerPacket,
							  int m_nClientPacket, int nFlag)
{
	char szUid[1024];				// var_A90 (uninitialized)

	DefaultLogPrint("GameLogTime======================");
	// Original passes 11 GUID parts TWICE to sprintf (22 args, trailing 11 redundant); preserved.
	// Phase 009: bounded builders (D026); a failed piece returns 0 before any connection opens.
	if (!SqlFormat(szUid, sizeof(szUid), "%08lX-%04X-%04x-%02X%02X-%02X%02X%02X%02X%02X%02X",
			m_guid.Data1, m_guid.Data2, m_guid.Data3,
			m_guid.Data4[0], m_guid.Data4[1], m_guid.Data4[2], m_guid.Data4[3],
			m_guid.Data4[4], m_guid.Data4[5], m_guid.Data4[6], m_guid.Data4[7],
			m_guid.Data1, m_guid.Data2, m_guid.Data3,
			m_guid.Data4[0], m_guid.Data4[1], m_guid.Data4[2], m_guid.Data4[3],
			m_guid.Data4[4], m_guid.Data4[5], m_guid.Data4[6], m_guid.Data4[7]))
		return 0;
	DefaultLogPrintf("szUid [%s] \r\n", szUid);

	time_t tNow;
	time(&tNow);
	localtime(&tNow);				// result unused (as in original)

	char szYear[10] = "";
	char szYY[10] = "";
	char szTable[40] = "";
	char szConnect[1024] = "";
	char szQuery[2096] = "";

	if (!SqlFormat(szYear, sizeof(szYear), "%04d", stTime.wYear))
		return 0;
	strncpy(szYY, szYear + 2, 2);	// last 2 digits of year
	char szTime[512] = "";
	szYY[2] = '\0';
	if (!SqlFormat(szTime, sizeof(szTime), "%04d-%02d-%02d %02d:%02d:%02d", stTime.wYear, stTime.wMonth, stTime.wDay,
			stTime.wHour, stTime.wMinute, stTime.wSecond))
		return 0;

	// Original pushed extra g_szLogIP though format string has only one %s; now Data Source (D014, see DatabaseDll.h).
	sprintf(szConnect, DbConnFmt(g_szLogIP), g_szLogDBName, g_szLogIP);

	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_24, unused
	bool bSqlFailed = false;		// phase 009: SqlFormat rejected the query

	try
	{
		if (SUCCEEDED(pConn.CreateInstance(__uuidof(Connection))))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szLogID, g_szLogPWD, adConnectUnspecified);

			if (pConn->State)
			{
				if (nFlag == 1)
				{
					if (!SqlFormat(szTable, sizeof(szTable), "LogonLog%s%02d", szYY, stTime.wMonth) ||
						!SqlFormat(szQuery, sizeof(szQuery),
						"insert into %s(SNo, GameLogonID,GPCode, UserID, CharType, LogonTime, ServerName, IP ) values('%s','%s','%s','%s', %d, '%s','%s','%s')",
						szTable, SqlLit(szUid), SqlLit(lpszCID), SqlLit(lpszGPCode), SqlLit(lpszPID), lpszCharType, SqlLit(szTime),
						SqlLit(g_szServerName), SqlLit(lpszIP)))
					{
						bSqlFailed = true;
					}
					else
					{
						VARIANT vRecordsAffected;
						VariantInit(&vRecordsAffected);
						pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
				}
				else if (nFlag > 1)
				{
					if (!SqlFormat(szTable, sizeof(szTable), "LogoutLog%s%02d", szYY, stTime.wMonth) ||
						!SqlFormat(szQuery, sizeof(szQuery),
						"insert into %s(SNo, LogoutTime, SPacket, CPacket) values('%s','%s',%d ,%d )",
						szTable, SqlLit(szUid), SqlLit(szTime), m_nServerPacket, m_nClientPacket))
					{
						bSqlFailed = true;
					}
					else
					{
						VARIANT vRecordsAffected;
						VariantInit(&vRecordsAffected);
						pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
				}
				// A rejected query takes the failed-Execute path: no guid log line, then close.
				if (bSqlFailed)
					DefaultLogPrint("Log Error: SQL argument rejected\r\n");
				else
					LogGameGuidLine(m_guid, nFlag);
			}
		}
	}
	catch (_com_error e)	// FuncInfo: caught by value, funclet 0x10042920
	{
		DefaultLogPrintf("Log Error %s %s \r\n", (const char *)e.Description(), szQuery);
	}
	// D006: original catches CException* (MFC70), funclet 0x1004296C: only calls virtual slot 0 on e
	// (discards result, no Delete()): omit that call, empty body.
	catch (std::bad_alloc &)
	{
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return 0;
}

// ===========================================================================
// 0x10042B90, size 0x4BE
// Like GameLog; date-time taken from stTime (SYSTEMTIME by value). Does not check empty m_guid.
// Returns 0 (original has no explicit return; eax is always 0).
// ===========================================================================
DLLEXPORT int GameLogTime(char *lpszPID, int lpszCharType, char *lpszCID, char *lpszGPCode,
						  char *lpszIP, char *m_guid, SYSTEMTIME stTime, int m_nServerPacket,
						  int m_nClientPacket, int nFlag)
{
	time_t tNow;
	time(&tNow);
	localtime(&tNow);				// result unused (as in original)

	char szYear[10] = "";			// var_40
	char szYY[10] = "";				// var_2C
	char szTable[40] = "";			// var_80
	char szConnect[1024] = "";		// var_690
	char szQuery[2096] = "";		// var_EC0

	if (!SqlFormat(szYear, sizeof(szYear), "%04d", stTime.wYear))
		return 0;
	strncpy(szYY, szYear + 2, 2);	// last 2 digits of year
	char szTime[512] = "";			// var_290
	szYY[2] = '\0';
	if (!SqlFormat(szTime, sizeof(szTime), "%04d-%02d-%02d %02d:%02d:%02d", stTime.wYear, stTime.wMonth, stTime.wDay,
			stTime.wHour, stTime.wMinute, stTime.wSecond))
		return 0;

	// Original pushed extra g_szLogIP though format string has only one %s; now Data Source (D014, see DatabaseDll.h).
	sprintf(szConnect, DbConnFmt(g_szLogIP), g_szLogDBName, g_szLogIP);

	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_4C, unused
	bool bSqlFailed = false;		// phase 009: SqlFormat rejected the query

	try
	{
		if (SUCCEEDED(pConn.CreateInstance(__uuidof(Connection))))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szLogID, g_szLogPWD, adConnectUnspecified);

			if (pConn->State)
			{
				if (nFlag == 1)
				{
					if (!SqlFormat(szTable, sizeof(szTable), "LogonLog%s%02d", szYY, stTime.wMonth) ||
						!SqlFormat(szQuery, sizeof(szQuery),
						"insert into %s(SNo, GameLogonID,GPCode, UserID, CharType, LogonTime, ServerName, IP ) values('%s','%s','%s','%s', %d, '%s','%s','%s')",
						szTable, SqlLit(m_guid), SqlLit(lpszCID), SqlLit(lpszGPCode), SqlLit(lpszPID), lpszCharType, SqlLit(szTime),
						SqlLit(g_szServerName), SqlLit(lpszIP)))
					{
						bSqlFailed = true;
					}
					else
					{
						VARIANT vRecordsAffected;
						VariantInit(&vRecordsAffected);
						pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
				}
				else if (nFlag > 1)
				{
					if (!SqlFormat(szTable, sizeof(szTable), "LogoutLog%s%02d", szYY, stTime.wMonth) ||
						!SqlFormat(szQuery, sizeof(szQuery),
						"insert into %s(SNo, LogoutTime, SPacket, CPacket) values('%s','%s',%d ,%d )",
						szTable, SqlLit(m_guid), SqlLit(szTime), m_nServerPacket, m_nClientPacket))
					{
						bSqlFailed = true;
					}
					else
					{
						VARIANT vRecordsAffected;
						VariantInit(&vRecordsAffected);
						pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
				}
				// A rejected query takes the failed-Execute path: no guid log line, then close.
				if (bSqlFailed)
					DefaultLogPrint("Log Error: SQL argument rejected\r\n");
				else
					LogGameGuidLineStr(m_guid, nFlag);
			}
		}
	}
	catch (_com_error e)	// FuncInfo: caught by value, funclet 0x10042FF5
	{
		DefaultLogPrintf("Log Error %s %s \r\n", (const char *)e.Description(), szQuery);
	}
	// D006: original catches CException* (MFC70), funclet 0x10043041: only calls virtual slot 0 on e
	// (discards result, no Delete()): omit that call, empty body.
	catch (std::bad_alloc &)
	{
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return 0;
}

// ===========================================================================
// 0x10043180, size 0x60B
// Updates character's max Exp (SetGameUserMX if GetGameUserMX > 0), then inserts
// CharGameRecordLg (GameLogDB): nFlag 1 RegistDay, 2 DisuseDay, 3 EditDay; other: skips write.
// lpszServerName unused (original calls GetServerName). Returns 0 (eax is always 0).
// ===========================================================================
DLLEXPORT int CharLog(char *lpszPID, int lpszCharType, char *lpszLID, char *lpszGPCode,
					  char *lpszIP, char *lpszServerName, int lpszGameLevel, int lpszExp,
					  int lpszGameMoney, int nFlag)
{
	time_t tNow;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	int nYear = ptm->tm_year;
	int nMon = ptm->tm_mon;
	int nDay = ptm->tm_mday;
	int nHour = ptm->tm_hour;
	int nMin = ptm->tm_min;
	int nSec = ptm->tm_sec;

	char szYear[10] = "";			// var_3C
	char szYY[10] = "";				// var_34
	char szTable[40] = "";			// var_80
	char szConnect[1024] = "";		// var_EF4
	char szQuery[2096] = "";		// var_AF4

	nYear += 1900;
	nMon += 1;
	if (!SqlFormat(szYear, sizeof(szYear), "%04d", nYear))
		return 0;
	strncpy(szYY, szYear + 2, 2);	// last 2 digits of year
	char szTime[512] = "";			// var_2C4
	szYY[2] = '\0';
	if (!SqlFormat(szTime, sizeof(szTime), "%02d-%02d-%04d %02d:%02d:%02d", nMon, nDay, nYear, nHour, nMin, nSec))
		return 0;

	char szServerName[SERVER_NAME_LEN];	// var_C4 (uninitialized; GetServerName writes to it) (original 50; phase 009 Step 3c: g_szServerName is 52)
	GetServerName(szServerName);

	// Phase 009 Step 4 (009-S4-2): the original pushed the 4-byte lpszExp for "%I64d", so the high 32 bits
	// printed were stack garbage; the value is now widened to 64 bits (as CharRecordLog passes its Exp).
	DefaultLogPrintf("CharLog %s %I64d\r\n", lpszPID, (__int64)lpszExp);
	if (GetGameUserMX(lpszPID, lpszGameLevel, lpszExp) > 0)
		SetGameUserMX(lpszPID, szServerName, lpszLID, lpszGameLevel, lpszCharType, lpszExp);

	// Original pushed extra g_szLogIP though format string has only one %s; now Data Source (D014, see DatabaseDll.h).
	sprintf(szConnect, DbConnFmt(g_szLogIP), g_szLogDBName, g_szLogIP);

	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_28, unused

	DefaultLogPrintf("CharLog lpszPID[%s] lpszCharType[%d] nFlag[%d] ===================\r\n",
					 lpszPID, lpszCharType, nFlag);
	// Format string has no %: table name is always "CharGameRecordLg", trailing two args redundant (as in original).
	if (!SqlFormat(szTable, sizeof(szTable), "CharGameRecordLg", szYY, nMon))
		return 0;

	try
	{
		if (SUCCEEDED(pConn.CreateInstance(__uuidof(Connection))))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szLogID, g_szLogPWD, adConnectUnspecified);

			if (pConn->State)
			{
				VARIANT vRecordsAffected;
				switch (nFlag)
				{
				case 1:
					if (!SqlFormat(szQuery, sizeof(szQuery),
						"insert into %s (UserID, CharType, GameLogonID,GPCode, ServerName, IP, GameLevel, Exp, GameMoney, RegistDay) values('%s',%d, '%s','%s','%s','%s', %d, %d, %d, '%s')",
						szTable, SqlLit(lpszPID), lpszCharType, SqlLit(lpszLID), SqlLit(lpszGPCode), SqlLit(szServerName), SqlLit(lpszIP),
						lpszGameLevel, lpszExp, lpszGameMoney, SqlLit(szTime)))
					{
						// Phase 009: a rejected query skips the insert, then the connection closes.
						DefaultLogPrint("CharLog Error: SQL argument rejected\r\n");
						break;
					}
					VariantInit(&vRecordsAffected);
					pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
					VariantClear(&vRecordsAffected);
					break;
				case 2:
					if (!SqlFormat(szQuery, sizeof(szQuery),
						"insert into %s (UserID, CharType, GameLogonID,GPCode, ServerName, IP, GameLevel, Exp, GameMoney, DisuseDay) values('%s',%d, '%s','%s','%s','%s', %d, %d, %d, '%s')",
						szTable, SqlLit(lpszPID), lpszCharType, SqlLit(lpszLID), SqlLit(lpszGPCode), SqlLit(szServerName), SqlLit(lpszIP),
						lpszGameLevel, lpszExp, lpszGameMoney, SqlLit(szTime)))
					{
						// Phase 009: a rejected query skips the insert, then the connection closes.
						DefaultLogPrint("CharLog Error: SQL argument rejected\r\n");
						break;
					}
					VariantInit(&vRecordsAffected);
					pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
					VariantClear(&vRecordsAffected);
					break;
				case 3:
					if (!SqlFormat(szQuery, sizeof(szQuery),
						"insert into %s (UserID, CharType, GameLogonID,GPCode, ServerName, IP, GameLevel, Exp, GameMoney, EditDay) values('%s',%d, '%s','%s','%s','%s', %d, %d, %d, '%s')",
						szTable, SqlLit(lpszPID), lpszCharType, SqlLit(lpszLID), SqlLit(lpszGPCode), SqlLit(szServerName), SqlLit(lpszIP),
						lpszGameLevel, lpszExp, lpszGameMoney, SqlLit(szTime)))
					{
						// Phase 009: a rejected query skips the insert, then the connection closes.
						DefaultLogPrint("CharLog Error: SQL argument rejected\r\n");
						break;
					}
					VariantInit(&vRecordsAffected);
					pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
					VariantClear(&vRecordsAffected);
					break;
				}
			}
		}
	}
	catch (_com_error e)	// FuncInfo: caught by value, funclet 0x100436F6
	{
		DefaultLogPrintf("CharLog Error %s %s \r\n", (const char *)e.Description(), szQuery);
		GameManagementErrorPrintf("%s|%d|%s\r\n", lpszPID, nFlag, szQuery);
	}
	// D006: original catches CException* (MFC70), funclet 0x10043762: calls virtual slot 0 on e
	// (discards result, no Delete()): omit that call; keep log line.
	catch (std::bad_alloc &)
	{
		GameManagementErrorPrintf("%s|%d|%s\r\n", lpszPID, nFlag, szQuery);
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return 0;
}

// ===========================================================================
// 0x10043920, size 0x5C0. No try/catch block.
// Logout: updates LastDay / inuse (SetLastDayInuse), bills by GPCode type, logs game exit
// (GameOnOut, nFlag 2). Always returns 1.
// lpszDisuseDay: 4-byte time_t passed by value (kept as in original; World.exe v142 pushes 8 bytes,
// see time_t finding in 005-01-PLAN). Used only in log line.
// ===========================================================================
DLLEXPORT int SQLLogout(char *lpszPID, char *lpszCID, char *lpszIP, char *lpszGPCode,
						time_t lpszDisuseDay, int lpszUsePeriod, char *s_guid, int PCRNo)
{
	CoInitialize(NULL);

	char szChannel[50] = "";		// var_280
	// Active plan (GetBillingNum nType 1)
	char szGPCode[50] = "";			// var_218
	char szStartDay[50] = "";		// var_17C
	char szEndDay[50] = "";			// var_6C
	char szChargeForm[50] = "";		// var_A0
	char szPMNo[BILLING_PMNO_BUF] = "";			// var_38 (original 50; phase 009: EXTERNAL_ID varchar(128))
	// New plan (GetBillingNum nType 3)
	char szNewGPCode[50] = "";		// var_24C
	char szNewStartDay[50] = "";	// var_148
	char szNewEndDay[50] = "";		// var_1B0
	char szNewLeftTime[50] = "";	// var_1E4
	char szNewChargeForm[50] = "";	// var_E0
	char szPG[2] = "";				// var_294 (GetGPCode writes "0"/"1")
	char szNewPMNo[BILLING_PMNO_BUF] = "";		// var_114 (original 50; phase 009: EXTERNAL_ID varchar(128))
	// var_AC: original neither initializes nor writes directly; see case 1 branch below.
	// Fixed in 006-02: zero-initialized for deterministic output. In comparison (006-02, sqllogout-varac in
	// k8.json), this area in original was 0 (from test harness stack), so it wrote GPCode = ''
	// and returned 1; uninitialized rebuild read unterminated garbage and crashed.
	// Original could still be overwritten indirectly: GetBillingNum (nType 3) strcpy'd EXTERNAL_ID into var_114
	// (52 bytes, 0x68 below var_AC); EXTERNAL_ID of 104+ chars overflows into var_AC.
	char szUnknownAC[12] = "";

	time_t tNow = 0;				// var_28C
	time(&tNow);

	DefaultLogPrintf("SQLLogout===== %s lpszIP(%s) lpszGPCode(%s) lpszDisuseDay(%d) lpszUsePeriod(%d) PCRNo(%d) s_guid(%s) \r\n",
					 lpszPID, lpszIP, lpszGPCode, lpszDisuseDay, lpszUsePeriod, PCRNo, s_guid);

	int nChannel = SearchChannelDetail(lpszPID, szChannel);
	SetLastDayInuse(lpszPID, tNow, g_szServerName);
	int tLastDay = GetStartLastEditDayTime(lpszPID, 1);
	int nGPType = GetGPCode(lpszGPCode, szPG);
	int nPG = atoi(szPG);

	switch (nGPType)
	{
	case 0:
		if (nPG == 0)
		{
			int tDisuseDay = GetUserDisuseDayTime(lpszPID);
			if (tDisuseDay > 0 && tDisuseDay - tLastDay <= 0 && nChannel > 0)
			{
				// Original passes szStartDay for both params 5 and 7 (lpszLeftTime).
				int nBNum = GetBillingNum(lpszPID, szChannel, 1, szGPCode, szStartDay, szEndDay,
										  szStartDay, szChargeForm, szPMNo);
				DefaultLogPrintf("SQLLogout GetBillingNum %s BNum[%d] ==================\r\n", lpszPID, nBNum);
				SetBilling(lpszPID, szChannel, nBNum, szGPCode, 2);
				SetBillingLog(nBNum, szChannel, lpszPID, "GameServer", "02", "JungUseEnd");

				int nRBNum = GetBillingNum(lpszPID, szChannel, 3, szNewGPCode, szNewStartDay, szNewEndDay,
										   szNewLeftTime, szNewChargeForm, szNewPMNo);
				if (nRBNum < 0)
				{
					Sleep(500);
					nRBNum = GetBillingNum(lpszPID, szChannel, 3, szNewGPCode, szNewStartDay, szNewEndDay,
										   szNewLeftTime, szNewChargeForm, szNewPMNo);
				}
				if (nRBNum > 0)
				{
					DefaultLogPrintf("SQLLogout GetBillingNum %s RBNum[%d] ==================\r\n", lpszPID, nRBNum);
					SetBilling(lpszPID, szChannel, nRBNum, szNewGPCode, 1);
					SetGameUserGPCode(lpszPID, szChannel, nRBNum, szNewGPCode, atol(szNewStartDay),
									  atol(szNewEndDay), atoi(szNewLeftTime), 1);
				}
			}
		}
		break;

	case 1:
		if (nPG == 0)
		{
			int tStartDay = GetStartLastEditDayTime(lpszPID, 0);
			if (UserUseTime(lpszPID, lpszCID, lpszIP, g_szServerName, lpszGPCode,
							tLastDay - tStartDay, (char *)"1") < 0)
			{
				int nBNum = GetBillingNum(lpszPID, szChannel, 1, szGPCode, szStartDay, szEndDay,
										  szStartDay, szChargeForm, szPMNo);
				SetBilling(lpszPID, szChannel, nBNum, szGPCode, 2);
				SetBillingLog(nBNum, szChannel, lpszPID, "GameServer", "02", "JungUseEnd");
				if (GetBillingNum(lpszPID, szChannel, 3, szNewGPCode, szNewStartDay, szNewEndDay,
								  szNewLeftTime, szNewChargeForm, szNewPMNo) > 0)
				{
					// Original reuses nBNum (old plan), ignoring the newly read plan number.
					SetBilling(lpszPID, szChannel, nBNum, szNewGPCode, 1);
					// UNCERTAIN: original passes var_AC, an uninitialized 12-byte buffer, as GPCode
					// (not szNewGPCode). Keep passing var_AC; buffer is now zero-initialized
					// (006-02, see szUnknownAC declaration).
					SetGameUserGPCode(lpszPID, szChannel, nBNum, szUnknownAC, tStartDay, tLastDay,
									  lpszUsePeriod, 1);
				}
			}
		}
		else
		{
			if (g_nPCCheck == 1)
			{
				int nUseTime = GetPCUseTime(lpszPID, g_szServerName);
				if (nUseTime > 4200)
					nUseTime = 4200;
				PCUseTimeLog(PCRNo, lpszPID, lpszIP, g_szServerName, lpszGPCode, nUseTime, s_guid);
			}
		}
		break;

	case 2:
	{
		int tStartDay = GetStartLastEditDayTime(lpszPID, 0);
		UserUseTime(lpszPID, lpszCID, lpszIP, g_szServerName, lpszGPCode,
					tLastDay - tStartDay, (char *)"1");
		break;
	}

	case 3:
	case 4:
		break;

	default:				// includes -1 (GPCode shorter than 6 chars)
		strcpy(szPG, "0");
		break;
	}

	time_t tOut;					// var_288
	time(&tOut);
	GameOnOut(lpszPID, lpszGPCode, lpszIP, s_guid, tOut, 2, PCRNo);
	CoUninitialize();
	return 1;
}

// ===========================================================================
// 0x10044080, size 0x26A. No try/catch block.
// If global GPCode is PC bang type (PG == 1): looks up PC bang by g_szIP; if <= 90s
// before DisuseDay, ends PC bang owner's plan, writes IPChangeLog, deletes IPList / RegIPAddress,
// then switches to reserved plan (PCSearchReserve) for g_szUserID if any. Always returns 0.
// Only reads param 6 (lpszLeftTime, atoi); first 5 params unused.
// ===========================================================================
DLLEXPORT int PCCheck(char *lpszArg1, char *lpszArg2, char *lpszArg3, char *lpszArg4,
					  char *lpszArg5, char *lpszLeftTime)
{
	char szPCRNo[12] = "";			// var_128 (original 10; Phase 009 Step 3c: matches PCSEARCHIP_PCRNO_OUT)
	// var_11C: uninitialized in original. GetGPCode only writes when GPCode >= 6 chars; g_szGPCode
	// is never written (always empty), so GetGPCode returns -1, writes nothing, and atoi(szPG) == 1 read stack garbage
	// in both DLLs. If garbage was "1", PC bang branch ran SetBilling / PCDelIPList / PCDelRegIP with
	// empty code. Fixed in 006-02 (independent audit): zero-initialized so garbage never enters that branch.
	char szPG[4] = "";
	char szUsePeriod[12] = "";		// var_118
	char szPCGPCode[12] = "";		// var_10C
	char szDisuseDay[20] = "";		// var_F8
	char szPCUserID[26] = "";		// var_E4
	char szReserveGPCode[PCSEARCHRESERVE_GPCODE_OUT];	// var_C8 (uninitialized; written by PCSearchReserve) (12; phase 009 Step 3c: PCSearchReserve contract)
	char szReserveOut2[PCSEARCHRESERVE_PID_OUT] = "";	// var_BC (26; phase 009 Step 3c: PCSearchReserve contract)
	char szChannel[50] = "";		// var_A0 (never written: SetBilling receives empty string)
	char szGPCode1[50] = "";		// var_6C
	char szGPCode2[50] = "";		// var_38

	time_t tStart;					// var_FC
	time_t tNowLocal;				// var_100
	time(&tStart);
	time(&tNowLocal);
	time_t tNow = mktime(localtime(&tNowLocal));

	GetGPCode(g_szGPCode, szPG);
	if (atoi(szPG) == 1)
	{
		PCSearchIP(g_szIP, szPCRNo, szPCUserID, szPCGPCode, szDisuseDay, szUsePeriod);
		if (atol(szDisuseDay) - tNow <= 90)
		{
			SetBilling(szPCUserID, szChannel, 0, szGPCode1, 2);
			PCIPChangeLog(szPCUserID, g_szGPCode, szPCRNo);
			int nRNo = atoi(szPCRNo);
			PCDelIPList(nRNo, 1);
			PCDelRegIP(szPCUserID, nRNo, 1);
			int nReserveRNo = PCSearchReserve(szPCUserID, szReserveGPCode, szReserveOut2);
			if (nReserveRNo > 0)
			{
				SetBilling(g_szUserID, szChannel, 0, szGPCode2, 1);
				SetGameUserGPCode(g_szUserID, szChannel, 0, szReserveGPCode, tStart, tNow,
								  atoi(lpszLeftTime), 1);
				PCUPDateRegIP(g_szUserID, nReserveRNo, 1);
			}
		}
	}
	return 0;
}
