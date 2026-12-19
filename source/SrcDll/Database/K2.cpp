// K2.cpp - K2 part of batch 2 (005-03): UserUseTimeResult, UserUseTimeLog, PCRNoReservProduct,
// GetPCBangInfo2, CurrentIPSearchPMNo, CurrentIPSearchRNo, WithSODRecordRanks, ClanMoney,
// WithSOD2RecordRanks, PCUseTimeLog, PCHelpSearch.
// Reconstructed from server/Database.dll (VC7) per re/dump/Database/funcs, 2026-12-11.
// Faithful reconstruction: preserves original behavior, including bugs. Fixes will be done in a later step.
//
// Config variables: IP / login / password / DB name operands point into .data, matching
// addresses of g_sz* variables in DatabaseDll.h (measured from push operands in machine code), by IDA suffix:
//   no suffix = AccountDB, _2 = GameLogDB, _3 = PCRoom, _5 = PCRoomLog, _4 = Sod2Db, _0 = ClanDB.
#include "DatabaseDll.h"
#include "../../Shared/SqlSafe.h"

// Original checks "has value" with two comparisons: vt != VT_NULL then vt != VT_EMPTY.
#define VT_HAS_VALUE(v)		((v).vt != VT_NULL && (v).vt != VT_EMPTY)

// ===========================================================================
// 0x1000F2C0, size 0x6AD
// Read player UsePeriod in AccountDB..<c>GameUser by userid, ServerName, GPCode.
// Returns UsePeriod if exactly one row and column is non-NULL, else 0 (including ADO error).
// lpszCID unused. lpszFlag used only in error log line. Does not call CoInitialize.
// ===========================================================================
DLLEXPORT int UserUseTimeResult(char *lpszPID, char *lpszCID, char *lpszServerName,
								char *lpszGPCode, char *lpszFlag)
{
	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_1C
	_variant_t vUsePeriod;			// pvarg

	char szConnect[1024] = "";		// Buffer (var_CCC)
	char szQuery[2096] = "";		// String (var_8CC)
	char szTable[50] = "";			// var_9C
	char szServerName[512];			// var_ECC: copies lpszServerName, unused

	// Original also pushed g_szAccountIP though format string had only one %s; now Data Source (D014, see DatabaseDll.h).
	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	// Phase 009 Step 3c: copied whole or the call returns 0 like a rejected query below (no log).
	// The original overflowed szServerName[512] from 512 characters.
	if (!SafeCopy(szServerName, sizeof(szServerName), lpszServerName))
		return 0;
	GetGameUserTable(lpszPID, szTable);
	// Same result as the ADO failure path below (UsePeriod never read): return 0.
	if (!SqlFormat(szQuery, sizeof(szQuery),
		" SELECT UsePeriod FROM %s  WHERE userid = '%s' AND ServerName = '%s' AND GPCode = '%s'  ",
		szTable, SqlLit(lpszPID), SqlLit(lpszServerName), SqlLit(lpszGPCode)))
		return 0;

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);

			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
					vUsePeriod = pRs->Fields->GetItem("UsePeriod")->Value;
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
		else
		{
			// Print condition inverted relative to log message (prints on creation success), kept as original.
			DefaultLogPrint("DB open Error \r\n");
			if (hrConn >= 0)
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (hrRs >= 0)
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// FuncInfo: catch by value
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszPID, lpszFlag, szQuery);
	}
	// D006: original catches CException* (MFC70), funclet 0x1000F8E7. Omit virtual call on slot 0 of e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszPID, lpszFlag, szQuery);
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

	int nUsePeriod;
	if (VT_HAS_VALUE(vUsePeriod))
		nUsePeriod = (long)vUsePeriod;
	else
		nUsePeriod = 0;
	return nUsePeriod;
}

