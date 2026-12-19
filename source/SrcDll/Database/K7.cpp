// K7.cpp - part K7 of batch 2 (005-03): GameOnOut .. GetCountryIP (0x10030CB0..0x10035490),
// UserUseTime .. PCSearchReserve (0x1003C5D0..0x1003E898).
// Reconstructed from server/Database.dll (VC7) per re/dump/Database/funcs, 2026-12-11.
// Faithful reconstruction: preserves original behavior, including bugs. Fixes will follow in a later step.
// inet_ntoa (original imported from WS2_32.dll). Must precede DatabaseDll.h: ATL headers already include winsock2.h.
#define _WINSOCK_DEPRECATED_NO_WARNINGS
#include "DatabaseDll.h"
#include <winsock2.h>
#include "../../Shared/SqlSafe.h"

// Phase 009 (D026): a query that cannot be built safely (SqlFormat / SafeCopy false) fails the call
// through the function's existing ADO error path: _com_issue_error(E_INVALIDARG) is thrown inside the
// try, so the same catch, cleanup and return run as when Execute / Open throws. The query is not sent.

// Original checks "has value" with two comparisons: vt != VT_NULL then vt != VT_EMPTY.
#define VT_HAS_VALUE(v)		((v).vt != VT_NULL && (v).vt != VT_EMPTY)

// Connection strings and accounts come from .data globals (Globals.cpp), matched against push operands in machine code:
//   GameLogDB  (g_szLog*):     GameOnOut, GetTCode, SetTCode, CharRecordLog
//   ITEMLogDB  (g_szItemLog*): LogITEMRecord2, LogITEMTradeRecord2
//   AccountDB  (g_szAccount*): GetGameUserMX, SetGameUserMX, UserUseTime, UserUseTimeAuto
//   PCRoom     (g_szPCDB*):    GetCountryIP, PCUseTime, PCSearchReserve

// ===========================================================================
// 0x10030CB0, size 0x50F
// Inserts logon (nFlag 1) / logout (nFlag > 1) row into GameLogDB.
// No CoInitialize. UNCERTAIN: original probably returns void (eax is always 0 on all paths), written as return 0.
// ===========================================================================
DLLEXPORT int GameOnOut(char *lpszUserID, char *lpszGPCode, char *lpszIP, char *lpszGuid,
						time_t tTime, int nFlag, int nPCRNo)
{
	struct tm *pTm = localtime(&tTime);
	int nHour = pTm->tm_hour;
	int nYear = pTm->tm_year;
	int nMon = pTm->tm_mon;
	int nDay = pTm->tm_mday;
	int nMin = pTm->tm_min;
	int nSec = pTm->tm_sec;

	char szYY[10] = "";				// var_24 (last 2 digits of year)
	char szYear[12] = "";			// var_3C (original 10; phase 009 Step 3c: room for any int as %04d)
	char szTable[40] = "";			// var_68
	char szConnect[1024] = "";		// var_688
	char szQuery[2096] = "";		// var_EB8

	nYear += 1900;
	nMon += 1;
	sprintf(szYear, "%04d", nYear);
	strncpy(szYY, szYear + 2, 2);
	char szDate[512] = "";			// var_288
	szYY[2] = 0;
	sprintf(szDate, "%02d-%02d-%04d %02d:%02d:%02d", nMon, nDay, nYear, nHour, nMin, nSec);

	// UNCERTAIN: table-name format string in the binary no longer has %s%02d (was patched to a
	// fixed table name), yet original still pushes szYY and nMon. Preserved.
	bool bSqlOk = true;
	if (nFlag == 1)
	{
		sprintf(szTable, "GameOnRecord", szYY, nMon);
		if (nPCRNo > 0)
			bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
				"insert into %s(SNo, UserID, GPCode,ServerName, LogonTime, IP, RNo ) values('%s','%s','%s','%s', '%s','%s', %d)",
				szTable, SqlLit(lpszGuid), SqlLit(lpszUserID), SqlLit(lpszGPCode), SqlLit(g_szServerName), SqlLit(szDate), SqlLit(lpszIP), nPCRNo);
		else
			bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
				"insert into %s(SNo, UserID, GPCode,ServerName, LogonTime, IP) values('%s','%s','%s','%s', '%s','%s')",
				szTable, SqlLit(lpszGuid), SqlLit(lpszUserID), SqlLit(lpszGPCode), SqlLit(g_szServerName), SqlLit(szDate), SqlLit(lpszIP));
	}
	else if (nFlag > 1)
	{
		sprintf(szTable, "GameOutRecord", szYY, nMon);
		if (nPCRNo > 0)
			bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
				"insert into %s(SNo, UserID, GPCode,ServerName, LogoutTime, IP, RNo ) values('%s','%s','%s','%s', '%s','%s', %d)",
				szTable, SqlLit(lpszGuid), SqlLit(lpszUserID), SqlLit(lpszGPCode), SqlLit(g_szServerName), SqlLit(szDate), SqlLit(lpszIP), nPCRNo);
		else
			bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
				"insert into %s(SNo, UserID, GPCode,ServerName, LogoutTime, IP) values('%s','%s','%s','%s', '%s','%s')",
				szTable, SqlLit(lpszGuid), SqlLit(lpszUserID), SqlLit(lpszGPCode), SqlLit(g_szServerName), SqlLit(szDate), SqlLit(lpszIP));
	}

	sprintf(szConnect, DbConnFmt(g_szLogIP), g_szLogDBName, g_szLogIP);

	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// slot arg_14 (nFlag): declared but never constructed or used

	try
	{
		if (!bSqlOk)
			_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
		if (SUCCEEDED(pConn.CreateInstance(__uuidof(Connection))))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szLogID, g_szLogPWD, adConnectUnspecified);
			if (pConn->State)
			{
				VARIANT vAffected;
				VariantInit(&vAffected);
				pConn->Execute(szQuery, &vAffected, adCmdText);
				VariantClear(&vAffected);
			}
		}
	}
	catch (_com_error e)	// FuncInfo: caught by value, funclet 0x10031166
	{
		DefaultLogPrintf("Log Error %s %s \r\n", (const char *)e.Description(), szQuery);
	}
	// D006: original catch (CException *e), funclet 0x100311B2: only calls virtual slot 0 on e (omitted).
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
// 0x10031310, size 0x722
// Reads TCode for character pair (bidirectional) in table TCode<yy><mm> by date-time tTime.
// Returns TCode, or 0 if missing / error. lpszServerName unused.
// Calls CoInitialize without CoUninitialize (as in original).
// ===========================================================================
DLLEXPORT int GetTCode(char *lpszCharName, char *lpszTCharName, char *lpszServerName, time_t tTime)
{
	CoInitialize(NULL);

	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_20
	_variant_t vTCode;				// pvarg
	vTCode.vt = VT_EMPTY;			// original reassigns (redundant)

	struct tm *pTm = localtime(&tTime);
	int nDay = pTm->tm_mday;
	int nYear = pTm->tm_year;
	int nMon = pTm->tm_mon;
	int nHour = pTm->tm_hour;
	int nMin = pTm->tm_min;
	int nSec = pTm->tm_sec;

	char szYear[12] = "";			// var_44 (original 10; phase 009 Step 3c: room for any int as %04d)
	char szYY[10] = "";				// var_38
	char szTable[40] = "";			// var_B0
	char szConnect[1024] = "";		// var_6B0
	char szQuery[2096] = "";		// var_EE0

	nYear += 1900;
	nMon += 1;
	sprintf(szYear, "%04d", nYear);
	strncpy(szYY, szYear + 2, 2);
	szYY[2] = 0;
	char szDate[512] = "";			// var_2B0
	sprintf(szDate, "%02d-%02d-%04d %02d:%02d:%02d", nMon, nDay, nYear, nHour, nMin, nSec);
	sprintf(szTable, "TCode%s%02d", szYY, nMon);
	sprintf(szConnect, DbConnFmt(g_szLogIP), g_szLogDBName, g_szLogIP);
	// szTable is built only from integer conversions and constants (TCode<YY><MM>).
	bool bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
		" SELECT TCode FROM %s WHERE ((CharName = '%s') AND (TCharName = '%s')  OR (CharName = '%s') AND (TCharName = '%s'))  AND RegistDay='%s'\t",
		szTable, SqlLit(lpszCharName), SqlLit(lpszTCharName), SqlLit(lpszTCharName), SqlLit(lpszCharName), SqlLit(szDate));

	try
	{
		if (!bSqlOk)
			_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path (TCode 0), nothing sent
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (FAILED(hrConn) || FAILED(hrRs))
		{
			DefaultLogPrint("DB \?\? \?\?EGetTCode)\r\n");
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szLogID, g_szLogPWD, adConnectUnspecified);
			if (pConn->State == adStateClosed)
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
			else
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
					vTCode = pRs->Fields->GetItem("TCode")->Value;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1003194A
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s\r\n", szQuery, "1");
	}
	// D006: original catch (CException *e), funclet 0x100319B3. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s\r\n", szQuery, "1");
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

	int nTCode;
	if (VT_HAS_VALUE(vTCode))
		nTCode = (long)vTCode;
	else
		nTCode = 0;
	return nTCode;
}

