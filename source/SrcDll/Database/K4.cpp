// K4.cpp - K4 part (005-03): PCSearchIPTime .. LogITEMTradeRecord
// Reconstructed from server/Database.dll (VC7) per re/dump/Database/funcs, 2026-12-11.
// Faithful reconstruction: preserves original behavior, including bugs. Fixes are left for a later step.
// 0x1001F680 (QueryCreditPayRegist) is in the middle of the range but was reconstructed in Utils.cpp.
// 009 Step 2: QueryCreditPayRegist had no caller and was deleted.
#define _WINSOCK_DEPRECATED_NO_WARNINGS		// inet_ntoa
#include "DatabaseDll.h"
#include <winsock2.h>
#include <wininet.h>
#include <memory>							// std::addressof: _com_ptr_t has its own operator&
#include "../../Shared/SqlSafe.h"


// Original checks "has value" with two comparisons: vt != VT_NULL then vt != VT_EMPTY.
#define VT_HAS_VALUE(v)		((v).vt != VT_NULL && (v).vt != VT_EMPTY)

// Japanese server names (Shift-JIS) for selecting log tables. Compiled with /utf-8 so written as \x.
#define K4_SJIS_LUCIDY		"\x83\x8B\x83\x56\x83\x66\x83\x42"				// ルシディ
#define K4_SJIS_SOPETIO		"\x83\x5C\x83\x79\x83\x65\x83\x42\x83\x49"		// ソペティオ
#define K4_SJIS_AWEL		"\x83\x41\x83\x45\x83\x46\x83\x8B"				// アウェル
#define K4_SJIS_LUCIDY4		K4_SJIS_LUCIDY "4"								// ルシディ4
#define K4_SJIS_LUCIDY5		K4_SJIS_LUCIDY "5"
#define K4_SJIS_LUCIDY6		K4_SJIS_LUCIDY "6"
#define K4_SJIS_LUCIDY7		K4_SJIS_LUCIDY "7"
#define K4_SJIS_LUCIDY8		K4_SJIS_LUCIDY "8"

// ===========================================================================
// 0x1001CA40, size 0x66B
// UsePeriod of PC bang by IP (RegIPAddress table, Active = '1').
// Returns: UsePeriod if row exists and column is non-NULL; -1 otherwise;
//          0 on ADO error (catch block returns 0, skipping connection close).
// ===========================================================================
DLLEXPORT int PCSearchIPTime(char *lpszIP)
{
	_ConnectionPtr pConn = NULL;	// var_1C
	_RecordsetPtr pRs = NULL;		// var_20
	char szConnect[1024] = "";		// Buffer
	_variant_t vUsePeriod;			// pvarg

	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	char szQuery[2048] = "";		// String
	// 009 (D026): bounded and escaped; on failure return 0 like the ADO error path.
	if (!SqlFormat(szQuery, sizeof(szQuery),
		" SELECT UsePeriod FROM RegIPAddress  WHERE (RNo IN  (SELECT   RNo  FROM  IPList  WHERE IP = '%s' )) AND Active ='1' ",
		SqlLit(lpszIP)))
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
					vUsePeriod = pRs->Fields->GetItem("UsePeriod")->Value;
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
		else
		{
			DefaultLogPrint("DB open Error \r\n");
			// Original logs hrCon / hrRs line when that step SUCCEEDS (inverted condition), preserved.
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// FuncInfo: caught by value, funclet 0x1001CFE3
	{
		DefaultLogPrintf("PCSearchIPTime DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		return 0;
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x1001D02F. Original calls virtual
	// slot 0 of e and discards result: call omitted.
	catch (std::bad_alloc &)
	{
		DefaultLogPrintf("PCSearchIPTime DB Error CException %s\r\n", szQuery);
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

	int nRet;
	if (VT_HAS_VALUE(vUsePeriod))
		nRet = (long)vUsePeriod;
	else
		nRet = -1;
	return nRet;
}

// ===========================================================================
// 0x1001D250, size 0x66B
// Like PCSearchIPTime but looks up by RNo. Error log string still says "PCSearchIPTime"
// (copied from the function above in the original, preserved).
// ===========================================================================
DLLEXPORT int PCSearchRNoTime(int nRNo)
{
	_ConnectionPtr pConn = NULL;	// var_1C
	_RecordsetPtr pRs = NULL;		// var_20
	char szConnect[1024] = "";
	_variant_t vUsePeriod;

	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	char szQuery[256] = "";
	// 009 (D026): bounded; on failure return 0 like the ADO error path.
	if (!SqlFormat(szQuery, sizeof(szQuery), " SELECT UsePeriod FROM RegIPAddress WHERE RNo=%d AND Active ='1' ", nRNo))
		return 0;

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);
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
			DefaultLogPrint("DB open Error \r\n");
			// Original bug, preserved (D005): logs hrCon / hrRs Error when HRESULT succeeds (cmp; jl at 1001D674/1001D685).
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// funclet 0x1001D7F3
	{
		DefaultLogPrintf("PCSearchIPTime DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		return 0;
	}
	catch (std::bad_alloc &)	// D006: original catch (CException *e), funclet 0x1001D83F
	{
		DefaultLogPrintf("PCSearchIPTime DB Error CException %s\r\n", szQuery);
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

	int nRet;
	if (VT_HAS_VALUE(vUsePeriod))
		nRet = (long)vUsePeriod;
	else
		nRet = -1;
	return nRet;
}

// ===========================================================================
// 0x1001DA60, size 0x7A2
// Active machine count of PC bang (PCUseCount.PCount by RNo).
// Returns: PCount if exactly 1 row and column is non-NULL; otherwise 0 (including on ADO error:
// catch block logs then falls through to connection close).
// GameUser table name, copy of lpszServerName, and atoi(lpszFlag) are computed then unused.
// ===========================================================================
DLLEXPORT int PCUseCountSearch(int nRNo, char *lpszUserID, char *lpszGameLogonID, char *lpszIP,
							   char *lpszServerName, char *lpszGPCode, int nUsePeriod, char *lpszFlag)
{
	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_1C
	char szConnect[1024] = "";		// Buffer
	char szQuery[2096] = "";		// var_8DC (original zeroes 0x830 bytes)
	char szTable[50] = "";			// var_AC
	_variant_t vRNo;				// pvarg (read but unused)
	_variant_t vPCount;				// pvargDest
	char szServerName[512];			// var_EDC (uninitialized)

	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	// Phase 009 Step 3c: bounded (the copy is unused); a server name of 512+ characters (or NULL)
	// returns 0 like the ADO error path, before any DB work. The original overflowed the stack.
	if (!SafeCopy(szServerName, sizeof(szServerName), lpszServerName))
		return 0;
	GetGameUserTable(lpszUserID, szTable);
	(void)atoi(lpszFlag);			// original calls and discards result
	// 009 (D026): bounded; on failure return 0 like the ADO error path.
	if (!SqlFormat(szQuery, sizeof(szQuery), "SELECT RNo, PCount FROM PCUseCount  where RNo =%d ", nRNo))
		return 0;

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vRNo = pRs->Fields->GetItem("RNo")->Value;
					vPCount = pRs->Fields->GetItem("PCount")->Value;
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
			// Original bug, preserved (D005): logs hrCon / hrRs Error when HRESULT succeeds (cmp; jl at 1001E0DD/1001E0EE).
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// funclet 0x1001E100
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, lpszFlag, szQuery);
	}
	catch (std::bad_alloc &)	// D006: original catch (CException *e), funclet 0x1001E166
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, lpszFlag, szQuery);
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
	if (VT_HAS_VALUE(vPCount))
		nRet = (long)vPCount;
	else
		nRet = 0;
	return nRet;
}

// ===========================================================================
// 0x1001E400, size 0x4FD
// Insert PCUseCount row (RNo, PCount = 1).
// Returns: always 0 (original returns (long) of an unassigned _variant_t).
// Recordset is created (and must succeed) but unused and not closed.
// ===========================================================================
DLLEXPORT int PCUseCountInsert(int nRNo, char *lpszUserID, char *lpszGameLogonID, char *lpszIP,
							   char *lpszServerName, char *lpszGPCode, int nUsePeriod, char *lpszFlag)
{
	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_1C
	char szConnect[1024] = "";		// Buffer
	char szQuery[2096] = "";		// var_CCC
	char szTable[50] = "";			// var_9C
	_variant_t vUnused;				// pvarg
	_variant_t vRet;				// pvarSrc (unassigned)
	char szServerName[512];			// var_ECC

	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	// Phase 009 Step 3c: bounded (the copy is unused); a server name of 512+ characters (or NULL)
	// returns 0 (this export always returns 0), before any DB work. The original overflowed the stack.
	if (!SafeCopy(szServerName, sizeof(szServerName), lpszServerName))
		return 0;
	GetGameUserTable(lpszUserID, szTable);
	(void)atoi(lpszFlag);
	// 009 (D026): bounded; on failure return 0 (this export always returns 0).
	if (!SqlFormat(szQuery, sizeof(szQuery), "INSERT INTO PCUseCount (RNo, PCount)   values(%d, 1) ", nRNo))
		return 0;

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
		else
		{
			DefaultLogPrint("DB open Error \r\n");
			// Original bug, preserved (D005): logs hrCon / hrRs Error when HRESULT succeeds (cmp; jl at 1001E736/1001E747).
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// funclet 0x1001E761
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, lpszFlag, szQuery);
	}
	catch (std::bad_alloc &)	// D006: original catch (CException *e), funclet 0x1001E7C7
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, lpszFlag, szQuery);
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	int nRet;
	if (VT_HAS_VALUE(vRet))
		nRet = (long)vRet;
	else
		nRet = 0;
	return nRet;
}