// ===========================================================================
// 0x1000FB20, size 0x46B
// Insert a row into GameLogDB..UserUseTimeLog<YY><MM> (YY = last 2 digits of year).
// Returns 1 if Execute ran, else 0. Does not call CoInitialize.
// ===========================================================================
DLLEXPORT int UserUseTimeLog(char *lpszUserID, char *lpszGameLogonID, char *lpszIP,
							 char *lpszServerName, char *lpszGPCode, int nUsePeriod,
							 char *lpszFlag)
{
	_ConnectionPtr pConn = NULL;	// var_18

	char szConnect[1024] = "";		// Buffer (var_CC0)
	char szQuery[2096] = "";		// String (var_8C0)
	char szYY[10] = "";				// Destination (var_2C)
	char szYear[10] = "";			// var_38
	char szTable[40] = "";			// var_90
	int bDone = 0;					// var_20
	char szServerName[512];			// var_EC0: copies lpszServerName, unused

	sprintf(szConnect, DbConnFmt(g_szLogIP), g_szLogDBName, g_szLogIP);
	// Phase 009 Step 3c: copied whole or the call returns 0 (nothing run, no log), as a rejected query
	// below does. The original overflowed szServerName[512] from 512 characters.
	if (!SafeCopy(szServerName, sizeof(szServerName), lpszServerName))
		return 0;

	time_t tNow;
	time(&tNow);
	struct tm *pTm = localtime(&tNow);
	int nMonth = pTm->tm_mon + 1;
	bool bSqlOk = true;				// 009 (D026): false when a SQL piece is rejected or does not fit
	if (!SqlFormat(szYear, sizeof(szYear), "%04d", pTm->tm_year + 1900))
		bSqlOk = false;
	strncpy(szYY, &szYear[2], 2);
	szYY[2] = 0;
	if (!SqlFormat(szTable, sizeof(szTable), "UserUseTimeLog%s%02d", szYY, nMonth))
		bSqlOk = false;

	try
	{
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		if (FAILED(hr))
		{
			// Original string had characters lost (literal '?' in binary).
			DefaultLogPrintf("DB ?? ??E%s %d\r\n", lpszUserID, nUsePeriod);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szLogID, g_szLogPWD, adConnectUnspecified);

			if (pConn->State)
			{
				bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
					"insert into %s (UserID, GameLogonID,GPCode, ServerName, UsePeriod, IP ) values('%s','%s','%s','%s', %d, '%s')",
					szTable, SqlLit(lpszUserID), SqlLit(lpszGameLogonID), SqlLit(lpszGPCode), SqlLit(lpszServerName), nUsePeriod, SqlLit(lpszIP)) && bSqlOk;
				// A rejected query: run nothing, bDone stays 0 and the connection is closed below,
				// as on an ADO failure.
				if (bSqlOk)
				{
					VARIANT vRecordsAffected;
					VariantInit(&vRecordsAffected);
					pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
					VariantClear(&vRecordsAffected);
					bDone = 1;
				}
			}
		}
	}
	catch (_com_error e)	// FuncInfo: catch by value
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, lpszFlag, szQuery);
	}
	// D006: original catches CException* (MFC70), funclet 0x1000FEB4. Omit virtual call on slot 0 of e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, lpszFlag, szQuery);
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return bDone;
}

// ===========================================================================
// 0x100100B0, size 0x1A
// Logs only, returns 0. (LPFN_PCRNoReservProduct declares return type long, same 4 bytes.)
// ===========================================================================
DLLEXPORT int PCRNoReservProduct(int lpszRNo, char *lpszGPCode)
{
	DefaultLogPrintf("PCRNoReservProduct lpszRNo [%d ] lpszGPCode [%s]\r\n", lpszRNo, lpszGPCode);
	return 0;
}

// ===========================================================================
// 0x100100E0, size 0x7BC
// Read PC bang BusinessName, BAddress1 in AccountDB..PCBangMember by PMNo.
// Returns 1 if exactly one row (copies non-NULL columns to two out params), 0 if no row,
// -1 on ADO object creation error, closed connection, or ADO error.
// ===========================================================================
DLLEXPORT int GetPCBangInfo2(int nPMNo, char *lpszBusinessName, char *lpszBAddress1)
{
	_ConnectionPtr pConn = NULL;	// var_1C
	_RecordsetPtr pRs = NULL;		// var_20

	char szConnect[1024] = "";		// Buffer (var_884)
	int bFound = 0;					// var_28
	int nRet = 0;					// var_24
	_variant_t vBusinessName;		// pvarg
	_variant_t vBAddress1;			// pvargDest
	char szQuery[1024] = "";		// String (var_484)

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	// Same as the ADO failure path below (out buffers untouched): log the (empty) query, return -1.
	if (!SqlFormat(szQuery, sizeof(szQuery), "SELECT BusinessName, BAddress1 FROM PCBangMember WHERE PMNo = %d ", nPMNo))
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		return -1;
	}

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);

			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vBusinessName = pRs->Fields->GetItem("BusinessName")->Value;
					vBAddress1 = pRs->Fields->GetItem("BAddress1")->Value;
					bFound = 1;
					nRet = 1;
				}
			}
			else
			{
				BillingDBErrorPrintf("%s\r\n", szQuery);
				nRet = -1;
			}
		}
		else
		{
			BillingDBErrorPrintf("%s\r\n", szQuery);
			nRet = -1;
		}
	}
	catch (_com_error e)	// FuncInfo: catch by value
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		nRet = -1;
	}
	// D006: original catches CException* (MFC70), funclet 0x1001078A. Omit virtual call on slot 0 of e.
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

	// Phase 009 Step 3c: the values reach the caller's buffers only when both fit their out-buffer
	// contracts (GETPCBANGINFO2_NAME_OUT / _ADDR_OUT, Exports_K2.h); otherwise neither buffer is written
	// and the call ends like the error path (log the query, return -1). The original strcpy'd unbounded.
	bool bName = VT_HAS_VALUE(vBusinessName) && bFound;
	bool bAddr = VT_HAS_VALUE(vBAddress1) && bFound;
	_bstr_t bstrName = bName ? _bstr_t(vBusinessName) : _bstr_t();
	_bstr_t bstrAddr = bAddr ? _bstr_t(vBAddress1) : _bstr_t();
	char szName[GETPCBANGINFO2_NAME_OUT];
	char szAddr[GETPCBANGINFO2_ADDR_OUT];
	if ((bName && !SafeCopy(szName, sizeof(szName), (const char *)bstrName))
		|| (bAddr && !SafeCopy(szAddr, sizeof(szAddr), (const char *)bstrAddr)))
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		return -1;
	}
	if (bName)
		strcpy(lpszBusinessName, szName);
	if (bAddr)
		strcpy(lpszBAddress1, szAddr);
	return nRet;
}