// ===========================================================================
// 0x10031C10, size 0x463
// Inserts row (CharName, TCharName, ServerName, RegistDay) into TCode<yy><mm>,
// then returns GetTCode(...) with the same arguments. No CoInitialize.
// ===========================================================================
DLLEXPORT int SetTCode(char *lpszCharName, char *lpszTCharName, char *lpszServerName, time_t tTime)
{
	struct tm *pTm = localtime(&tTime);
	int nHour = pTm->tm_hour;
	int nYear = pTm->tm_year;
	int nMon = pTm->tm_mon;
	int nDay = pTm->tm_mday;
	int nMin = pTm->tm_min;
	int nSec = pTm->tm_sec;

	char szYY[10] = "";				// var_28
	char szYear[12] = "";			// var_40 (original 10; phase 009 Step 3c: room for any int as %04d)
	char szTable[40] = "";			// var_8C
	char szConnect[1024] = "";		// var_68C
	char szQuery[2096] = "";		// var_EBC

	nYear += 1900;
	nMon += 1;
	sprintf(szYear, "%04d", nYear);
	strncpy(szYY, szYear + 2, 2);
	char szDate[512] = "";			// var_28C
	szYY[2] = 0;
	sprintf(szDate, "%02d-%02d-%04d %02d:%02d:%02d", nMon, nDay, nYear, nHour, nMin, nSec);
	sprintf(szTable, "TCode%s%02d", szYY, nMon);
	bool bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
		"insert into %s (CharName, TCharName, ServerName, RegistDay) values('%s','%s','%s','%s')",
		szTable, SqlLit(lpszCharName), SqlLit(lpszTCharName), SqlLit(lpszServerName), SqlLit(szDate));
	sprintf(szConnect, DbConnFmt(g_szLogIP), g_szLogDBName, g_szLogIP);

	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_28 (reused slot): declared but never constructed or used

	try
	{
		if (!bSqlOk)
			_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path (then GetTCode), nothing sent
		if (SUCCEEDED(pConn.CreateInstance(__uuidof(Connection))))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szLogID, g_szLogPWD, adConnectUnspecified);
			if (pConn->State)
			{
				VARIANT vAffected;
				VariantInit(&vAffected);
				pConn->Execute(szQuery, &vAffected, adCmdText);
				VariantClear(&vAffected);
			}
		}
	}
	catch (_com_error e)	// funclet 0x10031F52
	{
		DefaultLogPrintf("Log Error %s %s \r\n", (const char *)e.Description(), szQuery);
	}
	// D006: original catch (CException *e), funclet 0x10031F98: only calls virtual slot 0 on e (omitted).
	catch (std::bad_alloc &)
	{
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	int nTCode = GetTCode(lpszCharName, lpszTCharName, lpszServerName, tTime);
	return nTCode;
}