// ===========================================================================
// 0x1001EA40, size 0x51C
// Increment (lpszFlag "1") or decrement ("2") PCUseCount.PCount by RNo.
// lpszFlag other than 1, 2: SQL left empty yet still Executed (ADO error, catch logs), as in original.
// Returns: always 0 (like PCUseCountInsert).
// ===========================================================================
DLLEXPORT int PCUseCountUpdate(int nRNo, char *lpszUserID, char *lpszGameLogonID, char *lpszIP,
							   char *lpszServerName, char *lpszGPCode, int nUsePeriod, char *lpszFlag)
{
	_ConnectionPtr pConn = NULL;	// var_18
	_RecordsetPtr pRs = NULL;		// var_1C
	char szConnect[1024] = "";
	char szQuery[2096] = "";
	char szTable[50] = "";
	_variant_t vUnused;
	_variant_t vRet;				// unassigned
	char szServerName[512];

	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	// Phase 009 Step 3c: bounded (the copy is unused); a server name of 512+ characters (or NULL)
	// returns 0 (this export always returns 0), before any DB work. The original overflowed the stack.
	if (!SafeCopy(szServerName, sizeof(szServerName), lpszServerName))
		return 0;
	GetGameUserTable(lpszUserID, szTable);
	int nFlag = atoi(lpszFlag);
	// 009 (D026): bounded; on failure return 0 (this export always returns 0). Another lpszFlag still
	// executes the empty query, as before.
	if (nFlag == 1)
	{
		if (!SqlFormat(szQuery, sizeof(szQuery), "UPDATE PCUseCount set PCount = PCount + 1  where RNo =%d ", nRNo))
			return 0;
	}
	else if (nFlag == 2)
	{
		if (!SqlFormat(szQuery, sizeof(szQuery), "UPDATE PCUseCount set PCount = PCount - 1  where RNo =%d ", nRNo))
			return 0;
	}

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
		else
		{
			DefaultLogPrint("DB open Error \r\n");
			// Original bug, preserved (D005): logs hrCon / hrRs Error when HRESULT succeeds (cmp; jl at 1001ED95/1001EDA6).
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, lpszFlag, szQuery);
	}
	catch (std::bad_alloc &)	// D006: original catch (CException *e)
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszUserID, lpszFlag, szQuery);
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}

	int nRet;
	if (VT_HAS_VALUE(vRet))
		nRet = (long)vRet;
	else
		nRet = 0;
	return nRet;
}