// ===========================================================================
// 0x10010A90, size 0x619
// PMNo of first row in PCRoom..IPList with IP = lpszIP.
// Returns PMNo (0 if NULL), 0 if no row or closed connection,
// -1 on ADO object creation error or ADO error.
// ===========================================================================
DLLEXPORT int CurrentIPSearchPMNo(char *lpszIP)
{
	_ConnectionPtr pConn = NULL;	// var_1C
	_RecordsetPtr pRs = NULL;		// var_20

	char szConnect[1024] = "";		// Buffer (var_874)
	char szQuery[1024] = "";		// String (var_474)
	int bFound = 0;					// var_28
	int nRet = 0;					// var_24
	_variant_t vPMNo;				// pvarg

	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	// Same as the ADO failure path below: log the (empty) query, return -1.
	if (!SqlFormat(szQuery, sizeof(szQuery), "SELECT Top 1 PMNo FROM IPList where IP='%s' ", SqlLit(lpszIP)))
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		return -1;
	}

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);

			// Closed connection: no log, return 0.
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vPMNo = pRs->Fields->GetItem("PMNo")->Value;
					bFound = 1;
				}
			}
		}
		else
		{
			BillingDBErrorPrintf("%s\r\n", szQuery);
			nRet = -1;
		}
	}
	catch (_com_error e)	// FuncInfo: catch by value
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		nRet = -1;
	}
	// D006: original catches CException* (MFC70), funclet 0x1001101F. Omit virtual call on slot 0 of e.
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

	if (bFound)
	{
		if (VT_HAS_VALUE(vPMNo))
			nRet = (long)vPMNo;
		else
			nRet = 0;
	}
	return nRet;
}

// ===========================================================================
// 0x10011240, size 0x619
// Like CurrentIPSearchPMNo (identical machine code, only SQL query and column name differ):
// RNo of newest row (highest INO) in PCRoom..IPList with IP = lpszIP.
// ===========================================================================
DLLEXPORT int CurrentIPSearchRNo(char *lpszIP)
{
	_ConnectionPtr pConn = NULL;	// var_1C
	_RecordsetPtr pRs = NULL;		// var_20

	char szConnect[1024] = "";		// Buffer (var_874)
	char szQuery[1024] = "";		// String (var_474)
	int bFound = 0;					// var_28
	int nRet = 0;					// var_24
	_variant_t vRNo;				// pvarg

	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	// Same as the ADO failure path below: log the (empty) query, return -1.
	if (!SqlFormat(szQuery, sizeof(szQuery), "SELECT Top 1 RNo FROM IPList where IP='%s' ORDER BY INO DESC ", SqlLit(lpszIP)))
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		return -1;
	}

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);

			// Closed connection: no log, return 0.
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vRNo = pRs->Fields->GetItem("RNo")->Value;
					bFound = 1;
				}
			}
		}
		else
		{
			BillingDBErrorPrintf("%s\r\n", szQuery);
			nRet = -1;
		}
	}
	catch (_com_error e)	// FuncInfo: catch by value
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		nRet = -1;
	}
	// D006: original catches CException* (MFC70), funclet 0x100117CF. Omit virtual call on slot 0 of e.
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

	if (bFound)
	{
		if (VT_HAS_VALUE(vRNo))
			nRet = (long)vRNo;
		else
			nRet = 0;
	}
	return nRet;
}