// ===========================================================================
// 0x100321A0, size 0x8E9
// Logs items into ITEMLogDB..S<n>LogITEM<yy><mm> (table by server name JAPAN_BETA /
// JpnServer3 / JpnServer4; other servers leave table name empty). UNCERTAIN: probably void (eax = 0). Dedicated connection (does not use
// g_pItemDBConn). Flag 3: two rows (flag 9 then Flag); Flag 4 / 12: two rows (flag 10 then Flag);
// other: one row per item. Patches first single quote in CharName in-place to ':'
// (except index 0). No-op if ItemCount >= 32. lpszPID unused. Always returns 0.
// ===========================================================================
DLLEXPORT int LogITEMRecord2(char *lpszPID, LOGITEM *lpLogItem)
{
	CoInitialize(NULL);

	char szServerName[SERVER_NAME_LEN] = "";		// var_E4 (original 50; phase 009 Step 3c: GetServerName writes g_szServerName, 52)
	char szYear[12] = "";			// Buffer (original 10; phase 009 Step 3c: room for any int as %04d)
	char szYY[10] = "";				// Destination
	char szTable[50] = "";			// var_A0
	char szConnect[1024] = "";		// var_D64
	char szQuery[2048] = "";		// var_964

	time_t tNow = 0;
	time(&tNow);
	struct tm *pTm = localtime(&tNow);
	int nYear = pTm->tm_year + 1900;
	int nMon = pTm->tm_mon + 1;
	int nDay = pTm->tm_mday;
	int nHour = pTm->tm_hour;
	int nMin = pTm->tm_min;
	int nSec = pTm->tm_sec;
	sprintf(szYear, "%04d", nYear);
	strncpy(szYY, szYear + 2, 2);
	szYY[2] = 0;
	char szDate[128] = "";			// var_164
	sprintf(szDate, "%02d-%02d-%04d %02d:%02d:%02d", nMon, nDay, nYear, nHour, nMin, nSec);
	GetServerName(szServerName);

	char szIP[20] = "";				// var_4C
	if (!strcmp(szServerName, "JAPAN_BETA"))
		sprintf(szTable, "S2LogITEM%s%02d", szYY, nMon);
	if (!strcmp(szServerName, "JpnServer3"))
		sprintf(szTable, "S3LogITEM%s%02d", szYY, nMon);
	if (!strcmp(szServerName, "JpnServer4"))
		sprintf(szTable, "S4LogITEM%s%02d", szYY, nMon);
	sprintf(szConnect, DbConnFmt(g_szItemLogIP), g_szItemLogDBName, g_szItemLogIP);

	_ConnectionPtr pConn = NULL;	// ppv
	int nItemCount = lpLogItem->ItemCount;	// var_34
	if (nItemCount < 32)
	{
		try
		{
			if (SUCCEEDED(pConn.CreateInstance(__uuidof(Connection))))
			{
				pConn->CursorLocation = adUseServer;	// original pushes 2
				pConn->CommandTimeout = 3;			// original pushes 3 (not g_nCommandTimeout)
				pConn->Open(szConnect, g_szItemLogID, g_szItemLogPWD, adConnectUnspecified);
				if (pConn->State)
				{
					char szQuote[2] = "'";	// original builds on stack (writes 0x0027 directly)
					VARIANT vAffected;
					int nPos;
					if (lpLogItem->Flag == 3)
					{
						if (!SafeCopy(szIP, sizeof(szIP), inet_ntoa(*(struct in_addr *)&lpLogItem->IP)))
							_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
						nPos = (int)(strstr(lpLogItem->CharName, szQuote) - lpLogItem->CharName);
						if (nPos > 0)
							lpLogItem->CharName[nPos] = ':';
						// szTable is built only from constants and integer conversions (S<n>LogITEM<YY><MM>).
						if (!SqlFormat(szQuery, sizeof(szQuery),
							"INSERT INTO %s IL(UserId,CharName,IP, Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay)  VALUES ('%s', '%s', '%s', %d, %d, %d, %d, %d,'%s' )",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(lpLogItem->CharName), SqlLit(szIP), 9, lpLogItem->ItemCount,
							lpLogItem->Item[0].dwCode, lpLogItem->Item[0].dwINo[0], lpLogItem->Item[0].dwINo[1], SqlLit(szDate)))
							_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
						VariantInit(&vAffected);
						pConn->Execute(szQuery, &vAffected, adCmdText);
						VariantClear(&vAffected);
						if (!SqlFormat(szQuery, sizeof(szQuery),
							"INSERT INTO %s IL(UserId,CharName,IP, Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay)  VALUES ('%s', '%s', '%s', %d, %d, %d, %d, %d,'%s' )",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(lpLogItem->CharName), SqlLit(szIP), lpLogItem->Flag, lpLogItem->ItemCount,
							lpLogItem->Item[1].dwCode, lpLogItem->Item[1].dwINo[0], lpLogItem->Item[1].dwINo[1], SqlLit(szDate)))
							_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
						VariantInit(&vAffected);
						pConn->Execute(szQuery, &vAffected, adCmdText);
						VariantClear(&vAffected);
					}
					else if (lpLogItem->Flag == 4 || lpLogItem->Flag == 12)
					{
						// Branches 4 and 12 are identical in original.
						if (!SafeCopy(szIP, sizeof(szIP), inet_ntoa(*(struct in_addr *)&lpLogItem->IP)))
							_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
						nPos = (int)(strstr(lpLogItem->CharName, szQuote) - lpLogItem->CharName);
						if (nPos > 0)
							lpLogItem->CharName[nPos] = ':';
						if (!SqlFormat(szQuery, sizeof(szQuery),
							"INSERT INTO %s IL(UserId,CharName,IP, Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay)  VALUES ('%s', '%s', '%s', %d, %d, %d, %d, %d,'%s' )",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(lpLogItem->CharName), SqlLit(szIP), 10, lpLogItem->ItemCount,
							lpLogItem->Item[0].dwCode, lpLogItem->Item[0].dwINo[0], lpLogItem->Item[0].dwINo[1], SqlLit(szDate)))
							_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
						VariantInit(&vAffected);
						pConn->Execute(szQuery, &vAffected, adCmdText);
						VariantClear(&vAffected);
						if (!SqlFormat(szQuery, sizeof(szQuery),
							"INSERT INTO %s IL(UserId,CharName,IP, Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay)  VALUES ('%s', '%s', '%s', %d, %d, %d, %d, %d,'%s' )",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(lpLogItem->CharName), SqlLit(szIP), lpLogItem->Flag, lpLogItem->ItemCount,
							lpLogItem->Item[1].dwCode, lpLogItem->Item[1].dwINo[0], lpLogItem->Item[1].dwINo[1], SqlLit(szDate)))
							_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
						VariantInit(&vAffected);
						pConn->Execute(szQuery, &vAffected, adCmdText);
						VariantClear(&vAffected);
					}
					else
					{
						nPos = (int)(strstr(lpLogItem->CharName, szQuote) - lpLogItem->CharName);
						if (nPos > 0)
							lpLogItem->CharName[nPos] = ':';
						if (!SafeCopy(szIP, sizeof(szIP), inet_ntoa(*(struct in_addr *)&lpLogItem->IP)))
							_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
						for (int i = 0; i < nItemCount; i++)
						{
							if (!SqlFormat(szQuery, sizeof(szQuery),
								"INSERT INTO %s IL(UserId,CharName,IP, Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay)  VALUES ('%s', '%s', '%s', %d, %d, %d, %d, %d,'%s' )",
								szTable, SqlLit(lpLogItem->UserID), SqlLit(lpLogItem->CharName), SqlLit(szIP), lpLogItem->Flag, lpLogItem->ItemCount,
								lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szDate)))
								_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
							VariantInit(&vAffected);
							pConn->Execute(szQuery, &vAffected, adCmdText);
							VariantClear(&vAffected);
						}
					}
				}
			}
		}
		catch (_com_error e)	// funclet 0x10032A00
		{
			DefaultLogPrintf("DB Error %d %s %s\r\n", nItemCount, (const char *)e.Description(), szQuery);
			GameManagementErrorPrintf("%s\r\n", szQuery);
		}
		// D006: original catch (CException *e), funclet 0x10032A68. Omit virtual slot 0 call on e.
		catch (std::bad_alloc &)
		{
			GameManagementErrorPrintf("%s\r\n", szQuery);
		}

		if (pConn)
		{
			if (pConn->State)
				pConn->Close();
			pConn.Release();
		}
	}

	CoUninitialize();
	return 0;
}