// ===========================================================================
// 0x1001F0B0, size 0x49A
// Insert one row into PCUseCountLog<YY><MM> (PCRoom DB). nFlag 1: RegistDay column,
// 2: DisuseDay column (= getdate()); other: SQL left empty yet still Executed, as in original.
// Returns: 1 if Execute finished, 0 otherwise.
// ===========================================================================
DLLEXPORT int PCUseCountLog(int nRNo, char *lpszUserID, char *lpszGameLogonID, char *lpszIP,
							char *lpszServerName, char *lpszGPCode, int nUsePeriod, int nFlag)
{
	_ConnectionPtr pConn = NULL;	// var_18
	char szConnect[1024] = "";		// String
	char szQuery[2096] = "";		// var_8C0
	char szTable[40] = "";			// var_80
	char szYear[10] = "";			// Buffer
	char szYY[10] = "";				// Destination
	int nRet = 0;					// var_20
	char szServerName[512];			// var_EC0 (uninitialized)
	time_t tNow;

	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	int nMonth = ptm->tm_mon + 1;
	// 009 (D026): the table name is built only from date numbers; bounded, on failure return 0.
	if (!SqlFormat(szYear, sizeof(szYear), "%04d", ptm->tm_year + 1900))
		return 0;
	strncpy(szYY, szYear + 2, 2);
	szYY[2] = 0;
	if (!SqlFormat(szTable, sizeof(szTable), "PCUseCountLog%s%02d", szYY, nMonth))
		return 0;
	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	// Phase 009 Step 3c: bounded (the copy is unused); a server name of 512+ characters (or NULL)
	// returns 0 (nothing executed), before any DB work. The original overflowed the stack.
	if (!SafeCopy(szServerName, sizeof(szServerName), lpszServerName))
		return 0;

	try
	{
		if (FAILED(pConn.CreateInstance(__uuidof(Connection))))
		{
			// Original string has "??" where Korean text was lost on save (literal 0x3F bytes).
			DefaultLogPrintf("DB ?? ??E%s %d \r\n", lpszUserID, nUsePeriod);
		}
		else
		{
			pConn->CursorLocation = adUseServer;
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				// 009 (D026): a failed SqlFormat skips Execute; nRet stays 0 and the cleanup below runs.
				// Another nFlag still executes the empty query, as before.
				bool bSqlOk = true;
				if (nFlag == 1)
					bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
						"insert into %s(RNo, UserID, GameLogonID,GPCode, ServerName, UsePeriod, IP ,RegistDay) values(%d, '%s','%s','%s','%s', %d, '%s', getdate())",
						szTable, nRNo, SqlLit(lpszUserID), SqlLit(lpszGameLogonID), SqlLit(lpszGPCode), SqlLit(lpszServerName), nUsePeriod, SqlLit(lpszIP));
				else if (nFlag == 2)
					bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
						"insert into %s(RNo, UserID, GameLogonID,GPCode, ServerName, UsePeriod, IP, DisuseDay ) values(%d, '%s','%s','%s','%s', %d, '%s', getdate())",
						szTable, nRNo, SqlLit(lpszUserID), SqlLit(lpszGameLogonID), SqlLit(lpszGPCode), SqlLit(lpszServerName), nUsePeriod, SqlLit(lpszIP));
				if (bSqlOk)
				{
					VARIANT vRecordsAffected;
					VariantInit(&vRecordsAffected);
					pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
					VariantClear(&vRecordsAffected);
					nRet = 1;
				}
			}
		}
	}
	catch (_com_error e)	// funclet 0x1001F407
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%d|%s \r\n", lpszUserID, nFlag, szQuery);
	}
	catch (std::bad_alloc &)	// D006: original catch (CException *e), funclet 0x1001F473
	{
		BillingDBErrorPrintf("%s|%d|%s \r\n", lpszUserID, nFlag, szQuery);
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
// 0x1001FB80, size 0x40B
// Write inuse and ServerName into <c>GameUser (AccountDB).
// Returns: 1 if Execute finished, 0 otherwise. lpszCID is unused.
// ===========================================================================
DLLEXPORT int SetGameUser(char *lpszPID, char *lpszCID, char *ServerName, char *pFlag)
{
	_ConnectionPtr pConn = NULL;	// var_18
	int nRet = 0;					// var_1C
	char szConnect[1024] = "";		// Buffer
	char szQuery[2096] = "";		// String
	char szServerName[512] = "";	// var_27C
	char szTable[50] = "";			// var_7C

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	// 009 (D026): bounded copy of a piece of the query; on failure return 0 (nothing opened yet).
	if (!SafeCopy(szServerName, sizeof(szServerName), ServerName))
		return 0;
	GetGameUserTable(lpszPID, szTable);

	try
	{
		if (FAILED(pConn.CreateInstance(__uuidof(Connection))))
		{
			DefaultLogPrintf("DB ?? ??E%s\r\n", lpszPID);	// "??" are literal 0x3F bytes in original
		}
		else
		{
			pConn->CursorLocation = adUseServer;
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			// 009 (D026): a failed SqlFormat skips Execute; nRet stays 0 and the cleanup below runs.
			if (pConn->State
				&& SqlFormat(szQuery, sizeof(szQuery), "update %s set inuse = '%s', ServerName = '%s' where userid = '%s'",
					szTable, SqlLit(pFlag), SqlLit(szServerName), SqlLit(lpszPID)))
			{
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1001FE4E
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszPID, pFlag, szQuery);
	}
	catch (std::bad_alloc &)	// D006: original catch (CException *e), funclet 0x1001FEB4
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszPID, pFlag, szQuery);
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
// 0x100200A0, size 0x4AC
// Like SetGameUser, also writes StartDay / EditDay (time tTime, format "MM-DD-YYYY hh:mm:ss")
// and RNo if nRNo > 0.
// Original passed szServerName for BOTH ServerName and StartDay (StartDay did not receive the time).
// Phase 009 Step 4 (009-S4-7): fixed, StartDay gets the time.
// Returns: 1 if Execute finished, 0 otherwise.
// ===========================================================================
DLLEXPORT int SetGameUser2(char *lpszPID, char *lpszServerName, char *pFlag, int nRNo, time_t tTime)
{
	_ConnectionPtr pConn = NULL;	// var_18
	char szConnect[1024] = "";		// Buffer
	int nRet = 0;					// var_1C
	char szQuery[2096] = "";		// String
	char szServerName[512] = "";	// var_278
	char szTable[50] = "";			// var_78

	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	// 009 (D026): every piece bounded, every quoted value escaped; on failure return 0 (nothing opened yet).
	if (!SafeCopy(szServerName, sizeof(szServerName), lpszServerName))
		return 0;
	struct tm *ptm = localtime(&tTime);
	char szTime[512] = "";			// var_478
	if (!SqlFormat(szTime, sizeof(szTime), "%02d-%02d-%04d %02d:%02d:%02d", ptm->tm_mon + 1, ptm->tm_mday, ptm->tm_year + 1900,
		ptm->tm_hour, ptm->tm_min, ptm->tm_sec))
		return 0;
	GetGameUserTable(lpszPID, szTable);
	bool bSqlOk;
	// Phase 009 Step 4 (009-S4-7): StartDay takes szTime, as EditDay does (and as SetStartDayTime2 writes the
	// same time to both); the original passed szServerName for StartDay.
	if (nRNo > 0)
		bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
			"update %s set inuse = '%s', ServerName = '%s', StartDay = '%s', EditDay = '%s', RNo=%d where userid = '%s'",
			szTable, SqlLit(pFlag), SqlLit(szServerName), SqlLit(szTime), SqlLit(szTime), nRNo, SqlLit(lpszPID));
	else
		bSqlOk = SqlFormat(szQuery, sizeof(szQuery),
			"update %s set inuse = '%s', ServerName = '%s', StartDay = '%s', EditDay = '%s' where userid = '%s'",
			szTable, SqlLit(pFlag), SqlLit(szServerName), SqlLit(szTime), SqlLit(szTime), SqlLit(lpszPID));
	if (!bSqlOk)
		return 0;

	try
	{
		if (FAILED(pConn.CreateInstance(__uuidof(Connection))))
		{
			DefaultLogPrintf("DB SetGameuser2 Error [%s]\r\n", lpszPID);
		}
		else
		{
			pConn->CursorLocation = adUseServer;
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nRet = 1;
			}
		}
	}
	catch (_com_error e)
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszPID, pFlag, szQuery);
	}
	catch (std::bad_alloc &)	// D006: original catch (CException *e)
	{
		BillingDBErrorPrintf("%s|%s|%s\r\n", lpszPID, pFlag, szQuery);
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return nRet;
}

// ---------------------------------------------------------------------------
// Read one line from hRequest like MFC70 CInternetFile::ReadString(LPTSTR, UINT):
// 4096-byte buffer, strips '\r', keeps '\n', stops after '\n' or at nMax - 1 chars.
// Returns 1 if data read, 0 on EOF; *pbError = TRUE if InternetReadFile fails (MFC throws
// CInternetException there).
// UNCERTAIN: written from knowledge of MFC source, not verified against MFC70.dll.
// ---------------------------------------------------------------------------
struct K4InetLineReader
{
	HINTERNET hFile;
	BYTE      buf[4096];
	DWORD     nBytes;
	DWORD     nPos;
};

static int K4ReadInetLine(K4InetLineReader *r, char *pstr, UINT nMax, BOOL *pbError)
{
	char *pTarget = pstr;
	*pbError = FALSE;
	while (--nMax)
	{
		if (r->nPos >= r->nBytes)
		{
			DWORD dwRead = 0;
			if (!InternetReadFile(r->hFile, r->buf, sizeof(r->buf), &dwRead))
			{
				*pbError = TRUE;
				return 0;
			}
			r->nBytes = dwRead;
			r->nPos = 0;
			if (dwRead == 0)
			{
				*pTarget = '\0';
				return pTarget != pstr;
			}
		}
		char ch = (char)r->buf[r->nPos++];
		if (ch != '\r')
			*pTarget++ = ch;
		if (ch == '\n')
			break;
	}
	*pTarget = '\0';
	return 1;
}

// Format error message like CInternetException::GetErrorMessage: looks up wininet.dll message table,
// falling back to system table.
// UNCERTAIN: omits ERROR_INTERNET_EXTENDED_ERROR branch (MFC appends InternetGetLastResponseInfo).
static void K4InetErrorMessage(DWORD dwError, char *pszOut, UINT nMax)
{
	pszOut[0] = '\0';
	DWORD n = 0;
	HMODULE hWinInet = GetModuleHandleA("wininet.dll");
	if (hWinInet != NULL)
		n = FormatMessageA(FORMAT_MESSAGE_FROM_HMODULE | FORMAT_MESSAGE_IGNORE_INSERTS, hWinInet,
			dwError, MAKELANGID(LANG_NEUTRAL, SUBLANG_DEFAULT), pszOut, nMax, NULL);
	if (n == 0)
		n = FormatMessageA(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, NULL,
			dwError, MAKELANGID(LANG_NEUTRAL, SUBLANG_DEFAULT), pszOut, nMax, NULL);
	if (n == 0)
		pszOut[0] = '\0';
}