// ===========================================================================
// 0x100119F0, size 0x8A5
// Record SOD result into Sod2Db..SODRecord<YY><MM>, read @@identity (SNo), then send SNo to web
// (SODRecord_Web). Always returns 0. BusinessName / BAddress1 written as empty strings, PMNo as 0
// (original does not call GetPCBangInfo2). lpszIP unused.
// Connection creation error or closed connection: no log. Recordset creation result is unchecked.
// ===========================================================================
DLLEXPORT int WithSODRecordRanks(char *lpszUserID, char *lpszCharName, int CharType, int point,
								 int KillCount, int GLevel, int TotalPoint, int TotalUser,
								 int SuccessUser, int PCRNo, char *lpszGPCode, char *lpszIP,
								 long servertime)
{
	CoInitialize(NULL);

	char szServerName[SERVER_NAME_LEN] = "";		// var_D4 (original 50; Phase 009 Step 3c: GetServerName contract)
	char szYear[10] = "";			// Buffer (var_48)
	char szYY[10] = "";				// Destination (var_3C)
	char szTable[50] = "";			// var_108
	char szConnect[1024] = "";		// var_660
	char szQuery[2048] = "";		// var_1260
	char szIdentity[1024] = "";		// String (var_A60)
	char szBusinessName[100] = "";	// var_260
	char szBAddress1[100] = "";		// var_1FC
	char szSNo[20] = "";			// ArgList (var_70)
	int bFound = 0;					// var_2C
	_variant_t vSNo;				// pvarg

	time_t tNow = 0;
	time(&tNow);
	struct tm *pTm = localtime(&tNow);
	int nYear = pTm->tm_year + 1900;
	int nMonth = pTm->tm_mon + 1;
	int nDay = pTm->tm_mday;
	int nHour = pTm->tm_hour;
	int nMin = pTm->tm_min;
	int nSec = pTm->tm_sec;
	bool bSqlOk = true;				// 009 (D026): false when a SQL piece is rejected or does not fit
	if (!SqlFormat(szYear, sizeof(szYear), "%04d", nYear))
		bSqlOk = false;
	strncpy(szYY, &szYear[2], 2);
	char szRegistDay[128] = "";		// var_198
	szYY[2] = 0;
	if (!SqlFormat(szRegistDay, sizeof(szRegistDay), "%02d-%02d-%04d %02d:%02d:%02d", nMonth, nDay, nYear, nHour, nMin, nSec))
		bSqlOk = false;
	if (!SqlFormat(szTable, sizeof(szTable), "SODRecord%s%02d", szYY, nMonth))
		bSqlOk = false;
	GetServerName(szServerName);
	sprintf(szConnect, DbConnFmt(g_szSODIP), g_szSODDBName, g_szSODIP);

	// Contribution ratio relative to winner average score.
	// Original computes in x87: fild/fidiv (int), add 1.0f, multiply 100.0f, __ftol2.
	// Confirmed (005-04): constants 10050010 = 1.0f, 10050800 = 100.0f; x87 runs at 53-bit precision
	// so double yields the same result; __ftol2 truncates toward 0. nAvg = 0 divides by 0 (as original).
	// Fixed in 006-02: __ftol2 returns 64-bit value (edx:eax), original keeps low 32 bits. Direct (int) cast gives
	// 0x80000000 on int overflow or NaN (div by 0); via __int64 yields the exact low 32 bits
	// as original (NaN / inf -> 0, 2e11 -> -1863462912). Measured: k2.json sod-avg0, sod2-overflow.
	int nContribute;
	if (SuccessUser == 0)
	{
		nContribute = 100;
	}
	else
	{
		int nAvg = TotalPoint / SuccessUser;
		nContribute = (int)(__int64)(((double)(point - nAvg) / nAvg + 1.0) * 100.0);
	}

	bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
		"INSERT INTO %s (UserID, CharName, CharType, Point, KillCount, GLevel, TotalPoint, TotalUser, SuccessUser, ServerName, PCRNo, GPCode, Contribute, RegistDay, BusinessName, BAddress1, PMNo, ServerTime)  VALUES ('%s', '%s', %d, %d, %d, %d, %d, %d, %d, '%s', %d, '%s', %d, '%s', '%s','%s',%d, %d)",
		szTable, SqlLit(lpszUserID), SqlLit(lpszCharName), CharType, point, KillCount, GLevel, TotalPoint,
		TotalUser, SuccessUser, SqlLit(szServerName), PCRNo, SqlLit(lpszGPCode), nContribute, SqlLit(szRegistDay),
		SqlLit(szBusinessName), SqlLit(szBAddress1), 0, servertime) && bSqlOk;
	if (!SqlFormat(szIdentity, sizeof(szIdentity), "select @@identity as SNo "))
		bSqlOk = false;
	// Same as the ADO failure path below (nothing sent to the web): log, CoUninitialize, return 0.
	if (!bSqlOk)
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		CoUninitialize();
		return 0;
	}

	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_1C

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szSODID, g_szSODPWD, adConnectUnspecified);

			if (pConn->State)
			{
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);

				pRs->Open(szIdentity, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vSNo = pRs->Fields->GetItem("SNo")->Value;
					bFound = 1;
				}
			}
		}
	}
	catch (_com_error e)	// FuncInfo: catch by value
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
	}
	// D006: original catches CException* (MFC70), funclet 0x100121E8. Omit virtual call on slot 0 of e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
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

	if (VT_HAS_VALUE(vSNo) && bFound)
	{
		_bstr_t bstrSNo = vSNo;
		// Phase 009 Step 3c: SNo is an int identity (at most 11 characters), so it always fits szSNo[20];
		// a value that did not would end like no row: nothing sent to the web.
		if (SafeCopy(szSNo, sizeof(szSNo), (const char *)bstrSNo))
			SODRecord_Web(szSNo);
	}

	CoUninitialize();
	return 0;
}