// ===========================================================================
// 0x10032CD0, size 0x871
// Logs item trade into ITEMLogDB..S<n>LogITEM<yy><mm>, two rows per trade
// (sender, then receiver with Flag = 2). ItemCount = 0: only logs if Money > 0 (uses Item[0]).
// Patches first single quote in CharName and TCharName in-place to ':'.
// No-op if ItemCount >= 32. lpszPID unused. UNCERTAIN: probably void, always returns 0.
// ===========================================================================
DLLEXPORT int LogITEMTradeRecord2(char *lpszPID, LOGITEM_TRADE *lpLogItem)
{
	CoInitialize(NULL);

	char szServerName[SERVER_NAME_LEN] = "";		// var_EC (original 50; phase 009 Step 3c: GetServerName writes g_szServerName, 52)
	char szYear[12] = "";			// Buffer (original 10; phase 009 Step 3c: room for any int as %04d)
	char szYY[10] = "";				// Destination
	char szTable[40] = "";			// var_A8
	char szConnect[1024] = "";		// var_56C
	char szQuery[4096] = "";		// var_156C
	char szQuery2[4096] = "";		// var_256C

	time_t tNow = 0;
	time(&tNow);
	struct tm *pTm = localtime(&tNow);
	int nYear = pTm->tm_year + 1900;
	int nMon = pTm->tm_mon + 1;
	int nDay = pTm->tm_mday;
	int nHour = pTm->tm_hour;
	int nMin = pTm->tm_min;
	int nSec = pTm->tm_sec;
	sprintf(szYear, "%04d", nYear);
	strncpy(szYY, szYear + 2, 2);
	char szDate[128] = "";			// var_16C
	szYY[2] = 0;
	sprintf(szDate, "%02d-%02d-%04d %02d:%02d:%02d", nMon, nDay, nYear, nHour, nMin, nSec);
	GetServerName(szServerName);

	char szTIP[20] = "";			// var_5C
	char szIP[20] = "";				// var_70
	if (!strcmp(szServerName, "JAPAN_BETA"))
		sprintf(szTable, "S2LogITEM%s%02d", szYY, nMon);
	if (!strcmp(szServerName, "JpnServer3"))
		sprintf(szTable, "S3LogITEM%s%02d", szYY, nMon);
	if (!strcmp(szServerName, "JpnServer4"))
		sprintf(szTable, "S4LogITEM%s%02d", szYY, nMon);
	sprintf(szConnect, DbConnFmt(g_szItemLogIP), g_szItemLogDBName, g_szItemLogIP);
	bool bSqlOk = SafeCopy(szIP, sizeof(szIP), inet_ntoa(*(struct in_addr *)&lpLogItem->IP));
	if (!SafeCopy(szTIP, sizeof(szTIP), inet_ntoa(*(struct in_addr *)&lpLogItem->TIP)))
		bSqlOk = false;

	_ConnectionPtr pConn = NULL;	// ppv
	int nItemCount = lpLogItem->ItemCount;	// var_24
	if (nItemCount < 32)
	{
		try
		{
			if (!bSqlOk)
				_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
			if (SUCCEEDED(pConn.CreateInstance(__uuidof(Connection))))
			{
				pConn->CursorLocation = adUseServer;	// original pushes 2
				pConn->CommandTimeout = 3;			// original pushes 3
				pConn->Open(szConnect, g_szItemLogID, g_szItemLogPWD, adConnectUnspecified);
				if (pConn->State)
				{
					char szQuote[2] = "'";	// original builds on stack (writes 0x0027 directly)
					VARIANT vAffected;
					int nPos;
					if (nItemCount == 0)
					{
						if (lpLogItem->Money > 0)
						{
							nPos = (int)(strstr(lpLogItem->CharName, szQuote) - lpLogItem->CharName);
							if (nPos > 0)
								lpLogItem->CharName[nPos] = ':';
							nPos = (int)(strstr(lpLogItem->TCharName, szQuote) - lpLogItem->TCharName);
							if (nPos > 0)
								lpLogItem->TCharName[nPos] = ':';
							// szTable is built only from constants and integer conversions (S<n>LogITEM<YY><MM>).
							if (!SqlFormat(szQuery, sizeof(szQuery),
								"insert into %s IL(UserID,CharName,IP, Flag, TUserID, TCharName, TMoney, TIP, ItemCount,  ItemCode, ItemINo, ItemINo_1,  RegistDay) values('%s', '%s', '%s', %d, '%s', '%s', %d, '%s', %d, %d, %d, %d, '%s'  ) ",
								szTable, SqlLit(lpLogItem->UserID), SqlLit(lpLogItem->CharName), SqlLit(szIP), lpLogItem->Flag,
								SqlLit(lpLogItem->TUserID), SqlLit(lpLogItem->TCharName), lpLogItem->Money, SqlLit(szTIP), lpLogItem->ItemCount,
								lpLogItem->Item[0].dwCode, lpLogItem->Item[0].dwINo[0], lpLogItem->Item[0].dwINo[1], SqlLit(szDate)))
								_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
							if (!SqlFormat(szQuery2, sizeof(szQuery2),
								"insert into %s IL(UserID,CharName,IP, Flag, TUserID, TCharName, TMoney, TIP, ItemCount,  ItemCode, ItemINo, ItemINo_1, RegistDay) values('%s', '%s', '%s', 2, '%s', '%s', %d, '%s', %d, %d, %d, %d, '%s'  ) ",
								szTable, SqlLit(lpLogItem->TUserID), SqlLit(lpLogItem->TCharName), SqlLit(szTIP),
								SqlLit(lpLogItem->UserID), SqlLit(lpLogItem->CharName), lpLogItem->Money, SqlLit(szIP), lpLogItem->ItemCount,
								lpLogItem->Item[0].dwCode, lpLogItem->Item[0].dwINo[0], lpLogItem->Item[0].dwINo[1], SqlLit(szDate)))
								_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
							VariantInit(&vAffected);
							pConn->Execute(szQuery, &vAffected, adCmdText);
							VariantClear(&vAffected);
							VariantInit(&vAffected);
							pConn->Execute(szQuery2, &vAffected, adCmdText);
							VariantClear(&vAffected);
						}
					}
					else
					{
						nPos = (int)(strstr(lpLogItem->CharName, szQuote) - lpLogItem->CharName);
						if (nPos > 0)
							lpLogItem->CharName[nPos] = ':';
						nPos = (int)(strstr(lpLogItem->TCharName, szQuote) - lpLogItem->TCharName);
						if (nPos > 0)
							lpLogItem->TCharName[nPos] = ':';
						for (int i = 0; i < nItemCount; i++)
						{
							if (!SqlFormat(szQuery, sizeof(szQuery),
								"insert into %s IL(UserID,CharName,IP, Flag, TUserID, TCharName, TMoney, TIP, ItemCount,  ItemCode, ItemINo, ItemINo_1,  RegistDay) values('%s', '%s', '%s', %d, '%s', '%s', %d, '%s', %d, %d, %d, %d, '%s'  ) ",
								szTable, SqlLit(lpLogItem->UserID), SqlLit(lpLogItem->CharName), SqlLit(szIP), lpLogItem->Flag,
								SqlLit(lpLogItem->TUserID), SqlLit(lpLogItem->TCharName), lpLogItem->Money, SqlLit(szTIP), lpLogItem->ItemCount,
								lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szDate)))
								_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
							if (!SqlFormat(szQuery2, sizeof(szQuery2),
								"insert into %s IL(UserID,CharName,IP, Flag, TUserID, TCharName, TMoney, TIP, ItemCount,  ItemCode, ItemINo, ItemINo_1, RegistDay) values('%s', '%s', '%s', 2, '%s', '%s', %d, '%s', %d, %d, %d, %d, '%s'  ) ",
								szTable, SqlLit(lpLogItem->TUserID), SqlLit(lpLogItem->TCharName), SqlLit(szTIP),
								SqlLit(lpLogItem->UserID), SqlLit(lpLogItem->CharName), lpLogItem->Money, SqlLit(szIP), lpLogItem->ItemCount,
								lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szDate)))
								_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
							VariantInit(&vAffected);
							pConn->Execute(szQuery, &vAffected, adCmdText);
							VariantClear(&vAffected);
							VariantInit(&vAffected);
							pConn->Execute(szQuery2, &vAffected, adCmdText);
							VariantClear(&vAffected);
						}
					}
				}
			}
		}
		catch (_com_error e)	// funclet 0x100334B8
		{
			DefaultLogPrintf("DB Error %d %s %s\r\n", nItemCount, (const char *)e.Description(), szQuery);
			GameManagementErrorPrintf("%s\r\n", szQuery);
		}
		// D006: original catch (CException *e), funclet 0x10033520. Omit virtual slot 0 call on e.
		catch (std::bad_alloc &)
		{
			GameManagementErrorPrintf("%s\r\n", szQuery);
		}

		if (pConn)
		{
			if (pConn->State)
				pConn->Close();
			pConn.Release();
		}
	}

	CoUninitialize();
	return 0;
}