// ===========================================================================
// 0x10020680, size 0x2D1
// Send GET to CI server's testuser.asp, log status code and each response line
// to default log. Returns 0, or 2 on network error.
// Original uses MFC WinInet classes (same 11 MFC70 ordinals as SODRecord_Web):
//   CInternetSession (subclass, ctor 0x10004800) session("CI App", ...);    // 596 = destructor
//   try {
//     CString strServer, strObject; INTERNET_PORT nPort = 80; CString strURL;  // 982 = AfxGetStringManager
//     strURL.Format(...);                                                   // thunk 0x10002820
//     AfxParseURL(strURL, dwServiceType, strServer, strObject, nPort);      // 1042
//     pServer = session.GetHttpConnection(strServer, nPort, NULL, NULL);    // 2617
//     pFile = pServer->OpenRequest(HTTP_VERB_GET, strObject, NULL, 1, NULL, NULL, 0x20200000); // 4888
//     pFile->AddRequestHeaders(szHeaders, HTTP_ADDREQ_FLAG_ADD_IF_NEW, -1); // 885
//     pFile->SendRequest(NULL, 0, NULL, 0);                                 // 5417
//     pFile->QueryInfoStatusCode(dwRet);                                    // 5059
//     DefaultLogPrintf("Status Code is %d \r\n", dwRet);
//     CString strLen; pFile->QueryInfo(HTTP_QUERY_CONTENT_LENGTH, strLen);  // 5056
//     while (pFile->ReadString(sz, 1023)) DefaultLogPrintf("%s \r\n", sz);  // vtbl+0x64
//     pFile->Close(); pServer->Close();                                     // vtbl+0x54, +0x14
//   } catch (CInternetException *e) {                                       // not part of D006
//     e->GetErrorMessage(szErr, 1024); DefaultLogPrintf(" %s %s \r\n", userid, szErr);
//     nResult = 2; e->Delete();                                             // 1767
//   }
//   delete pFile; delete pServer; session.Close();                          // 1310
// Reconstruction calls WinInet API directly (like SODRecord_Web); MFC functions throw CInternetException
// when an API returns an error -> jump to error block at those points here.
// UNCERTAIN: if InternetOpen fails, original throws out of session ctor (called at 100206CE,
// before setting try state at 100206DC), unwinding out of function; here returns 2 (no log).
// MFC OpenRequest uses "HTTP/1.0" when pstrVersion is NULL.
// UNCERTAIN: if QueryInfoStatusCode fails, original prints garbage (uninitialized var_38,
// 100207AC-100207BA); here prints 0.
// UNCERTAIN: MFC70 internals cannot be verified from Database.dll.
// ===========================================================================
DLLEXPORT int SetCIInfo(char *lpszUserID)
{
	char szHeaders[] = "Accept: text/*\r\nUser-Agent: SQL\r\n";
	int  nResult = 0;

	HINTERNET hSession = InternetOpenA("CI App", INTERNET_OPEN_TYPE_PRECONFIG, NULL, NULL, 0);
	if (hSession == NULL)
		return 2;

	HINTERNET hConnect = NULL;
	HINTERNET hRequest = NULL;
	DWORD dwError = 0;
	BOOL bError = FALSE;
	do
	{
		CString strURL;
		strURL.Format("http://211.192.180.119/testuser.asp?userid=%s", lpszUserID);

		// AfxParseURL
		char szServer[INTERNET_MAX_HOST_NAME_LENGTH] = { 0 };
		char szObject[INTERNET_MAX_URL_LENGTH]       = { 0 };
		char szExtra[INTERNET_MAX_URL_LENGTH]        = { 0 };
		URL_COMPONENTSA uc;
		memset(&uc, 0, sizeof(uc));
		uc.dwStructSize      = sizeof(uc);
		uc.lpszHostName      = szServer;
		uc.dwHostNameLength  = sizeof(szServer);
		uc.lpszUrlPath       = szObject;
		uc.dwUrlPathLength   = sizeof(szObject);
		uc.lpszExtraInfo     = szExtra;
		uc.dwExtraInfoLength = sizeof(szExtra);
		uc.nPort             = INTERNET_DEFAULT_HTTP_PORT;		// var_30 = 80
		InternetCrackUrlA(strURL, 0, 0, &uc);
		CString strObject = szObject;
		strObject += szExtra;			// AfxParseURL merges ?userid=... into strObject

		hConnect = InternetConnectA(hSession, szServer, uc.nPort, NULL, NULL,
									INTERNET_SERVICE_HTTP, 0, 1);
		if (hConnect == NULL) { dwError = GetLastError(); bError = TRUE; break; }

		hRequest = HttpOpenRequestA(hConnect, "GET", strObject, "HTTP/1.0", NULL, NULL,
									0x20200000, 1);
		if (hRequest == NULL) { dwError = GetLastError(); bError = TRUE; break; }

		// MFC AddRequestHeaders returns BOOL, does not throw: discard result as in original.
		HttpAddRequestHeadersA(hRequest, szHeaders, (DWORD)-1, HTTP_ADDREQ_FLAG_ADD_IF_NEW);

		if (!HttpSendRequestA(hRequest, NULL, 0, NULL, 0)) { dwError = GetLastError(); bError = TRUE; break; }

		DWORD dwStatus = 0;
		DWORD dwLen    = sizeof(dwStatus);
		HttpQueryInfoA(hRequest, HTTP_QUERY_STATUS_CODE | HTTP_QUERY_FLAG_NUMBER, &dwStatus, &dwLen, NULL);
		DefaultLogPrintf("Status Code is %d \r\n", dwStatus);

		char  szContentLen[64] = { 0 };
		DWORD dwBuf = sizeof(szContentLen);
		HttpQueryInfoA(hRequest, HTTP_QUERY_CONTENT_LENGTH, szContentLen, &dwBuf, NULL);

		K4InetLineReader reader;			// like CHttpFile 4 KB read buffer
		reader.hFile  = hRequest;
		reader.nBytes = 0;
		reader.nPos   = 0;
		char szLine[1024];					// var_478
		BOOL bReadError = FALSE;
		while (K4ReadInetLine(&reader, szLine, 1023, &bReadError))
			DefaultLogPrintf("%s \r\n", szLine);
		if (bReadError) { dwError = GetLastError(); bError = TRUE; break; }
	} while (0);

	if (bError)
	{
		char szError[1024];					// var_878
		K4InetErrorMessage(dwError, szError, sizeof(szError));
		DefaultLogPrintf(" %s %s \r\n", lpszUserID, szError);
		nResult = 2;
	}

	if (hRequest != NULL)
		InternetCloseHandle(hRequest);
	if (hConnect != NULL)
		InternetCloseHandle(hConnect);
	InternetCloseHandle(hSession);
	return nResult;
}

// ===========================================================================
// 0x10020A20, size 0x21B
// Open ItemLogDB connection into *ppConn (caller: &g_pItemDBConn), saving connection string into
// g_szItemDBConn.
// Returns:  1 Open succeeded and State != 0
//           0 CreateInstance failed, or State == 0 after Open
//          -1 exception (_com_error from Open..., or memory error)
// nUnused: all callers pass g_nItemDBConnect; function never reads this parameter.
// Note: nothing in the DLL writes g_nItemDBConnect (scanned all 0x10060274 refs in
// .text: reads only), so it is always 0 and "g_nItemDBConnect >= 0" in LogITEM* is always true.
// Return value of this function is also ignored by all callers.
// ===========================================================================
DLLEXPORT int ConnectSQLDB_Item(int nUnused, _ConnectionPtr *ppConn)
{
	int nRet = 0;					// var_14
	sprintf(g_szItemDBConn, DbConnFmt(g_szItemLogIP), g_szItemLogDBName, g_szItemLogIP);
	try
	{
		if (FAILED(ppConn->CreateInstance(__uuidof(Connection))))
			return nRet;
		(*ppConn)->CursorLocation = adUseServer;
		(*ppConn)->CommandTimeout = g_nCommandTimeout;
		(*ppConn)->Open(g_szItemDBConn, g_szItemLogID, g_szItemLogPWD, adConnectUnspecified);
		if ((*ppConn)->State == adStateClosed)
			return nRet;
		nRet = 1;
		return nRet;
	}
	catch (_com_error e)	// funclet 0x10020BD4
	{
		BillingDBErrorPrintf("%s\r\n", (const char *)e.Description());
		nRet = -1;
	}
	catch (std::bad_alloc &)	// D006: original catch (CException *e), funclet 0x10020C1A
	{
		BillingDBErrorPrint("ConnectSQLDB_Item CException Error");
		nRet = -1;
	}
	return nRet;
}