// ===========================================================================
// 0x100124D0, size 0x10AB
// Read / add / subtract clan fund money in ClanDB..S<n>ClanMain (n by server name).
//   nClanMoney = 0: read only, returns current ClanMoney (logs "RET").
//   nGubun = 0: returns current ClanMoney, no log.
//   nGubun = 1: subtract nClanMoney (OperCode '01'); nGubun = 2: add (OperCode '02', only if DelActive=0).
//     Write ClanMoneyLog, re-read ClanMoney, return new value (0 if no row).
//   other nGubun: no new query written, step 2 still runs: re-Executes step 1 SELECT
//     (shared szQuery) and empty insert query, Opens empty SELECT (as original).
//   -1: ADO object creation error, closed connection, or ADO error in first read step.
// Early return paths do not call CoUninitialize (as original).
// Parameters per LPFN_ClanMoney (lpszPID, GameLogonID, lpszClanMoney, Gubun).
// ===========================================================================
DLLEXPORT int ClanMoney(char *lpszPID, char *GameLogonID, int lpszClanMoney, int Gubun)
{
	char szServerName[SERVER_NAME_LEN] = "";		// var_D8 (original 50; Phase 009 Step 3c: GetServerName contract)
	char szClanTable[50] = "";		// Buffer (var_A4)
	bool bSqlOk = true;				// 009 (D026): false when a SQL piece is rejected or does not fit

	GetServerName(szServerName);
	// Japanese server names (Shift-JIS) and test server names -> clan table.
	if (!strcmp(szServerName, "\x83\x8B\x83\x56\x83\x66\x83\x42"))				// ルシディ
		if (!SqlFormat(szClanTable, sizeof(szClanTable), "S1ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, "\x83\x5C\x83\x79\x83\x65\x83\x42\x83\x49"))		// ソペティオ
		if (!SqlFormat(szClanTable, sizeof(szClanTable), "S2ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, "\x83\x41\x83\x45\x83\x46\x83\x8B"))				// アウェル
		if (!SqlFormat(szClanTable, sizeof(szClanTable), "S3ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, "\x83\x8B\x83\x56\x83\x66\x83\x42" "4"))			// ルシディ4
		if (!SqlFormat(szClanTable, sizeof(szClanTable), "S4ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, "\x83\x8B\x83\x56\x83\x66\x83\x42" "5"))			// ルシディ5
		if (!SqlFormat(szClanTable, sizeof(szClanTable), "S5ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, "\x83\x8B\x83\x56\x83\x66\x83\x42" "6"))			// ルシディ6
		if (!SqlFormat(szClanTable, sizeof(szClanTable), "S6ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, "\x83\x8B\x83\x56\x83\x66\x83\x42" "7"))			// ルシディ7
		if (!SqlFormat(szClanTable, sizeof(szClanTable), "S7ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, "\x83\x8B\x83\x56\x83\x66\x83\x42" "8"))			// ルシディ8
		if (!SqlFormat(szClanTable, sizeof(szClanTable), "S8ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, "lcdmonitor"))
		if (!SqlFormat(szClanTable, sizeof(szClanTable), "S9ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, "Server1"))
		if (!SqlFormat(szClanTable, sizeof(szClanTable), "S1ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, "Server2"))
		if (!SqlFormat(szClanTable, sizeof(szClanTable), "S2ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, "Server3"))
		if (!SqlFormat(szClanTable, sizeof(szClanTable), "S3ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, "Server4"))
		if (!SqlFormat(szClanTable, sizeof(szClanTable), "S4ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, "Server5"))
		if (!SqlFormat(szClanTable, sizeof(szClanTable), "S5ClanMain"))
			bSqlOk = false;
	if (!strcmp(szServerName, "Billing"))
		if (!SqlFormat(szClanTable, sizeof(szClanTable), "S9ClanMain"))
			bSqlOk = false;

	CoInitialize(NULL);

	char szConnect[1024] = "";		// var_D5C
	char szQuery[1024] = "";		// var_55C: initial SELECT, then UPDATE
	char szSelect[1024] = "";		// var_115C
	char szLog[1024] = "";			// var_95C
	_variant_t vIDX;				// pvarg
	_variant_t vClanMoney;			// pvargDest
	// Phase 009 Step 3c: GameLogonID (a character name; World.exe cuts it at 31 bytes) is copied whole
	// into szHead[50] or the call fails through the step 1 query check below (bSqlOk = false: the entry
	// log line, then "ClanMoney [%s] %d", -1). szChName / szTail hold one more byte for the doubled
	// quote. The original overflowed szHead / szTail[32] from 32 bytes and szChName[50] from 50.
	char szChName[51] = "";			// Str (var_13C) (original 50)
	char szHead[50];				// String (var_15C) (original 32)
	char szTail[51];				// var_108 (original 32)
	char szQuote[4];				// SubStr (var_38)

	// Double the first ' in character name ("a'b" -> "a''b").
	// Result szChName is unused: SQL queries below use original GameLogonID.
	if (!SafeCopy(szHead, sizeof(szHead), GameLogonID))
		bSqlOk = false;
	else
	{
		strcpy(szChName, szHead);
		strcpy(szTail, szChName);
		strcpy(szQuote, "'");
		char *pQuote = strstr(szChName, szQuote);
		// UNCERTAIN: if not found pQuote = NULL, negative pointer diff skips it (as original).
		if (pQuote - szChName > 0)
		{
			strcpy(szTail, pQuote);
			// Phase 009 Step 3c: one bounded format instead of strcpy + two strcat (same text; it
			// always fits szChName[51]; it fails only on a 0x01 byte, which fails the step 1 query too).
			if (!SqlFormat(szChName, sizeof(szChName), "%s'%s", strtok(szHead, "'"), szTail))
				bSqlOk = false;
		}
	}

	DefaultLogPrintf("ClanMoney [%s] lpszClanMoney [%d] Gubun %d \r\n", lpszPID, lpszClanMoney, Gubun);
	sprintf(szConnect, DbConnFmt(g_szClanDBIP), g_szClanDBName, g_szClanDBIP);

	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_1C
	int bFound;						// ppv (var_20)

	// Original bug, preserved (D005): "FROM%s CL" / "UPDATE%s CL" missing space before %s (10012980, 10012F49,
	// 10012F63, 10012FA2, 10012FBC). Produces "FROMS1ClanMain CL", syntax error: step 1 enters catch, returns -1.
	// If server name does not match, szClanTable is empty -> "FROM CL".
	bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
		"SELECT IDX, ClanMoney FROM%s CL WHERE UserID='%s' AND ClanZang='%s'               ",
		szClanTable, SqlLit(lpszPID), SqlLit(GameLogonID)) && bSqlOk;
	// Same as the step 1 failure paths below: log, return -1 without CoUninitialize.
	if (!bSqlOk)
	{
		DefaultLogPrintf("ClanMoney [%s] %d\r\n", lpszPID, lpszClanMoney);
		return -1;
	}

	// Step 1: read IDX, ClanMoney.
	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (FAILED(hrConn) || FAILED(hrRs))
		{
			DefaultLogPrintf("ClanMoney [%s] %d\r\n", lpszPID, lpszClanMoney);
			return -1;
		}

		pConn->CursorLocation = adUseServer;	// original pushes 2
		pConn->CommandTimeout = 4;				// original pushes constant 4, does not use g_nCommandTimeout
		pConn->Open(szConnect, g_szClanDBID, g_szClanDBPWD, adConnectUnspecified);

		if (!pConn->State)
		{
			DefaultLogPrint("DB con Close \r\n");
			return -1;
		}

		pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
		if (pRs->RecordCount == 1)
		{
			vIDX = pRs->Fields->GetItem("IDX")->Value;
			vClanMoney = pRs->Fields->GetItem("ClanMoney")->Value;
			bFound = 1;
		}
		else
		{
			bFound = 0;
		}
	}
	catch (_com_error e)	// FuncInfo: catch by value, funclet 0x10013497
	{
		DefaultLogPrintf("%s's DB Error %s %s\r\n", lpszPID, (const char *)e.Description(), szQuery);
		return -1;
	}
	// D006: original catches CException* (MFC70), funclet 0x10013559. Original logs before calling
	// virtual slot 0 of e: omit that call.
	catch (std::bad_alloc &)
	{
		DefaultLogPrintf("lpszClanMoney [%s] -1111 %d\r\n", lpszPID, lpszClanMoney);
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

	int nMoney;		// edi
	int nIDX;		// esi
	if (bFound)
	{
		if (VT_HAS_VALUE(vClanMoney))
		{
			nMoney = (long)vClanMoney;
			(void)(long)vClanMoney;		// original calls operator long a second time, discards result
			nIDX = (long)vIDX;			// no NULL check (as original)
		}
		else
		{
			nMoney = 0;
			nIDX = 0;
		}
	}
	else
	{
		nIDX = 0;
		nMoney = 0;
	}

	if (lpszClanMoney == 0)
	{
		DefaultLogPrintf("RET ClanMoney [%s] %d\r\n", lpszPID, nMoney);
		return nMoney;
	}

	if (Gubun == 0)
		return nMoney;

	if (Gubun == 1)
	{
		if (!SqlFormat(szQuery, sizeof(szQuery), "UPDATE%s CL SET ClanMoney=ClanMoney-%d WHERE Userid='%s'                  ",
			szClanTable, lpszClanMoney, SqlLit(lpszPID)))
			bSqlOk = false;
		if (!SqlFormat(szSelect, sizeof(szSelect), "SELECT ClanMoney FROM%s CL WHERE UserID='%s'               ",
			szClanTable, SqlLit(lpszPID)))
			bSqlOk = false;
		if (!SqlFormat(szLog, sizeof(szLog),
			"insert into ClanMoneyLog (CIDX, UserID, ChName,ServerName, Operator, OperCode, ClanMoney) values(%d, '%s', '%s', '%s', 'GS', '01' , -%d )",
			nIDX, SqlLit(lpszPID), SqlLit(GameLogonID), SqlLit(szServerName), lpszClanMoney))
			bSqlOk = false;
	}
	else if (Gubun == 2)
	{
		if (!SqlFormat(szQuery, sizeof(szQuery), "UPDATE%s CL SET ClanMoney=ClanMoney+%d WHERE UserID='%s' AND DelActive=0 ",
			szClanTable, lpszClanMoney, SqlLit(lpszPID)))
			bSqlOk = false;
		if (!SqlFormat(szSelect, sizeof(szSelect), "SELECT ClanMoney FROM%s CL WHERE UserID='%s'               ",
			szClanTable, SqlLit(lpszPID)))
			bSqlOk = false;
		if (!SqlFormat(szLog, sizeof(szLog),
			"insert into ClanMoneyLog (CIDX, UserID, ChName,ServerName, Operator, OperCode, ClanMoney) values(%d, '%s', '%s', '%s', 'GS', '02' , %d )",
			nIDX, SqlLit(lpszPID), SqlLit(GameLogonID), SqlLit(szServerName), lpszClanMoney))
			bSqlOk = false;
	}
	// A rejected step 2 query: run none of them. Same result as the step 2 ADO failure path
	// (nothing changed, the step 1 balance is returned).
	if (!bSqlOk)
	{
		DefaultLogPrintf("RET2 ClanMoney [%s] %d\r\n", lpszPID, nMoney);
		CoUninitialize();
		return nMoney;
	}

	// Step 2: UPDATE, write ClanMoneyLog, re-read ClanMoney. bFound and vClanMoney reused from
	// step 1: on connection error / closed, old value remains intact (as original).
	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = 4;
			pConn->Open(szConnect, g_szClanDBID, g_szClanDBPWD, adConnectUnspecified);

			if (pConn->State)
			{
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				VariantInit(&vRecordsAffected);
				pConn->Execute(szLog, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);

				pRs->Open(szSelect, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vClanMoney = pRs->Fields->GetItem("ClanMoney")->Value;
					bFound = 1;
				}
				else
				{
					bFound = 0;
				}
			}
		}
	}
	catch (_com_error e)	// FuncInfo: catch by value, funclet 0x10013326
	{
		DefaultLogPrintf("%s's DB Error %s %s\r\n", lpszPID, (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s \r\n", szQuery);
	}
	// D006: original catches CException* (MFC70), funclet 0x1001338E. Omit virtual call on slot 0 of e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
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

	int nRet;
	if (bFound && VT_HAS_VALUE(vClanMoney))
		nRet = (long)vClanMoney;
	else
		nRet = 0;
	DefaultLogPrintf("RET2 ClanMoney [%s] %d\r\n", lpszPID, nRet);
	CoUninitialize();
	return nRet;
}

// ===========================================================================
// 0x100139B0, size 0x876
// Like WithSODRecordRanks, but writes to fixed table Sod2Db..SOD2RecBySandurr and does not send
// SNo to web (still reads @@identity, copies into buffer then discards). INSERT query has trailing space.
// LPFN_WithSODRecordRanks in DllServer.cpp loads this function. Always returns 0. lpszIP unused.
// ===========================================================================
DLLEXPORT int WithSOD2RecordRanks(char *lpszUserID, char *lpszCharName, int CharType, int point,
								  int KillCount, int GLevel, int TotalPoint, int TotalUser,
								  int SuccessUser, int PCRNo, char *lpszGPCode, char *lpszIP,
								  long servertime)
{
	CoInitialize(NULL);

	char szTable[50] = "";			// var_D4 (sprintf at 10013B6C)
	char szYear[10] = "";			// Buffer (var_48)
	char szYY[10] = "";				// Destination (var_3C)
	char szServerName[SERVER_NAME_LEN] = "";		// var_108 (GetServerName at 10013B7A-10013B81) (original 50; Phase 009 Step 3c: GetServerName contract)
	char szConnect[1024] = "";		// var_650
	char szQuery[2048] = "";		// var_1250
	char szIdentity[1024] = "";		// String (var_A50)
	char szBusinessName[100] = "";	// var_250
	char szBAddress1[100] = "";		// var_1EC
	char szSNo[20];					// var_A0 (uninitialized, differs from SODRecord version)
	int bFound = 0;					// var_30
	_variant_t vSNo;				// pvarg

	time_t tNow = 0;
	time(&tNow);
	struct tm *pTm = localtime(&tNow);
	int nYear = pTm->tm_year + 1900;
	int nMonth = pTm->tm_mon + 1;
	int nDay = pTm->tm_mday;
	int nHour = pTm->tm_hour;
	int nMin = pTm->tm_min;
	int nSec = pTm->tm_sec;
	bool bSqlOk = true;				// 009 (D026): false when a SQL piece is rejected or does not fit
	if (!SqlFormat(szYear, sizeof(szYear), "%04d", nYear))
		bSqlOk = false;
	strncpy(szYY, &szYear[2], 2);
	char szRegistDay[128] = "";		// var_188
	szYY[2] = 0;
	if (!SqlFormat(szRegistDay, sizeof(szRegistDay), "%02d-%02d-%04d %02d:%02d:%02d", nMonth, nDay, nYear, nHour, nMin, nSec))
		bSqlOk = false;
	// Fixed table name; original still pushes szYY, nMonth (redundant).
	if (!SqlFormat(szTable, sizeof(szTable), "SOD2RecBySandurr", szYY, nMonth))
		bSqlOk = false;
	GetServerName(szServerName);
	sprintf(szConnect, DbConnFmt(g_szSODIP), g_szSODDBName, g_szSODIP);

	// Like WithSODRecordRanks: x87 in original, double here, confirmed same result (005-04).
	// Cast via __int64 to preserve low 32 bits like __ftol2 (fixed in 006-02, see WithSODRecordRanks).
	int nContribute;
	if (SuccessUser == 0)
	{
		nContribute = 100;
	}
	else
	{
		int nAvg = TotalPoint / SuccessUser;
		nContribute = (int)(__int64)(((double)(point - nAvg) / nAvg + 1.0) * 100.0);
	}

	bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
		"INSERT INTO %s (UserID, CharName, CharType, Point, KillCount, GLevel, TotalPoint, TotalUser, SuccessUser, ServerName, PCRNo, GPCode, Contribute, RegistDay, BusinessName, BAddress1, PMNo, ServerTime)  VALUES ('%s', '%s', %d, %d, %d, %d, %d, %d, %d, '%s', %d, '%s', %d, '%s', '%s','%s',%d, %d) ",
		szTable, SqlLit(lpszUserID), SqlLit(lpszCharName), CharType, point, KillCount, GLevel, TotalPoint,
		TotalUser, SuccessUser, SqlLit(szServerName), PCRNo, SqlLit(lpszGPCode), nContribute, SqlLit(szRegistDay),
		SqlLit(szBusinessName), SqlLit(szBAddress1), 0, servertime) && bSqlOk;
	if (!SqlFormat(szIdentity, sizeof(szIdentity), "select @@identity as SNo "))
		bSqlOk = false;
	// Same as the ADO failure path below: log, CoUninitialize, return 0.
	if (!bSqlOk)
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		CoUninitialize();
		return 0;
	}

	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_1C

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szSODID, g_szSODPWD, adConnectUnspecified);

			if (pConn->State)
			{
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);

				pRs->Open(szIdentity, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vSNo = pRs->Fields->GetItem("SNo")->Value;
					bFound = 1;
				}
			}
		}
	}
	catch (_com_error e)	// FuncInfo: catch by value
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
	}
	// D006: original catches CException* (MFC70), funclet 0x10014180. Omit virtual call on slot 0 of e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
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

	if (VT_HAS_VALUE(vSNo) && bFound)
	{
		_bstr_t bstrSNo = vSNo;
		// copy then discard, not sent to web. Phase 009 Step 3c: an int identity always fits szSNo[20]; a value
		// that did not would leave szSNo "" (discarded either way).
		if (!SafeCopy(szSNo, sizeof(szSNo), (const char *)bstrSNo))
			szSNo[0] = '\0';
	}

	CoUninitialize();
	return 0;
}

// ===========================================================================
// 0x10014450, size 0x414
// Insert a row into PCRoomLog..PCUseTimeLog<YY><MM>. Returns 1 if Execute ran, else 0.
// Does not call CoInitialize.
// ===========================================================================
DLLEXPORT int PCUseTimeLog(int nRNo, char *lpszUserID, char *lpszIP, char *lpszServerName,
						   char *lpszGPCode, int nUsePeriod, char *lpszSNo)
{
	_ConnectionPtr pConn = NULL;	// var_18

	char szConnect[1024] = "";		// String (var_690)
	char szQuery[512] = "";			// var_290
	char szYY[10] = "";				// Destination (var_2C)
	char szTable[40] = "";			// var_80
	int bDone = 0;					// var_20
	char szYear[10] = "";			// Buffer (var_38)

	time_t tNow;
	time(&tNow);
	struct tm *pTm = localtime(&tNow);
	int nMonth = pTm->tm_mon + 1;
	bool bSqlOk = true;				// 009 (D026): false when a SQL piece is rejected or does not fit
	if (!SqlFormat(szYear, sizeof(szYear), "%04d", pTm->tm_year + 1900))
		bSqlOk = false;
	strncpy(szYY, &szYear[2], 2);
	szYY[2] = 0;
	if (!SqlFormat(szTable, sizeof(szTable), "PCUseTimeLog%s%02d", szYY, nMonth))
		bSqlOk = false;
	sprintf(szConnect, DbConnFmt(g_szPCLogIP), g_szPCLogDBName, g_szPCLogIP);
	bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
		"insert into %s(RNo, UserID,GPCode, ServerName, UsePeriod, IP, SNo ) values(%d, '%s','%s','%s', %d, '%s', '%s')",
		szTable, nRNo, SqlLit(lpszUserID), SqlLit(lpszGPCode), SqlLit(lpszServerName), nUsePeriod, SqlLit(lpszIP), SqlLit(lpszSNo)) && bSqlOk;
	// Same as the ADO failure path below (pConn not created yet): log the (empty) query, return 0.
	if (!bSqlOk)
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		return 0;
	}

	try
	{
		HRESULT hr = pConn.CreateInstance(__uuidof(Connection));
		if (SUCCEEDED(hr))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCLogID, g_szPCLogPWD, adConnectUnspecified);

			if (pConn->State)
			{
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				bDone = 1;
			}
			else
			{
				BillingDBErrorPrintf("%s\r\n", szQuery);
			}
		}
		else
		{
			BillingDBErrorPrintf("%s\r\n", szQuery);
		}
	}
	catch (_com_error e)	// FuncInfo: catch by value
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
	}
	// D006: original catches CException* (MFC70), funclet 0x10014795. Omit virtual call on slot 0 of e.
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
	return bDone;
}

// ===========================================================================
// 0x10014980, size 0x674
// Query PCRoom..PCHelp with RNo = nRNo and PCode = 0. Returns RNo if exactly one row and non-NULL,
// else 0 (including ADO error). Does not call CoInitialize.
// ===========================================================================
DLLEXPORT int PCHelpSearch(int nRNo)
{
	_ConnectionPtr pConn = NULL;	// var_1C
	_RecordsetPtr pRs = NULL;		// var_20

	char szConnect[1024] = "";		// Buffer (var_47C)
	char szQuery[2096] = "";		// String (var_CAC)
	_variant_t vRNo;				// pvarg
	_variant_t vUnused;				// var_6C: initialized, unused

	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	// Same result as the ADO failure path below (RNo never read): return 0.
	if (!SqlFormat(szQuery, sizeof(szQuery), "SELECT RNo FROM PCHelp where RNo =%d AND PCode=0 ", nRNo))
		return 0;

	try
	{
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
					vRNo = pRs->Fields->GetItem("RNo")->Value;
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
		else
		{
			// Print condition inverted relative to log message (prints on creation success), kept as original.
			DefaultLogPrint("DB open Error \r\n");
			if (hrConn >= 0)
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (hrRs >= 0)
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// FuncInfo: catch by value
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%d|%s\r\n", nRNo, szQuery);
	}
	// D006: original catches CException* (MFC70), funclet 0x10014F5C. Omit virtual call on slot 0 of e.
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%d|%s\r\n", nRNo, szQuery);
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

	int nRet;
	if (VT_HAS_VALUE(vRNo))
		nRet = (long)vRNo;
	else
		nRet = 0;
	return nRet;
}