// ===========================================================================
// 0x10033770, size 0x7F6
// Compares MXLevel / MXExp (AccountDB, table GameUser by userid) against new values.
// Returns: 0 if DB MXLevel > nMXLevel; 1 if nMXExp > DB MXExp;
//         otherwise nRet (0, or -1 on connection / ADO error). No CoInitialize.
// ===========================================================================
DLLEXPORT int GetGameUserMX(char *lpszUserID, int nMXLevel, __int64 nMXExp)
{
	_ConnectionPtr pConn = NULL;	// var_1C
	_RecordsetPtr pRs = NULL;		// var_20
	char szConnect[1024] = "";		// var_8EC
	int bRead = 0;					// var_2C
	int nRet = 0;					// var_28
	_variant_t vMXLevel;			// pvarg
	_variant_t vMXExp;				// pvargDest
	char szQuery[1024] = "";		// var_4EC
	char szTable[50] = "";			// var_DC
	char szMXExp[50] = "";			// var_A8
	vMXLevel.vt = VT_EMPTY;			// original reassigns (redundant)
	vMXExp.vt = VT_EMPTY;

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	GetGameUserTable(lpszUserID, szTable);
	// 009 (D026): returns -1 (the error value) at once. The ADO error path would go on to compare with
	// level 0 / exp 0 and could return 1, turning the failure into "update the MX columns".
	if (!SqlFormat(szQuery, sizeof(szQuery), "SELECT MXLevel, MXExp FROM  %s WHERE userid = '%s' ", szTable, SqlLit(lpszUserID)))
		return -1;

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (FAILED(hrConn) || FAILED(hrRs))
		{
			BillingDBErrorPrintf("%s\r\n", szQuery);
			nRet = -1;
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State == adStateClosed)
			{
				BillingDBErrorPrintf("%s\r\n", szQuery);
				nRet = -1;
			}
			else
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vMXLevel = pRs->Fields->GetItem("MXLevel")->Value;
					vMXExp = pRs->Fields->GetItem("MXExp")->Value;
					bRead = 1;
				}
			}
		}
	}
	catch (_com_error e)	// funclet 0x10033DFD: does not read Description
	{
		(void)e;
		BillingDBErrorPrintf("%s\r\n", szQuery);
		nRet = -1;
	}
	// D006: original catch (CException *e), funclet 0x10033E2D. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		nRet = -1;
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

	long nDBLevel;
	if (VT_HAS_VALUE(vMXLevel) && bRead)
		nDBLevel = (long)vMXLevel;
	else
		nDBLevel = 0;

	__int64 nDBExp;
	if (VT_HAS_VALUE(vMXExp) && bRead)
	{
		_bstr_t bstrExp = vMXExp;
		// Phase 009 Step 3c: MXExp is bigint (at most 20 characters), so szMXExp[50] holds it. A value that
		// does not fit returns -1 at once, like the failed SqlFormat above (comparing with exp 0 could
		// return 1 and trigger the MX update).
		if (!SafeCopy(szMXExp, sizeof(szMXExp), (const char *)bstrExp))
			return -1;
		nDBExp = _atoi64(szMXExp);
	}
	else
	{
		nDBExp = 0;
	}

	if (nMXLevel < nDBLevel)
		return 0;
	if (nMXExp > nDBExp)
		return 1;
	return nRet;
}

// ===========================================================================
// 0x10034170, size 0x3A0
// Writes MXServer / MXChar / MXLevel / MXType / MXExp into GameUser for userid.
// Returns 1 if UPDATE ran, 0 otherwise (connection / ADO error). No CoInitialize.
// ===========================================================================
DLLEXPORT int SetGameUserMX(char *lpszUserID, char *lpszMXServer, char *lpszMXChar,
							int nMXLevel, int nMXType, __int64 nMXExp)
{
	_ConnectionPtr pConn = NULL;	// var_18
	char szConnect[1024] = "";		// var_480
	char szQuery[2096] = "";		// var_CB0
	char szTable[50] = "";			// var_80
	int nRet = 0;					// var_20

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	GetGameUserTable(lpszUserID, szTable);
	bool bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
		"UPDATE %s SET MXServer = '%s', MXChar = '%s', MXLevel=%d, MXType=%d, MXExp=%I64d  WHERE userid = '%s'",
		szTable, SqlLit(lpszMXServer), SqlLit(lpszMXChar), nMXLevel, nMXType, nMXExp, SqlLit(lpszUserID));

	try
	{
		if (!bSqlOk)
			_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
		if (FAILED(pConn.CreateInstance(__uuidof(Connection))))
		{
			DefaultLogPrintf("DB \?\? \?\? %s\r\n", lpszUserID);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				VARIANT vAffected;
				VariantInit(&vAffected);
				pConn->Execute(szQuery, &vAffected, adCmdText);
				VariantClear(&vAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1003440F
	{
		DefaultLogPrintf("DB Error SetGameUserMX %s %s\r\n", (const char *)e.Description(), szQuery);
	}
	// D006: original catch (CException *e), funclet 0x10034455: only calls virtual slot 0 on e (omitted).
	catch (std::bad_alloc &)
	{
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return nRet;
}

// ===========================================================================
// 0x10034600, size 0x67F
// Logs character into GameLogDB..CharGameRecordLg (nFlag 1: RegistDay, 2: DisuseDay,
// 3: EditDay; other: empty SQL query still runs). First updates GameUser MX* if
// GetGameUserMX > 0. Character name: first single quote is doubled (one spot only).
// lpszServerName unused (uses GetServerName). UNCERTAIN: probably void, always returns 0.
// ===========================================================================
DLLEXPORT int CharRecordLog(char *lpszPID, int nCharType, char *lpszLID, char *lpszGPCode,
							char *lpszIP, char *lpszServerName, int nGameLevel, __int64 nExp,
							int nGameMoney, int nFlag)
{
	CoInitialize(NULL);

	time_t tNow = 0;
	time(&tNow);
	struct tm *pTm = localtime(&tNow);
	int nYear = pTm->tm_year + 1900;
	int nMon = pTm->tm_mon + 1;
	int nDay = pTm->tm_mday;
	int nHour = pTm->tm_hour;
	int nMin = pTm->tm_min;
	int nSec = pTm->tm_sec;

	char szYear[12] = "";			// var_44 (original 10; phase 009 Step 3c: room for any int as %04d)
	char szTable[40] = "";			// var_A4
	char szConnect[1024] = "";		// var_94C
	char szQuery[1024] = "";		// var_54C
	char szYY[10] = "";				// var_38
	sprintf(szYear, "%04d", nYear);
	strncpy(szYY, szYear + 2, 2);
	char szDate[72] = "";			// var_12C (original 50; phase 009 Step 3c: room for six ints in the format)
	szYY[2] = 0;
	sprintf(szDate, "%02d-%02d-%04d %02d:%02d:%02d", nMon, nDay, nYear, nHour, nMin, nSec);
	char szServerName[SERVER_NAME_LEN] = "";		// var_D8 (original 50; phase 009 Step 3c: GetServerName writes g_szServerName, 52)
	// Phase 009 Step 3c: szName / szTok / szRest were 30 / 32 / 32 bytes. World.exe passes szCharName[32]
	// (sLOG_SQLDATA in DllServer.cpp, up to 31 characters) and the doubling below adds one, so the original overflowed szName from
	// 30 characters on. Sized now for GameLogonID varchar(50) plus the doubled quote. A name that does not
	// fit (or NULL) is refused after the entry log line, before GetGameUserMX / SetGameUserMX (see there).
	char szName[52] = "";			// var_6C (original 30)
	GetServerName(szServerName);
	bool bNameOk = SafeCopy(szName, sizeof(szName), lpszLID);
	sprintf(szConnect, DbConnFmt(g_szLogIP), g_szLogDBName, g_szLogIP);

	// Doubles the first single quote (if not at index 0): "ab'cd" -> "ab''cd".
	char szTok[52];					// var_14C (original 32)
	char szRest[52];				// var_F8 (original 32)
	strcpy(szTok, szName);
	strcpy(szRest, szName);
	char szQuote[4];				// var_1C
	strcpy(szQuote, "'");			// original writes 0x0027 directly
	char *pQuote = strstr(szName, szQuote);
	if (pQuote - szName > 0)
	{
		strcpy(szRest, pQuote);
		// Phase 009 Step 3c: one bounded format instead of strcpy + strcat + strcat (same text); a result
		// that does not fit szName is refused like an overlong name.
		if (!SqlFormat(szName, sizeof(szName), "%s'%s", strtok(szTok, "'"), szRest))
			bNameOk = false;
	}

	DefaultLogPrintf("CharRecordLog %s %I64d\r\n", lpszPID, nExp);
	// Phase 009 Step 3c: a refused name (see above) stops here, before the MX step: no SQL is sent. The
	// billing error file gets the line an INSERT failure writes (szQuery is still empty); returns 0.
	if (!bNameOk)
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		CoUninitialize();
		return 0;
	}
	if (GetGameUserMX(lpszPID, nGameLevel, nExp) > 0)
		SetGameUserMX(lpszPID, szServerName, lpszLID, nGameLevel, nCharType, nExp);

	_ConnectionPtr pConn = NULL;	// var_18
	// UNCERTAIN: table-name format string no longer has %s%02d (was patched), original still pushes szYY, nMon.
	sprintf(szTable, "CharGameRecordLg", szYY, nMon);
	// 009 (D026): GameLogonID is SqlLit of lpszLID, the name before the original's first-quote doubling
	// (szName above). Escaping szName would double that quote twice and store "Cmp''Ch" for "Cmp'Ch";
	// SqlLit(lpszLID) gives the original's SQL text whenever its doubling was complete.
	bool bSqlOk = true;
	if (nFlag == 1)
		bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
			"insert into %s (UserID, CharType, GameLogonID,GPCode, ServerName, IP, GameLevel, Exp, GameMoney, RegistDay) values('%s',%d, '%s','%s','%s','%s', %d, %I64d, %d, '%s')",
			szTable, SqlLit(lpszPID), nCharType, SqlLit(lpszLID), SqlLit(lpszGPCode), SqlLit(szServerName), SqlLit(lpszIP), nGameLevel, nExp, nGameMoney, SqlLit(szDate));
	else if (nFlag == 2)
		bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
			"insert into %s (UserID, CharType, GameLogonID,GPCode, ServerName, IP, GameLevel, Exp, GameMoney, DisuseDay) values('%s',%d, '%s','%s','%s','%s', %d, %I64d, %d, '%s')",
			szTable, SqlLit(lpszPID), nCharType, SqlLit(lpszLID), SqlLit(lpszGPCode), SqlLit(szServerName), SqlLit(lpszIP), nGameLevel, nExp, nGameMoney, SqlLit(szDate));
	else if (nFlag == 3)
		bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
			"insert into %s (UserID, CharType, GameLogonID,GPCode, ServerName, IP, GameLevel, Exp, GameMoney, EditDay) values('%s',%d, '%s','%s','%s','%s', %d, %I64d, %d, '%s')",
			szTable, SqlLit(lpszPID), nCharType, SqlLit(lpszLID), SqlLit(lpszGPCode), SqlLit(szServerName), SqlLit(lpszIP), nGameLevel, nExp, nGameMoney, SqlLit(szDate));

	try
	{
		if (!bSqlOk)
			_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
		if (SUCCEEDED(pConn.CreateInstance(__uuidof(Connection))))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szLogID, g_szLogPWD, adConnectUnspecified);
			if (pConn->State)
			{
				VARIANT vAffected;
				VariantInit(&vAffected);
				pConn->Execute(szQuery, &vAffected, adCmdText);
				VariantClear(&vAffected);
			}
		}
	}
	catch (_com_error e)	// funclet 0x10034B81: does not read Description
	{
		(void)e;
		BillingDBErrorPrintf("%s\r\n", szQuery);
	}
	// D006: original catch (CException *e), funclet 0x10034BAA. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	CoUninitialize();
	return 0;
}