// ===========================================================================
// 0x10020CD0, size 0x6B6
// Get ItemCode of unclaimed gift (GameLogDB.GiveYouItem, Flag = '1').
// Returns: 1 and copies ItemCode to lpszItemCode if exactly 1 row and column is non-NULL;
//          otherwise -1 and lpszItemCode = "-1" (including on ADO error).
// ===========================================================================
DLLEXPORT int GetGiveYouItem(int nGNo, char *lpszUserID, char *lpszServer, char *lpszItemCode)
{
	_ConnectionPtr pConn = NULL;	// var_1C
	_RecordsetPtr pRs = NULL;		// var_20
	char szConnect[1024] = "";		// Buffer
	char szQuery[512] = "";			// String
	int bFound = 0;					// var_28
	_variant_t vItemCode;			// pvarg

	sprintf(szConnect, DbConnFmt(g_szLogIP), g_szLogDBName, g_szLogIP);
	// 009 (D026): bounded and escaped; on failure lpszItemCode = "-1" and return -1, like the ADO error path.
	if (!SqlFormat(szQuery, sizeof(szQuery), "SELECT ItemCode FROM GiveYouItem WHERE GNo=%d AND userid = '%s' AND Server='%s' AND Flag='1'  ",
		nGNo, SqlLit(lpszUserID), SqlLit(lpszServer)))
	{
		strcpy(lpszItemCode, "-1");
		return -1;
	}

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szLogID, g_szLogPWD, adConnectUnspecified);
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vItemCode = pRs->Fields->GetItem("ItemCode")->Value;
					bFound = 1;
				}
				else
				{
					DefaultLogPrint("error \r\n");
				}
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
	catch (_com_error e)	// funclet 0x1002126F
	{
		DefaultLogPrintf("%s's DB Error %s %s\r\n", lpszUserID, (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s\r\n", szQuery);
	}
	catch (std::bad_alloc &)	// D006: original catch (CException *e), funclet 0x100212D1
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
	if (VT_HAS_VALUE(vItemCode) && bFound)
	{
		_bstr_t bstrItemCode = vItemCode;
		// Phase 009 Step 3c: bounded by the out-buffer contract (Exports_K4.h; an int always fits). On
		// failure the not-found result: lpszItemCode "-1", return -1.
		if (SafeCopy(lpszItemCode, GETGIVEYOUITEM_ITEMCODE_OUT, (const char *)bstrItemCode))
			nRet = 1;
		else
		{
			strcpy(lpszItemCode, "-1");
			nRet = -1;
		}
	}
	else
	{
		strcpy(lpszItemCode, "-1");
		nRet = -1;
	}
	return nRet;
}

// ===========================================================================
// 0x10021540, size 0x438
// Mark gift as claimed: GiveYouItem.Flag = '2', EditDay = current time ("MM-DD-YYYY hh:mm:ss").
// Returns: 0 if Execute ran (original does not set 1 on success); -1 if CreateInstance failed,
//          State closed after Open, or exception thrown.
// ===========================================================================
DLLEXPORT int SetGiveYouItem(int nGNo, char *lpszUserID, char *lpszServer)
{
	_ConnectionPtr pConn = NULL;	// var_18
	char szConnect[1024] = "";		// String
	int nRet = 0;					// var_20
	char szQuery[512] = "";			// var_2A0
	time_t tNow;

	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	char szTime[64] = "";			// Buffer
	// 009 (D026): bounded and escaped; on failure return -1 like the ADO error path.
	if (!SqlFormat(szTime, sizeof(szTime), "%02d-%02d-%04d %02d:%02d:%02d", ptm->tm_mon + 1, ptm->tm_mday, ptm->tm_year + 1900,
		ptm->tm_hour, ptm->tm_min, ptm->tm_sec))
		return -1;
	_variant_t vUnused;				// pvarg (unused)
	sprintf(szConnect, DbConnFmt(g_szLogIP), g_szLogDBName, g_szLogIP);
	if (!SqlFormat(szQuery, sizeof(szQuery), "UPDATE GiveYouItem SET Flag='2' , EditDay='%s' WHERE GNo=%d AND userid = '%s' AND Server='%s'  ",
		SqlLit(szTime), nGNo, SqlLit(lpszUserID), SqlLit(lpszServer)))
		return -1;

	try
	{
		if (FAILED(pConn.CreateInstance(__uuidof(Connection))))
		{
			BillingDBErrorPrintf("%s\r\n", szQuery);
			nRet = -1;
		}
		else
		{
			pConn->CursorLocation = adUseServer;
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szLogID, g_szLogPWD, adConnectUnspecified);
			if (pConn->State)
			{
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
			}
			else
			{
				BillingDBErrorPrintf("%s\r\n", szQuery);
				nRet = -1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x10021923: does not call Description
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		nRet = -1;
	}
	catch (std::bad_alloc &)	// D006: original catch (CException *e), funclet 0x10021950
	{
		BillingDBErrorPrintf("%s\r\n", szQuery);
		nRet = -1;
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
// 0x10021A90, size 0x959
// Log gift receipt (LogGiftITEM) into S?LogITEM<YY><MM> table of ItemLogDB.
// - Shared connection g_pItemDBConn: if missing or State closed, calls ConnectSQLDB_Item.
// - Selects table by server name (independent ifs, last match wins); szServerNo = '1'..'9'
//   is server name in GiveYouItem.Server.
// - Only logs when GetGiveYouItem(GNo, UserID, szServerNo) > 0 (returned szItemCode is unused).
// - Flag 13: INSERT then SetGiveYouItem; other Flags: INSERT only.
// - Doubles the first ' in CharName (overwrites caller's packet).
// - _com_error: logs then reopens ItemLogDB connection.
// Original sets no return value (eax left over from CoUninitialize); returns 0 here.
// ===========================================================================
DLLEXPORT int LogITEMPostRecord(char *lpszPID, LOGGIFTITEM *lpGiftItem)
{
	CoInitialize(NULL);

	if (g_pItemDBConn == NULL || g_pItemDBConn->State == adStateClosed)
		ConnectSQLDB_Item(g_nItemDBConnect, std::addressof(g_pItemDBConn));

	char szServerName[SERVER_NAME_LEN] = "";		// var_A0 (original 50; Phase 009 Step 3c: GetServerName contract)
	char szYear[10] = "";			// Buffer
	char szYY[10] = "";				// Destination
	char szTable[50] = "";			// var_D4
	char szConnect[1024] = "";		// var_D84
	char szQuery[2048] = "";		// var_984
	int nErrUnused = 0;				// var_6C: only printed in error log, always 0
	char szServerNo[2] = "";		// var_18
	time_t tNow = 0;				// Time

	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	int nMonth = ptm->tm_mon + 1;
	// 009 (D026): every piece of the query is bounded. bOk turns false when one does not fit; then
	// nothing is looked up or executed (CoUninitialize, return 0, as after an ADO error).
	bool bOk = SqlFormat(szYear, sizeof(szYear), "%04d", ptm->tm_year + 1900);
	strncpy(szYY, szYear + 2, 2);
	szYY[2] = 0;
	char szTime[128] = "";			// var_184
	bOk = bOk && SqlFormat(szTime, sizeof(szTime), "%02d-%02d-%04d %02d:%02d:%02d", nMonth, ptm->tm_mday, ptm->tm_year + 1900,
		ptm->tm_hour, ptm->tm_min, ptm->tm_sec);
	GetServerName(szServerName);
	char szIP[20] = "";				// var_64

	if (!strcmp(szServerName, K4_SJIS_LUCIDY))	{ bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S1LogITEM%s%02d", szYY, nMonth); szServerNo[0] = '1'; }
	if (!strcmp(szServerName, K4_SJIS_SOPETIO))	{ bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S2LogITEM%s%02d", szYY, nMonth); szServerNo[0] = '2'; }
	if (!strcmp(szServerName, K4_SJIS_AWEL))	{ bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S3LogITEM%s%02d", szYY, nMonth); szServerNo[0] = '3'; }
	if (!strcmp(szServerName, K4_SJIS_LUCIDY4))	{ bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S4LogITEM%s%02d", szYY, nMonth); szServerNo[0] = '4'; }
	if (!strcmp(szServerName, K4_SJIS_LUCIDY5))	{ bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S5LogITEM%s%02d", szYY, nMonth); szServerNo[0] = '5'; }
	if (!strcmp(szServerName, K4_SJIS_LUCIDY6))	{ bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S6LogITEM%s%02d", szYY, nMonth); szServerNo[0] = '6'; }
	if (!strcmp(szServerName, K4_SJIS_LUCIDY7))	{ bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S7LogITEM%s%02d", szYY, nMonth); szServerNo[0] = '7'; }
	if (!strcmp(szServerName, K4_SJIS_LUCIDY8))	{ bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S8LogITEM%s%02d", szYY, nMonth); szServerNo[0] = '8'; }
	if (!strcmp(szServerName, "lcdmonitor"))	{ bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S9LogITEM%s%02d", szYY, nMonth); szServerNo[0] = '9'; }
	if (!strcmp(szServerName, "Server1"))		{ bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S1LogITEM%s%02d", szYY, nMonth); szServerNo[0] = '1'; }
	if (!strcmp(szServerName, "Server2"))		{ bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S2LogITEM%s%02d", szYY, nMonth); szServerNo[0] = '2'; }
	if (!strcmp(szServerName, "Server3"))		{ bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S3LogITEM%s%02d", szYY, nMonth); szServerNo[0] = '3'; }
	if (!strcmp(szServerName, "Server4"))		{ bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S4LogITEM%s%02d", szYY, nMonth); szServerNo[0] = '4'; }
	if (!strcmp(szServerName, "Server5"))		{ bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S5LogITEM%s%02d", szYY, nMonth); szServerNo[0] = '5'; }

	sprintf(szConnect, DbConnFmt(g_szItemLogIP), g_szItemLogDBName, g_szItemLogIP);	// unused

	char szItemCode[15] = "";		// pvarg (shared stack slot with VARIANT below in original)
	// Phase 009 Step 3c: CharName must end inside its 24-byte field (World.exe terminates it with
	// strncpy_s _TRUNCATE). A field without a NUL is refused here, before the GetGiveYouItem SELECT, so
	// a refused call sends no SQL (CoUninitialize, return 0, no log line).
	bOk = bOk && memchr(lpGiftItem->CharName, 0, sizeof(lpGiftItem->CharName)) != NULL;
	if (bOk && GetGiveYouItem(lpGiftItem->GNo, lpGiftItem->UserID, szServerNo, szItemCode) > 0)
	{
		try
		{
			if (g_nItemDBConnect >= 0 && g_pItemDBConn->State)
			{
				char *pCharName = lpGiftItem->CharName;
				// UNCERTAIN: two buffers copy CharName. Original: String (32 bytes, ebp-F4) and ebp-8C
				// (inside szServerName area, shared stack slot); size 32 here is chosen.
				// Phase 009 Step 3c: the second buffer (var_8C) is gone; szDoubled below replaces it.
				char szName1[32];			// String
				char szQuote[2] = "'";		// original places "'" on stack slot (arg_6) for strstr
				char *p;
				in_addr inIP;
				inIP.S_un.S_addr = (ULONG)lpGiftItem->IP;
				VARIANT vRecordsAffected;	// pvarg
				// 009 (D026): keep CharName as the caller sent it, before the original first-quote
				// doubling below (which still rewrites the caller's packet), and escape that copy. For a
				// name with one quote that is not the first character, the SQL text is the same as before.
				// A failed SafeCopy / SqlFormat skips Execute (and SetGiveYouItem), like an ADO error,
				// without the reconnect of the catch block.
				// Phase 009 Step 3c: CharName was checked for a NUL inside its 24-byte field before the
				// GetGiveYouItem call above, so this copy never reads past the field.
				char szCharNameRaw[DLLABI_NAME_LEN] = "";
				bool bSqlOk = SafeCopy(szCharNameRaw, sizeof(szCharNameRaw), pCharName);
				char szDoubled[DLLABI_NAME_LEN];

				if (lpGiftItem->Flag == 13)
				{
					bSqlOk = bSqlOk && SqlFormat(szIP, sizeof(szIP), "%s", inet_ntoa(inIP));
					// Phase 009 Step 3c: the original rewrote CharName in place as head + "'" + tail
					// (the first quote doubled) with strcpy / strcat, one byte past CharName[24] for a
					// 23-character name. Same rewrite, built from the checked copy into a 24-byte buffer;
					// when it does not fit, only the write-back is skipped (CharName stays as received) and
					// the row is inserted as usual (the SQL uses the escaped copy, not the write-back).
					p = strstr(szCharNameRaw, szQuote);
					// Original does signed (p - CharName) > 0: skips if no ' (p NULL) or ' at index 0.
					if (bSqlOk && p != NULL && p > szCharNameRaw
						&& SafeCopy(szName1, sizeof(szName1), szCharNameRaw)
						&& SqlFormat(szDoubled, sizeof(szDoubled), "%s'%s", strtok(szName1, "'"), p))
					{
						bSqlOk = SafeCopy(lpGiftItem->CharName, sizeof(lpGiftItem->CharName), szDoubled);	// fits: 23 at most
					}
					bSqlOk = bSqlOk && SqlFormat(szQuery, sizeof(szQuery),
						"INSERT INTO %s IL(UserID, CharName,IP,Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay)  VALUES ('%s', '%s', '%s', %d, 1, %d, %d, %d,'%s' )",
						szTable, SqlLit(lpGiftItem->UserID), SqlLit(szCharNameRaw), SqlLit(szIP), lpGiftItem->Flag,
						lpGiftItem->Gitem.dwCode, lpGiftItem->Gitem.dwINo[0], lpGiftItem->Gitem.dwINo[1], SqlLit(szTime));
					if (bSqlOk)
					{
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
						SetGiveYouItem(lpGiftItem->GNo, lpGiftItem->UserID, szServerNo);
					}
				}
				else
				{
					// Phase 009 Step 3c: same bounded rewrite as the Flag 13 branch above.
					p = strstr(szCharNameRaw, szQuote);
					if (bSqlOk && p != NULL && p > szCharNameRaw
						&& SafeCopy(szName1, sizeof(szName1), szCharNameRaw)
						&& SqlFormat(szDoubled, sizeof(szDoubled), "%s'%s", strtok(szName1, "'"), p))
					{
						bSqlOk = SafeCopy(lpGiftItem->CharName, sizeof(lpGiftItem->CharName), szDoubled);	// fits: 23 at most
					}
					bSqlOk = bSqlOk && SqlFormat(szIP, sizeof(szIP), "%s", inet_ntoa(inIP));
					bSqlOk = bSqlOk && SqlFormat(szQuery, sizeof(szQuery),
						"INSERT INTO %s IL(UserID, CharName,IP,Flag, ItemCount, ItemCode, ItemINo, ItemINo_1, RegistDay)  VALUES ('%s', '%s', '%s', %d, 1, %d, %d, %d,'%s' )",
						szTable, SqlLit(lpGiftItem->UserID), SqlLit(szCharNameRaw), SqlLit(szIP), lpGiftItem->Flag,
						lpGiftItem->Gitem.dwCode, lpGiftItem->Gitem.dwINo[0], lpGiftItem->Gitem.dwINo[1], SqlLit(szTime));
					if (bSqlOk)
					{
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
				}
			}
		}
		catch (_com_error e)	// funclet 0x1002234F
		{
			DefaultLogPrintf("DB Error %d %s %s\r\n", nErrUnused, (const char *)e.Description(), szQuery);
			GameManagementErrorPrintf("%s\r\n", szQuery);
			ConnectSQLDB_Item(g_nItemDBConnect, std::addressof(g_pItemDBConn));
		}
		catch (std::bad_alloc &)	// D006: original catch (CException *e), funclet 0x100223C8
		{
			GameManagementErrorPrintf("%s\r\n", szQuery);
		}
	}

	CoUninitialize();
	return 0;
}

// ===========================================================================
// 0x10022650, size 0xE08
// Log trade (LogITEM_TRADE) into S?LogITEM<YY><MM> table of ItemLogDB: two rows
// per item, giver row (packet Flag) and receiver row (Flag 23 if Flag = 22, else 2).
// - ItemCount >= 32: does not log.
// - ItemCount = 0: logs one pair of rows for Item[0] if Money > 0 (gold-only trade).
// - Doubles the first ' in CharName and TCharName (overwrites caller's packet).
// - _com_error: logs then reopens ItemLogDB connection.
// Original sets no return value; returns 0 here.
// ===========================================================================
DLLEXPORT int LogITEMTradeRecord(char *lpszPID, LOGITEM_TRADE *lpLogItem)
{
	CoInitialize(NULL);

	if (g_pItemDBConn == NULL || g_pItemDBConn->State == adStateClosed)
		ConnectSQLDB_Item(g_nItemDBConnect, std::addressof(g_pItemDBConn));

	char szServerName[SERVER_NAME_LEN] = "";		// var_E8 (original 50; Phase 009 Step 3c: GetServerName contract)
	char szTable[40] = "";			// var_A8
	char szYear[10] = "";			// Buffer
	char szYY[10] = "";				// Destination
	char szConnect[1024] = "";		// var_159C
	char szQuery1[4096] = "";		// var_119C: giver row
	char szQuery2[4096] = "";		// var_259C: receiver row
	time_t tNow = 0;				// Time

	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	int nMonth = ptm->tm_mon + 1;
	// 009 (D026): every piece of the queries is bounded. bOk turns false when one does not fit; then
	// nothing is executed (CoUninitialize, return 0, as after an ADO error).
	bool bOk = SqlFormat(szYear, sizeof(szYear), "%04d", ptm->tm_year + 1900);
	strncpy(szYY, szYear + 2, 2);
	szYY[2] = 0;
	char szTime[128] = "";			// var_17C
	bOk = bOk && SqlFormat(szTime, sizeof(szTime), "%02d-%02d-%04d %02d:%02d:%02d", nMonth, ptm->tm_mday, ptm->tm_year + 1900,
		ptm->tm_hour, ptm->tm_min, ptm->tm_sec);
	GetServerName(szServerName);
	char szTIP[20] = "";			// var_7C
	char szIP[20] = "";				// var_68

	if (!strcmp(szServerName, K4_SJIS_LUCIDY))	bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S1LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, K4_SJIS_SOPETIO))	bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S2LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, K4_SJIS_AWEL))	bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S3LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, K4_SJIS_LUCIDY4))	bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S4LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, K4_SJIS_LUCIDY5))	bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S5LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, K4_SJIS_LUCIDY6))	bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S6LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, K4_SJIS_LUCIDY7))	bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S7LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, K4_SJIS_LUCIDY8))	bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S8LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "lcdmonitor"))	bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S9LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server1"))		bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S1LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server2"))		bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S2LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server3"))		bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S3LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server4"))		bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S4LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "Server5"))		bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S5LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JAPAN_BETA"))	bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S2LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JpnServer3"))	bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S3LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JpnServer4"))	bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S4LogITEM%s%02d", szYY, nMonth);
	if (!strcmp(szServerName, "JpnServer5"))	bOk = bOk && SqlFormat(szTable, sizeof(szTable), "S5LogITEM%s%02d", szYY, nMonth);

	sprintf(szConnect, DbConnFmt(g_szItemLogIP), g_szItemLogDBName, g_szItemLogIP);	// unused

	in_addr inIP;
	inIP.S_un.S_addr = (ULONG)lpLogItem->IP;
	bOk = bOk && SqlFormat(szIP, sizeof(szIP), "%s", inet_ntoa(inIP));
	in_addr inTIP;
	inTIP.S_un.S_addr = (ULONG)lpLogItem->TIP;
	bOk = bOk && SqlFormat(szTIP, sizeof(szTIP), "%s", inet_ntoa(inTIP));

	int nItemCount = lpLogItem->ItemCount;	// var_34
	if (bOk && nItemCount < 32)
	{
		try
		{
			if (g_nItemDBConnect >= 0 && g_pItemDBConn->State)
			{
				// UNCERTAIN: buffer sizes. Original: String 32 bytes (ebp-19C); ebp-D4 is inside
				// szServerName area (shared stack slot); ebp-54 is only 12 bytes (copying longer name tail overflows
				// into unused VARIANT). All 32 bytes here.
				// Phase 009 Step 3c: szTail (var_54) is gone; szDoubled below replaces it.
				char szName1[32];			// String
				char szName2[32];			// var_D4
				char szQuote[2] = "'";		// original places "'" on stack slot (arg_6) for strstr
				char *pCharName = lpLogItem->CharName;
				char *pTCharName = lpLogItem->TCharName;
				char *p;
				// 009 (D026): keep CharName and TCharName as the caller sent them, before the original
				// first-quote doubling below (which still rewrites the caller's packet), and escape those
				// copies. For a name with one quote that is not the first character, the SQL text is the
				// same as before. A failed SafeCopy / SqlFormat stops like an ADO error would (pairs
				// already written stay, the rest are skipped), without the reconnect of the catch block.
				// Phase 009 Step 3c: each name must end inside its 24-byte field (World.exe terminates
				// them with strncpy_s _TRUNCATE); a field without a NUL writes no row, and nothing reads
				// past the field.
				char szCharNameRaw[DLLABI_NAME_LEN] = "";
				char szTCharNameRaw[DLLABI_NAME_LEN] = "";
				bool bSqlOk = memchr(lpLogItem->CharName, 0, sizeof(lpLogItem->CharName)) != NULL
					&& memchr(lpLogItem->TCharName, 0, sizeof(lpLogItem->TCharName)) != NULL
					&& SafeCopy(szCharNameRaw, sizeof(szCharNameRaw), pCharName);
				bSqlOk = bSqlOk && SafeCopy(szTCharNameRaw, sizeof(szTCharNameRaw), pTCharName);

				// Phase 009 Step 3c: the original rewrote each name in place as head + "'" + tail (the
				// first quote doubled) with strcpy / strcat, one byte past its 24-byte field for a
				// 23-character name. Same rewrites, built from the checked copies into 24-byte buffers;
				// when either does not fit, neither name is written back (both stay as received) and the
				// rows are written as usual (the SQL uses the escaped copies, not the write-back).
				char szDoubled[DLLABI_NAME_LEN];
				char szTDoubled[DLLABI_NAME_LEN];
				bool bDoubleName = false, bDoubleTName = false;	// the name has a quote after its first character
				bool bNameFits = true, bTNameFits = true;
				p = strstr(szCharNameRaw, szQuote);
				if (bSqlOk && p != NULL && p > szCharNameRaw)	// original: signed (p - CharName) > 0
				{
					bDoubleName = true;
					bNameFits = SafeCopy(szName1, sizeof(szName1), szCharNameRaw)
						&& SqlFormat(szDoubled, sizeof(szDoubled), "%s'%s", strtok(szName1, "'"), p);
				}
				p = strstr(szTCharNameRaw, szQuote);
				if (bSqlOk && p != NULL && p > szTCharNameRaw)
				{
					bDoubleTName = true;
					bTNameFits = SafeCopy(szName2, sizeof(szName2), szTCharNameRaw)
						&& SqlFormat(szTDoubled, sizeof(szTDoubled), "%s'%s", strtok(szName2, "'"), p);
				}
				if (bNameFits && bTNameFits)
				{
					// Both fit: 23 characters at most into a 24-byte member.
					if (bDoubleName)
						bSqlOk = bSqlOk && SafeCopy(lpLogItem->CharName, sizeof(lpLogItem->CharName), szDoubled);
					if (bDoubleTName)
						bSqlOk = bSqlOk && SafeCopy(lpLogItem->TCharName, sizeof(lpLogItem->TCharName), szTDoubled);
				}

				VARIANT vRecordsAffected;	// pvarg
				int i;
				// Both queries of a pair are built before either is executed.
				if (nItemCount == 0)
				{
					if (lpLogItem->Money > 0)
					{
						i = 0;
						bSqlOk = bSqlOk && SqlFormat(szQuery1, sizeof(szQuery1),
							"insert into %s IL(UserID,CharName,IP, Flag, TUserID, TCharName, TMoney, TIP, ItemCount,  ItemCode, ItemINo, ItemINo_1,  RegistDay) values('%s', '%s', '%s', %d, '%s', '%s', %d, '%s', %d, %d, %d, %d, '%s'  ) ",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(szCharNameRaw), SqlLit(szIP), lpLogItem->Flag,
							SqlLit(lpLogItem->TUserID), SqlLit(szTCharNameRaw), lpLogItem->Money, SqlLit(szTIP), lpLogItem->ItemCount,
							lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szTime));
						if (lpLogItem->Flag == 22)
							bSqlOk = bSqlOk && SqlFormat(szQuery2, sizeof(szQuery2),
								"insert into %s IL(UserID,CharName,IP, Flag, TUserID, TCharName, TMoney, TIP, ItemCount,  ItemCode, ItemINo, ItemINo_1, RegistDay) values('%s', '%s', '%s', 23, '%s', '%s', %d, '%s', %d, %d, %d, %d, '%s'  ) ",
								szTable, SqlLit(lpLogItem->TUserID), SqlLit(szTCharNameRaw), SqlLit(szTIP), SqlLit(lpLogItem->UserID), SqlLit(szCharNameRaw),
								lpLogItem->Money, SqlLit(szIP), lpLogItem->ItemCount,
								lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szTime));
						else
							bSqlOk = bSqlOk && SqlFormat(szQuery2, sizeof(szQuery2),
								"insert into %s IL(UserID,CharName,IP, Flag, TUserID, TCharName, TMoney, TIP, ItemCount,  ItemCode, ItemINo, ItemINo_1, RegistDay) values('%s', '%s', '%s', 2, '%s', '%s', %d, '%s', %d, %d, %d, %d, '%s'  ) ",
								szTable, SqlLit(lpLogItem->TUserID), SqlLit(szTCharNameRaw), SqlLit(szTIP), SqlLit(lpLogItem->UserID), SqlLit(szCharNameRaw),
								lpLogItem->Money, SqlLit(szIP), lpLogItem->ItemCount,
								lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szTime));
						if (bSqlOk)
						{
							VariantInit(&vRecordsAffected);
							g_pItemDBConn->Execute(szQuery1, &vRecordsAffected, adCmdText);
							VariantClear(&vRecordsAffected);
							VariantInit(&vRecordsAffected);
							g_pItemDBConn->Execute(szQuery2, &vRecordsAffected, adCmdText);
							VariantClear(&vRecordsAffected);
						}
					}
				}
				else if (lpLogItem->Flag == 22)
				{
					for (i = 0; i < nItemCount; i++)
					{
						bSqlOk = bSqlOk && SqlFormat(szQuery1, sizeof(szQuery1),
							"insert into %s IL(UserID,CharName,IP, Flag, TUserID, TCharName, TMoney, TIP, ItemCount,  ItemCode, ItemINo, ItemINo_1,  RegistDay) values('%s', '%s', '%s', %d, '%s', '%s', %d, '%s', %d, %d, %d, %d, '%s'  ) ",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(szCharNameRaw), SqlLit(szIP), lpLogItem->Flag,
							SqlLit(lpLogItem->TUserID), SqlLit(szTCharNameRaw), lpLogItem->Money, SqlLit(szTIP), lpLogItem->ItemCount,
							lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szTime));
						bSqlOk = bSqlOk && SqlFormat(szQuery2, sizeof(szQuery2),
							"insert into %s IL(UserID,CharName,IP, Flag, TUserID, TCharName, TMoney, TIP, ItemCount,  ItemCode, ItemINo, ItemINo_1, RegistDay) values('%s', '%s', '%s', 23, '%s', '%s', %d, '%s', %d, %d, %d, %d, '%s'  ) ",
							szTable, SqlLit(lpLogItem->TUserID), SqlLit(szTCharNameRaw), SqlLit(szTIP), SqlLit(lpLogItem->UserID), SqlLit(szCharNameRaw),
							lpLogItem->Money, SqlLit(szIP), lpLogItem->ItemCount,
							lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szTime));
						if (!bSqlOk)
							break;
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery1, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery2, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
				}
				else
				{
					for (i = 0; i < nItemCount; i++)
					{
						bSqlOk = bSqlOk && SqlFormat(szQuery1, sizeof(szQuery1),
							"insert into %s IL(UserID,CharName,IP, Flag, TUserID, TCharName, TMoney, TIP, ItemCount,  ItemCode, ItemINo, ItemINo_1,  RegistDay) values('%s', '%s', '%s', %d, '%s', '%s', %d, '%s', %d, %d, %d, %d, '%s'  ) ",
							szTable, SqlLit(lpLogItem->UserID), SqlLit(szCharNameRaw), SqlLit(szIP), lpLogItem->Flag,
							SqlLit(lpLogItem->TUserID), SqlLit(szTCharNameRaw), lpLogItem->Money, SqlLit(szTIP), lpLogItem->ItemCount,
							lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szTime));
						bSqlOk = bSqlOk && SqlFormat(szQuery2, sizeof(szQuery2),
							"insert into %s IL(UserID,CharName,IP, Flag, TUserID, TCharName, TMoney, TIP, ItemCount,  ItemCode, ItemINo, ItemINo_1, RegistDay) values('%s', '%s', '%s', 2, '%s', '%s', %d, '%s', %d, %d, %d, %d, '%s'  ) ",
							szTable, SqlLit(lpLogItem->TUserID), SqlLit(szTCharNameRaw), SqlLit(szTIP), SqlLit(lpLogItem->UserID), SqlLit(szCharNameRaw),
							lpLogItem->Money, SqlLit(szIP), lpLogItem->ItemCount,
							lpLogItem->Item[i].dwCode, lpLogItem->Item[i].dwINo[0], lpLogItem->Item[i].dwINo[1], SqlLit(szTime));
						if (!bSqlOk)
							break;
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery1, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
						VariantInit(&vRecordsAffected);
						g_pItemDBConn->Execute(szQuery2, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
				}
			}
		}
		catch (_com_error e)	// funclet 0x100233BB
		{
			DefaultLogPrintf("DB Error %d %s %s\r\n", nItemCount, (const char *)e.Description(), szQuery1);
			GameManagementErrorPrintf("%s\r\n", szQuery1);
			ConnectSQLDB_Item(g_nItemDBConnect, std::addressof(g_pItemDBConn));
		}
		catch (std::bad_alloc &)	// D006: original catch (CException *e), funclet 0x10023434
		{
			GameManagementErrorPrintf("%s\r\n", szQuery1);
		}
	}

	CoUninitialize();
	return 0;
}