// ===========================================================================
// 0x10034E20, size 0x66E
// Checks if IP range ("a.b.c" prefix of lpszIP) exists in PCRoom..Country_KR with code lpszCode.
// Returns 1 if exactly one row, 0 if not / ADO error; 1 on CException error (D006).
// No CoInitialize.
// ===========================================================================
DLLEXPORT int GetCountryIP(char *lpszIP, char *lpszCode)
{
	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_20
	char szConnect[1024] = "";		// var_494
	char szPrefix[25] = "";			// var_84
	char szStart[4] = "";			// var_28
	char szEnd[4] = "";				// var_2C
	int nRet = 0;					// var_24
	// Phase 009 Step 3c: SplitIPRange returns -1 (all outputs "") for a NULL / over-long IP, a prefix over
	// 24 characters or a part above 999 (the original overflowed). Return 0 (not found) without a query.
	if (SplitIPRange(lpszIP, szPrefix, szStart, szEnd) < 0)
		return 0;
	_variant_t vCode;				// pvarg (read but unused)
	vCode.vt = VT_EMPTY;			// original reassigns (redundant)
	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	char szQuery[2048] = "";		// var_C94
	bool bSqlOk = SqlFormat(szQuery, sizeof(szQuery), "SELECT Code FROM Country_KR where IP='%s' AND Code='%s' ", SqlLit(szPrefix), SqlLit(lpszCode));

	try
	{
		if (!bSqlOk)
			_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path (returns 0), nothing sent
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vCode = pRs->Fields->GetItem("Code")->Value;
					nRet = 1;
				}
				else
				{
					nRet = 0;
				}
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
		else
		{
			DefaultLogPrint("DB open Error \r\n");
			// UNCERTAIN: original prints two lines when corresponding HRESULT SUCCEEDS (jl skips), preserved.
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// funclet 0x10035382: returns 0, does not close connection (destructor only)
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		return 0;
	}
	// D006: original catch (CException *e), funclet 0x1003540F: returns 1. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		DefaultLogPrintf("DB Error CException %s\r\n", szQuery);
		return 1;
	}

	// Original does not close pRs here (destructor Release only).
	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return nRet;
}

// ===========================================================================
// 0x1003C5D0, size 0x424
// Subtracts nUseTime from userid's UsePeriod (AccountDB, table GameUser), then calls UserUseTimeResult.
// Returns 1 if UPDATE ran and UserUseTimeResult > 0, else -2. lpszIP unused.
// No CoInitialize.
// ===========================================================================
DLLEXPORT int UserUseTime(char *lpszPID, char *lpszCID, char *lpszIP, char *lpszServerName,
						  char *lpszGPCode, int nUseTime, char *pFlag)
{
	_ConnectionPtr pConn = NULL;	// var_18
	char szConnect[1024] = "";		// var_480
	char szQuery[2096] = "";		// var_CB0
	char szTable[50] = "";			// var_80
	int nRet = 0;					// var_20
	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	char szServer[512];				// var_EB0: copied but unused
	// Phase 009 Step 3c: the original strcpy overflowed szServer on a name of 512 or more. Such a name
	// (or NULL) fails the UPDATE below through the D026 ADO error path (-2, nothing sent).
	bool bServerOk = SafeCopy(szServer, sizeof(szServer), lpszServerName);
	GetGameUserTable(lpszPID, szTable);

	try
	{
		if (FAILED(pConn.CreateInstance(__uuidof(Connection))))
		{
			// Original pushes (lpszPID, nUseTime) though format has only one %d: prints lpszPID address.
			DefaultLogPrintf("UserUseTime DB Error %d\r\n", (int)lpszPID, nUseTime);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				if (!bServerOk	// Phase 009 Step 3c: server name did not fit szServer (see above)
					|| !SqlFormat(szQuery, sizeof(szQuery),
					"update %s set UsePeriod = UsePeriod - %d where userid = '%s' and ServerName = '%s' and GPCode = '%s'  ",
					szTable, nUseTime, SqlLit(lpszPID), SqlLit(lpszServerName), SqlLit(lpszGPCode)))
					_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path (-2), nothing sent
				VARIANT vAffected;
				VariantInit(&vAffected);
				pConn->Execute(szQuery, &vAffected, adCmdText);
				VariantClear(&vAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1003C889
	{
		DefaultLogPrintf("UserUseTime DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszPID, pFlag, szQuery);
	}
	// D006: original catch (CException *e), funclet 0x1003C8EF. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszPID, pFlag, szQuery);
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	if (!nRet || UserUseTimeResult(lpszPID, lpszCID, lpszServerName, lpszGPCode, pFlag) <= 0)
		nRet = -2;
	return nRet;
}

// ===========================================================================
// 0x1003CB10, size 0x424
// Instruction-for-instruction identical to UserUseTime, differing only in two log strings.
// ===========================================================================
DLLEXPORT int UserUseTimeAuto(char *lpszPID, char *lpszCID, char *lpszIP, char *lpszServerName,
							  char *lpszGPCode, int nUseTime, char *pFlag)
{
	_ConnectionPtr pConn = NULL;	// var_18
	char szConnect[1024] = "";		// var_480
	char szQuery[2096] = "";		// var_CB0
	char szTable[50] = "";			// var_80
	int nRet = 0;					// var_20
	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	char szServer[512];				// var_EB0: copied but unused
	// Phase 009 Step 3c: the original strcpy overflowed szServer on a name of 512 or more. Such a name
	// (or NULL) fails the UPDATE below through the D026 ADO error path (-2, nothing sent).
	bool bServerOk = SafeCopy(szServer, sizeof(szServer), lpszServerName);
	GetGameUserTable(lpszPID, szTable);

	try
	{
		if (FAILED(pConn.CreateInstance(__uuidof(Connection))))
		{
			DefaultLogPrintf("DB \?\? \?\?E%s %d\r\n", lpszPID, nUseTime);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				if (!bServerOk	// Phase 009 Step 3c: server name did not fit szServer (see above)
					|| !SqlFormat(szQuery, sizeof(szQuery),
					"update %s set UsePeriod = UsePeriod - %d where userid = '%s' and ServerName = '%s' and GPCode = '%s'  ",
					szTable, nUseTime, SqlLit(lpszPID), SqlLit(lpszServerName), SqlLit(lpszGPCode)))
					_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path (-2), nothing sent
				VARIANT vAffected;
				VariantInit(&vAffected);
				pConn->Execute(szQuery, &vAffected, adCmdText);
				VariantClear(&vAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet same as UserUseTime (FuncInfo 0x1005B0DC)
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszPID, pFlag, szQuery);
	}
	// D006: original catch (CException *e). Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszPID, pFlag, szQuery);
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	if (!nRet || UserUseTimeResult(lpszPID, lpszCID, lpszServerName, lpszGPCode, pFlag) <= 0)
		nRet = -2;
	return nRet;
}

// ===========================================================================
// 0x1003D050, size 0x7C
// Calls SearchChannelDetail up to 3 times until result >= 0. Returns last result.
// ===========================================================================
DLLEXPORT int SearchChannel(char *lpszUserID)
{
	char szChannel[256] = "";		// var_108 (result discarded)
	int nRet = SearchChannelDetail(lpszUserID, szChannel);
	if (nRet < 0)
	{
		nRet = SearchChannelDetail(lpszUserID, szChannel);
		if (nRet < 0)
			nRet = SearchChannelDetail(lpszUserID, szChannel);
	}
	return nRet;
}

// ===========================================================================
// 0x1003D0F0, size 0x145
// Computes PC bang usage time: GPCode type 1 (T) with PG 0 deducts player time
// (UserUseTime), PG 1 deducts PC bang time (PCUseTimeLog, SetEditDayRNoPCTime).
// Max 4200 minutes. Returns UserUseTime / PCSearchRNoTime result, or 0.
// ===========================================================================
DLLEXPORT int PCUse(char *lpszPID, char *lpszGPCode, char *lpszServerName, char *lpszIP,
					int nRNo, char *s_guid)
{
	CoInitialize(NULL);
	int nRet = 0;					// var_10
	time_t tNow = 0;
	time(&tNow);
	char szPG[3] = "";				// var_14 (3 bytes)
	// Phase 009 Step 3c: out-buffer contract PCUse:lpszServerName = 64 (World.exe passes
	// rsServerConfig.szServerName[64], K025; no caller in this DLL). g_szServerName is char[52], so the
	// copy fits; unchanged.
	if (!strcmp(lpszServerName, ""))
		strcpy(lpszServerName, g_szServerName);	// writes to caller buffer
	DefaultLogPrintf("PCUse lpszPID [%s] lpszGPCode[%s] ServerName[%s] lpszIP[%s], lpszRNo[%d] \r\n",
		lpszPID, lpszGPCode, g_szServerName, lpszIP, nRNo);
	int nGPType = GetGPCode(lpszGPCode, szPG);
	int nPG = atoi(szPG);
	int nUseTime = GetPCUseTime(lpszPID, g_szServerName);
	if (nUseTime > 4200)
		nUseTime = 4200;

	if (nGPType == 1)
	{
		if (nPG == 0)
		{
			nRet = UserUseTime(lpszPID, g_szCharName, lpszIP, g_szServerName, lpszGPCode, nUseTime, (char *)"1");
		}
		else if (nPG == 1)
		{
			nRet = PCSearchRNoTime(nRNo);
			PCUseTimeLog(nRNo, lpszPID, lpszIP, g_szServerName, lpszGPCode, nUseTime, s_guid);
			SetEditDayRNoPCTime(lpszPID, nRNo, tNow);
		}
	}

	DefaultLogPrintf("PCUse [%s][%d][%d] [%d]\r\n", lpszPID, nRNo, nRet, nUseTime);
	CoUninitialize();
	return nRet;
}

// ===========================================================================
// 0x1003D2A0, size 0x39A
// Subtracts nUseTime from PC bang UsePeriod (RegIPAddress, by IP's RNo).
// Returns -1 if IP is not a PC bang; -2 if PC bang is out of time (before or after deduction);
// otherwise remaining time (PCSearchIPTime). No CoInitialize.
// Parameter order per machine code, confirmed 005-04 (7 params, see Exports_K7.h). Server's
// LPFN_PCUseTime typedef mismatched, fixed server-side in phase 008 (D015); World.exe does not call this.
// ===========================================================================
DLLEXPORT int PCUseTime(char *lpszPID, char *lpszCID, char *lpszServerName, int nUseTime,
						char *lpszIP, char *lpszUnused, char *pFlag)
{
	_ConnectionPtr pConn = NULL;	// ppv
	char szConnect[1024] = "";		// var_44C
	char szQuery[2096] = "";		// var_C7C

	int nRNo = PCSearchIPRNo(lpszIP);	// var_1C
	if (nRNo <= 0)
		return -1;
	if (PCSearchIPTime(lpszIP) <= 0)
		return -2;

	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	char szCID[512];				// var_E7C: copied but unused
	// Phase 009 Step 3c: the original strcpy overflowed szCID on a value of 512 or more. Such a value (or
	// NULL) fails the UPDATE below through the D026 ADO error path (nothing sent; the return is still
	// PCSearchIPTime's, as after any ADO error).
	bool bCIDOk = SafeCopy(szCID, sizeof(szCID), lpszCID);

	try
	{
		if (FAILED(pConn.CreateInstance(__uuidof(Connection))))
		{
			DefaultLogPrintf("DB \?\? \?\?E%s %d \r\n", lpszPID, nUseTime);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				if (!bCIDOk	// Phase 009 Step 3c: lpszCID did not fit szCID (see above)
					|| !SqlFormat(szQuery, sizeof(szQuery), "update RegIPAddress set UsePeriod = UsePeriod - %d where RNo = %d and Active=1 ",
					nUseTime, nRNo))
					_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path, nothing sent
				VARIANT vAffected;
				VariantInit(&vAffected);
				pConn->Execute(szQuery, &vAffected, adCmdText);
				VariantClear(&vAffected);
			}
		}
	}
	catch (_com_error e)	// funclet 0x1003D5AB
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		// Original prints pFlag (pointer) with %d.
		BillingDBErrorPrintf("%s|%d|%s \r\n", lpszPID, (int)pFlag, szQuery);
	}
	// D006: original catch (CException *e), funclet 0x1003D611. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%d|%s \r\n", lpszPID, (int)pFlag, szQuery);
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	int nTime = PCSearchIPTime(lpszIP);
	int nRet = -2;
	if (nTime > 0)
		nRet = nTime;
	return nRet;
}

// ===========================================================================
// 0x1003D730, size 0x1168
// Gets RegIPAddress (PCRoom) Active='3' row with smallest RNo for userid: copies GPCode, Pid to
// out params, adds IPAddress1..3 to IP list (PCInsIPList(PMNo, RNo, IP, 1)).
// Returns RNo if found, 0 if none, -1 on ADO / CException error. No CoInitialize.
// ===========================================================================
DLLEXPORT int PCSearchReserve(char *lpszUserID, char *lpszGPCode, char *lpszPid)
{
	_ConnectionPtr pConn = NULL;	// var_24
	_RecordsetPtr pRs = NULL;		// var_1C
	char szConnect[1024] = "";		// var_4D0
	int bRead = 0;					// var_20
	// Declaration order matches VariantInit order in original (= destructor order).
	_variant_t vPMNo;				// pvarg
	_variant_t vRNo;				// pvargDest
	_variant_t vGPCode;				// pvarSrc
	_variant_t vIP1;				// var_88
	_variant_t vIP2;				// var_B8
	_variant_t vIP3;				// var_68
	_variant_t vPid;				// var_A8
	// Original reassigns vt = VT_EMPTY for all 7 vars (redundant).
	vPMNo.vt = VT_EMPTY;
	vRNo.vt = VT_EMPTY;
	vGPCode.vt = VT_EMPTY;
	vIP1.vt = VT_EMPTY;
	vIP2.vt = VT_EMPTY;
	vIP3.vt = VT_EMPTY;
	vPid.vt = VT_EMPTY;

	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	char szQuery[2048] = "";		// var_CD0
	bool bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
		" SELECT TOP 1 PMNo, RNo, GPCode, IPAddress1, IPAddress2, IPAddress3, Pid FROM RegIPAddress  WHERE userid = '%s' AND Active='3'  ORDER BY RNo ASC",
		SqlLit(lpszUserID));

	try
	{
		if (!bSqlOk)
			_com_issue_error(E_INVALIDARG);	// 009 (D026): ADO error path (-1), nothing sent
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vPMNo   = pRs->Fields->GetItem("PMNo")->Value;
					vRNo    = pRs->Fields->GetItem("RNo")->Value;
					vGPCode = pRs->Fields->GetItem("GPCode")->Value;
					vIP1    = pRs->Fields->GetItem("IPAddress1")->Value;
					vIP2    = pRs->Fields->GetItem("IPAddress2")->Value;
					vIP3    = pRs->Fields->GetItem("IPAddress3")->Value;
					vPid    = pRs->Fields->GetItem("Pid")->Value;
					bRead = 1;
				}
				else
				{
					bRead = 0;
				}
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
		else
		{
			DefaultLogPrint("DB open Error \r\n");
			// UNCERTAIN: original prints two lines when corresponding HRESULT SUCCEEDS (jl skips), preserved.
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// funclet 0x1003E6B3: returns -1, does not close connection (destructor only)
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		return -1;
	}
	// D006: original catch (CException *e), funclet 0x1003E792: returns -1. Omit virtual slot 0 call on e.
	catch (std::bad_alloc &)
	{
		DefaultLogPrintf("DB Error CException %s\r\n", szQuery);
		return -1;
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

	_bstr_t bstrPMNo;				// ppv: NULL if unreadable (PCInsIPList receives NULL)
	if (VT_HAS_VALUE(vPMNo) && bRead)
		bstrPMNo = _bstr_t(vPMNo);

	if (VT_HAS_VALUE(vRNo) && bRead)
	{
		_bstr_t bstrRNo = vRNo;		// converts to string and discards (as in original)
	}

	// Phase 009 Step 3c: GPCode and Pid are bounded by the out-buffer contract (Exports_K7.h); the original
	// strcpy overflowed the caller. A value that does not fit returns -1 (the ADO error value) with one log
	// line, before any PCInsIPList; that out buffer is "" (a GPCode already copied stays).
	if (VT_HAS_VALUE(vGPCode) && bRead)
	{
		_bstr_t bstrGPCode = vGPCode;
		if (!SafeCopy(lpszGPCode, PCSEARCHRESERVE_GPCODE_OUT, (const char *)bstrGPCode))
		{
			DefaultLogPrintf("PCSearchReserve: %s's GPCode longer than %d refused\r\n", lpszUserID,
				PCSEARCHRESERVE_GPCODE_OUT - 1);
			return -1;
		}
	}

	if (VT_HAS_VALUE(vPid) && bRead)
	{
		_bstr_t bstrPid = vPid;
		if (!SafeCopy(lpszPid, PCSEARCHRESERVE_PID_OUT, (const char *)bstrPid))
		{
			DefaultLogPrintf("PCSearchReserve: %s's Pid longer than %d refused\r\n", lpszUserID,
				PCSEARCHRESERVE_PID_OUT - 1);
			return -1;
		}
	}

	if (VT_HAS_VALUE(vIP1) && bRead)
	{
		_bstr_t bstrIP = vIP1;
		PCInsIPList((char *)bstrPMNo, (long)vRNo, (char *)bstrIP, 1);
	}

	if (VT_HAS_VALUE(vIP2) && bRead)
	{
		_bstr_t bstrIP = vIP2;
		PCInsIPList((char *)bstrPMNo, (long)vRNo, (char *)bstrIP, 1);
	}

	if (VT_HAS_VALUE(vIP3) && bRead)
	{
		_bstr_t bstrIP = vIP3;
		PCInsIPList((char *)bstrPMNo, (long)vRNo, (char *)bstrIP, 1);
	}

	if (bRead)
		return (int)vRNo;			// _variant_t -> int (VT_INT)
	return 0;
}
