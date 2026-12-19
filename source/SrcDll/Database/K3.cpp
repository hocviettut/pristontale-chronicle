// K3.cpp - K3 part 2 (005-03): PCDisSearch, PCHelp, PCSearchGPCode, PCSearchIP, PCSearchIPRNo,
// PCInsIPChangeLog, PCInsIPList, PCDelIPList, PCDelRegIP, PCUPDateRegIP, SearchEvent.
// Reconstructed from server/Database.dll (VC7) per re/dump/Database/funcs, 2026-12-11.
// Faithful reconstruction: preserves original behavior, including bugs. Fixes are left for a later step.
//
// All 11 functions use the PCRoom DB: original pushes .data arrays 0x1005F368 (DB name), 0x1005EDE0 (IP),
// 0x1005EE60 (ID), 0x1005EEE0 (password), i.e. g_szPCDB* (IDA labeled them by their default
// values, making them look like string literals). Addresses verified from PCHelp push instructions.
//
// Common pattern (see Logon.cpp): CreateInstance for _ConnectionPtr / _RecordsetPtr, CursorLocation = 2,
// CommandTimeout, Open(connection string, ID, password, -1), get_State, then Execute or Recordset::Open
// (adOpenStatic, adLockReadOnly, adCmdText). Original also resets vt = VT_EMPTY on every _variant_t
// right after initialization (redundant, no behavioral change): omitted.
#include "DatabaseDll.h"
#include "../../Shared/SqlSafe.h"

// Original checks "has value" with two comparisons: vt != VT_NULL then vt != VT_EMPTY.
#define VT_HAS_VALUE(v)		((v).vt != VT_NULL && (v).vt != VT_EMPTY)

// ===========================================================================
// 0x100151A0, size 0x67C
// RNo of IP (lpszIP) if the PC bang plan has exact nDay days left or UsePeriod < nUsePeriod.
// Returns RNo if exactly 1 row, 0 otherwise (ADO errors also return 0).
// ===========================================================================
DLLEXPORT int PCDisSearch(int nDay, int nUsePeriod, char *lpszIP)
{
	_ConnectionPtr pConn = NULL;		// var_1C
	_RecordsetPtr pRs = NULL;			// var_20
	char szConnect[1024] = "";			// var_47C
	char szQuery[2096] = "";			// var_CAC
	_variant_t vRNo;					// var_44
	_variant_t vUnused;					// var_6C, unused

	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	// 009 (D026): bounded and escaped; on failure return 0 like the ADO error path.
	if (!SqlFormat(szQuery, sizeof(szQuery),
		" SELECT RNo FROM RegIPAddress  WHERE   ((DATEDIFF([day], GETDATE(), DisuseDay) = %d) OR  (UsePeriod < %d ))  AND RNo in (SELECT RNo FROM IPList  WHERE   IP = '%s')",
		nDay, nUsePeriod, SqlLit(lpszIP)))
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
			// Original prints "hrCon Error" when hrConn SUCCEEDS (and likewise for hrRs); preserved.
			DefaultLogPrint("DB open Error \r\n");
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// funclet 0x10015722: log then fall through to cleanup
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%s\r\n", lpszIP, szQuery);
	}
	// D006: original catch (CException *e), funclet 0x10015784: calls virtual slot 0 of e (omitted).
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%s\r\n", lpszIP, szQuery);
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

	int nRNo;
	if (VT_HAS_VALUE(vRNo))
		nRNo = (long)vRNo;
	else
		nRNo = 0;
	return nRNo;
}

// ===========================================================================
// 0x100159C0, size 0x3A7
// Insert PCHelp (RNo, RegistDay). Returns 1 if Execute ran, 0 otherwise (ADO errors also return 0).
// ===========================================================================
DLLEXPORT int PCHelp(int nRNo)
{
	_ConnectionPtr pConn = NULL;
	char szConnect[1024] = "";		// var_44C
	char szQuery[2096] = "";		// var_C7C
	int nResult = 0;				// var_20

	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);

	try
	{
		if (FAILED(pConn.CreateInstance(__uuidof(Connection))))
		{
			DefaultLogPrintf("DB ?? ??E%d\r\n", nRNo);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);
			// 009 (D026): a failed SqlFormat skips Execute; nResult stays 0 and the cleanup below runs.
			if (pConn->State
				&& SqlFormat(szQuery, sizeof(szQuery), "insert into PCHelp (RNo, RegistDay)values(%d, getdate())", nRNo))
			{
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nResult = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x10015C32
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%d|%s \r\n", nRNo, szQuery);
	}
	// D006: original catch (CException *e), funclet 0x10015C94: calls virtual slot 0 of e (omitted).
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%d|%s  \r\n", nRNo, szQuery);
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return nResult;
}

// ===========================================================================
// 0x10015E60, size 0xDCA
// Active plan of PC bang RNo (RegIPAddress, Active='1').
// Out: lpszGPCode = GPCode; lpszDisuseDay = string of DisuseDay column (_bstr_t of DATE, not
//      time_t) or "-1"; lpszUsePeriod = UsePeriod or "-1".
// Returns:  1 if exactly 1 row and all columns present
//          -5 if DisuseDay < now
//           0 if no row / missing RegistDay / GPCode shorter than 6 / ADO error
// GPCode NULL / EMPTY: bFound stays 1, lpszGPCode is not written, function may return 1 or -5
// (100166A1-100166BE jumps over without clearing bFound).
// ===========================================================================
DLLEXPORT int PCSearchGPCode(int nRNo, char *lpszGPCode, char *lpszDisuseDay, char *lpszUsePeriod)
{
	_ConnectionPtr pConn = NULL;		// var_20
	_RecordsetPtr pRs = NULL;			// var_1C
	char szConnect[1024] = "";			// var_504
	int bFound = 0;						// var_24; later also holds return value (-5)
	// Declaration order matches original VariantInit order (= destructor order).
	_variant_t vRegistDay;				// var_74
	_variant_t vDisuseDay;				// var_54
	_variant_t vGPCode;					// var_84
	_variant_t vUsePeriod;				// var_64
	_variant_t vUnused1;				// var_D8, unused
	_variant_t vUnused2;				// var_C8, unused
	_variant_t vUnused3;				// var_B8, unused

	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	char szQuery[2048] = "";			// var_D04
	// 009 (D026): bounded; on failure return 0 like the ADO error path.
	if (!SqlFormat(szQuery, sizeof(szQuery), "select GPCode, UsePeriod, RegistDay, DisuseDay from RegIPAddress where RNo =%d and Active='1' ", nRNo))
		return 0;

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (SUCCEEDED(hrConn) && SUCCEEDED(hrRs))
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = 20;				// this function only: constant 20 (push 14h), ignores g_nCommandTimeout
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vGPCode    = pRs->Fields->GetItem("GPCode")->Value;
					vUsePeriod = pRs->Fields->GetItem("UsePeriod")->Value;
					vRegistDay = pRs->Fields->GetItem("RegistDay")->Value;
					vDisuseDay = pRs->Fields->GetItem("DisuseDay")->Value;
					bFound = 1;
				}
				else
				{
					bFound = 0;
				}
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
		else
		{
			// Original prints "hrCon Error" when hrConn SUCCEEDS (and likewise for hrRs); preserved.
			DefaultLogPrint("DB open Error \r\n");
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// funclet 0x10016A46: log then return 0 (no Close, only Release via destructor)
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		return 0;
	}
	// D006: original catch (CException *e), funclet 0x10016B25: calls virtual slot 0 of e (omitted), returns 0.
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

	if (VT_HAS_VALUE(vGPCode) && bFound)
	{
		_bstr_t bstrGPCode = vGPCode;
		// Phase 009 Step 3c: bounded by the out-buffer contract (Exports_K3.h). A GPCode that does not
		// fit leaves lpszGPCode "" and takes the short-GPCode path (bFound = 0, return 0).
		bool bGPCodeFits = SafeCopy(lpszGPCode, PCSEARCHGPCODE_GPCODE_OUT, (const char *)bstrGPCode);
		if (bGPCodeFits && strlen(lpszGPCode) >= 6)
		{
			// Original has a jump table for 'F'..'U', but only the 'T' branch has code (others are empty).
			switch (lpszGPCode[5])
			{
			case 'T':
				g_nTimeGPCode = 1;
				if (VT_HAS_VALUE(vUsePeriod))
				{
					long nUsePeriod = (long)vUsePeriod;	// read and discard
					(void)nUsePeriod;
				}
				break;
			default:
				break;
			}
		}
		else
		{
			bFound = 0;
		}
	}

	// Single tm variable shared by RegistDay and DisuseDay (same stack slot in original).
	// UNCERTAIN: original only assigns 6 fields; tm_isdst / tm_wday / tm_yday uninitialized.
	struct tm tmTime;
	SYSTEMTIME stTime;				// var_34
	SYSTEMTIME stUnused;			// var_104: converts DisuseDay a second time here and never reads it

	// RegistDay: convert to time_t and discard result.
	if (VT_HAS_VALUE(vRegistDay) && bFound)
	{
		VariantTimeToSystemTime(vRegistDay.date, &stTime);
		tmTime.tm_year = stTime.wYear - 1900;
		tmTime.tm_mon = stTime.wMonth - 1;
		tmTime.tm_mday = stTime.wDay;
		tmTime.tm_hour = stTime.wHour;
		tmTime.tm_min = stTime.wMinute;
		tmTime.tm_sec = stTime.wSecond;
		mktime(&tmTime);
	}
	else
	{
		bFound = 0;
	}

	if (VT_HAS_VALUE(vDisuseDay) && bFound)
	{
		VariantTimeToSystemTime(vDisuseDay.date, &stTime);
		VariantTimeToSystemTime(vDisuseDay.date, &stUnused);
		tmTime.tm_year = stTime.wYear - 1900;
		tmTime.tm_mon = stTime.wMonth - 1;
		tmTime.tm_mday = stTime.wDay;
		tmTime.tm_hour = stTime.wHour;
		tmTime.tm_min = stTime.wMinute;
		tmTime.tm_sec = stTime.wSecond;
		time_t tDisuseDay = mktime(&tmTime);
		time_t tNow = 0;
		time(&tNow);
		if (tDisuseDay < tNow)
			bFound = -5;
		_bstr_t bstrDisuseDay = vDisuseDay;
		// Phase 009 Step 3c: bounded by the out-buffer contract (Exports_K3.h). A date text that does
		// not fit takes the not-found path: lpszDisuseDay "-1", lpszUsePeriod "-1" below, return 0.
		if (!SafeCopy(lpszDisuseDay, PCSEARCHGPCODE_DISUSEDAY_OUT, (const char *)bstrDisuseDay))
		{
			strcpy(lpszDisuseDay, "-1");
			bFound = 0;
		}
	}
	else
	{
		strcpy(lpszDisuseDay, "-1");
	}

	if (VT_HAS_VALUE(vUsePeriod) && bFound)		// still copies when bFound = -5
	{
		_bstr_t bstrUsePeriod = vUsePeriod;
		// Phase 009 Step 3c: bounded by the out-buffer contract (an int always fits); on failure the
		// not-found outputs ("-1", "-1") and return 0.
		if (!SafeCopy(lpszUsePeriod, PCSEARCHGPCODE_USEPERIOD_OUT, (const char *)bstrUsePeriod))
		{
			strcpy(lpszUsePeriod, "-1");
			strcpy(lpszDisuseDay, "-1");
			bFound = 0;
		}
	}
	else
	{
		strcpy(lpszUsePeriod, "-1");
	}

	return bFound;
}

// ===========================================================================
// 0x10016FD0, size 0x1126
// Look up PC bang by IP: RegIPAddress row (Active='1') whose RNo is in IPList for IP.
// Out: lpszPCRNo = RNo, lpszUserID = userid, lpszGPCode = GPCode, lpszDisuseDay = "%d" (time_t)
//      or "0", lpszUsePeriod = UsePeriod. When result is 0: lpszGPCode, lpszDisuseDay, lpszUsePeriod = "0".
// Returns:  1 valid
//          -5 DisuseDay < now (overwritten by -6 / 1 from UsePeriod if UsePeriod column has a value)
//         -6 UsePeriod <= 0
//           0 no row / missing column
//          -1 ADO error (_com_error or CException)
// ===========================================================================
DLLEXPORT int PCSearchIP(char *lpszIP, char *lpszPCRNo, char *lpszUserID, char *lpszGPCode,
						 char *lpszDisuseDay, char *lpszUsePeriod)
{
	_ConnectionPtr pConn = NULL;		// var_24
	_RecordsetPtr pRs = NULL;			// var_1C
	char szConnect[1024] = "";			// var_51C
	int bFound = 0;						// var_20
	int nResult = 0;					// var_4C
	int nGPType = 0;					// var_38: 0 'U', 1 'T', 2 other, 3 'O'
	// Declaration order matches original VariantInit order (= destructor order).
	_variant_t vRNo;					// var_9C
	_variant_t vUserid;					// var_8C
	_variant_t vRegistDay;				// var_6C
	_variant_t vDisuseDay;				// var_7C
	_variant_t vGPCode;					// var_AC
	_variant_t vUsePeriod;				// var_5C
	_variant_t vUnused1;				// var_F0, unused
	_variant_t vUnused2;				// var_100, unused
	_variant_t vUnused3;				// var_E0, unused

	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	char szQuery[2048] = "";			// var_D1C
	// 009 (D026): bounded and escaped; on failure return -1 like the ADO error path.
	if (!SqlFormat(szQuery, sizeof(szQuery),
		" SELECT TOP 1 RNo, userid, GPCode, UsePeriod, RegistDay, DisuseDay FROM RegIPAddress  WHERE (RNo IN  (SELECT   RNo  FROM  IPList  WHERE IP = '%s' )) AND Active ='1' ",
		SqlLit(lpszIP)))
		return -1;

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
				{
					vRNo       = pRs->Fields->GetItem("RNo")->Value;
					vUserid    = pRs->Fields->GetItem("userid")->Value;
					vGPCode    = pRs->Fields->GetItem("GPCode")->Value;
					vUsePeriod = pRs->Fields->GetItem("UsePeriod")->Value;
					vRegistDay = pRs->Fields->GetItem("RegistDay")->Value;
					vDisuseDay = pRs->Fields->GetItem("DisuseDay")->Value;
					bFound = 1;
				}
				else
				{
					bFound = 0;
				}
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
		else
		{
			// Original prints "hrCon Error" when hrConn SUCCEEDS (and likewise for hrRs); preserved.
			DefaultLogPrint("DB open Error \r\n");
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// funclet 0x10017E7C: log then return -1 (no Close, only Release via destructor)
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		return -1;
	}
	// D006: original catch (CException *e), funclet 0x10017FC2: calls virtual slot 0 of e (omitted), returns -1.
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

	// Phase 009 Step 3c: set when a copy against a PCSEARCHIP_*_OUT contract fails (the refusal path);
	// the two others record which of lpszPCRNo / lpszUserID that path cleared.
	bool bRefused = false;
	bool bRefusedPCRNo = false;
	bool bRefusedUserID = false;

	if (VT_HAS_VALUE(vGPCode) && bFound)
	{
		_bstr_t bstrGPCode = vGPCode;
		// Phase 009 Step 3c: bounded by the out-buffer contract (Exports_K3.h). A GPCode that does not
		// fit takes the short-GPCode path (bFound = 0): return 0 with GPCode, DisuseDay, UsePeriod "0".
		bool bGPCodeFits = SafeCopy(lpszGPCode, PCSEARCHIP_GPCODE_OUT, (const char *)bstrGPCode);
		if (!bGPCodeFits)
			bRefused = true;
		if (bGPCodeFits && strlen(lpszGPCode) >= 6)
		{
			switch (lpszGPCode[5])
			{
			case 'U':
				nGPType = 0;
				break;
			case 'T':
				nGPType = 1;
				g_nTimeGPCode = 1;
				if (VT_HAS_VALUE(vUsePeriod))
				{
					long nUsePeriod = (long)vUsePeriod;	// read and discard
					(void)nUsePeriod;
				}
				break;
			case 'O':
				nGPType = 3;
				break;
			default:
				nGPType = 2;
				break;
			}
		}
		else
		{
			bFound = 0;
		}
	}

	// Single tm variable shared by RegistDay and DisuseDay (same stack slot in original).
	// UNCERTAIN: original only assigns 6 fields; tm_isdst / tm_wday / tm_yday uninitialized.
	struct tm tmTime;
	SYSTEMTIME stTime;				// var_34

	// RegistDay: convert to time_t and discard result.
	if (VT_HAS_VALUE(vRegistDay) && bFound)
	{
		VariantTimeToSystemTime(vRegistDay.date, &stTime);
		tmTime.tm_year = stTime.wYear - 1900;
		tmTime.tm_mon = stTime.wMonth - 1;
		tmTime.tm_mday = stTime.wDay;
		tmTime.tm_hour = stTime.wHour;
		tmTime.tm_min = stTime.wMinute;
		tmTime.tm_sec = stTime.wSecond;
		mktime(&tmTime);
	}
	else
	{
		bFound = 0;
	}

	if (VT_HAS_VALUE(vDisuseDay) && bFound)
	{
		VariantTimeToSystemTime(vDisuseDay.date, &stTime);
		tmTime.tm_year = stTime.wYear - 1900;
		tmTime.tm_mon = stTime.wMonth - 1;
		tmTime.tm_mday = stTime.wDay;
		tmTime.tm_hour = stTime.wHour;
		tmTime.tm_min = stTime.wMinute;
		tmTime.tm_sec = stTime.wSecond;
		time_t tDisuseDay = mktime(&tmTime);
		sprintf(lpszDisuseDay, "%d", tDisuseDay);
		time_t tNow = 0;
		time(&tNow);
		nResult = (tDisuseDay >= tNow) ? 1 : -5;
	}
	else
	{
		strcpy(lpszDisuseDay, "0");
	}

	if (VT_HAS_VALUE(vUsePeriod) && bFound)
	{
		_bstr_t bstrUsePeriod = vUsePeriod;
		// Phase 009 Step 3c: the three copies below (and GPCode above) are bounded by the out-buffer
		// contracts (Exports_K3.h). A value that does not fit takes the not-found path: nResult = 0,
		// return 0, and the !nResult block at the end sets GPCode, DisuseDay and UsePeriod to "0" (a
		// GPCode or UsePeriod that did not fit ends as "0" too). PCRNo and UserID: GPCode or UsePeriod
		// failure leaves both unwritten; PCRNo failure leaves PCRNo "" and UserID unwritten; UserID
		// failure leaves both "".
		if (!SafeCopy(lpszUsePeriod, PCSEARCHIP_USEPERIOD_OUT, (const char *)bstrUsePeriod))
		{
			bRefused = true;
			nResult = 0;
			bFound = 0;
		}
		else
		{
			nResult = ((long)vUsePeriod > 0) ? 1 : -6;	// overwrites -5 above
			if (nGPType == 2)
				bFound = 1;
		}
	}

	if (VT_HAS_VALUE(vRNo) && bFound)
	{
		_bstr_t bstrRNo = vRNo;
		if (!SafeCopy(lpszPCRNo, PCSEARCHIP_PCRNO_OUT, (const char *)bstrRNo))
		{
			bRefused = true;
			bRefusedPCRNo = true;
			nResult = 0;
			bFound = 0;
		}
	}

	if (VT_HAS_VALUE(vUserid) && bFound)
	{
		_bstr_t bstrUserid = vUserid;
		if (!SafeCopy(lpszUserID, PCSEARCHIP_USERID_OUT, (const char *)bstrUserid))
		{
			lpszPCRNo[0] = '\0';	// as on the not-found path: PCCheck must not act on the real RNo
			bRefused = true;
			bRefusedPCRNo = true;
			bRefusedUserID = true;
			nResult = 0;
			bFound = 0;
		}
	}

	// Phase 009 Step 3c: on the refusal path only, zero every out this path writes or clears to its
	// contract size first, so no byte of a value copied before the refusal stays behind the "0" / ""
	// (e.g. "0\0P-RUD001"). The ordinary not-found path (no row) is unchanged.
	if (bRefused)
	{
		memset(lpszGPCode, 0, PCSEARCHIP_GPCODE_OUT);
		memset(lpszDisuseDay, 0, PCSEARCHIP_DISUSEDAY_OUT);
		memset(lpszUsePeriod, 0, PCSEARCHIP_USEPERIOD_OUT);
		if (bRefusedPCRNo)
			memset(lpszPCRNo, 0, PCSEARCHIP_PCRNO_OUT);
		if (bRefusedUserID)
			memset(lpszUserID, 0, PCSEARCHIP_USERID_OUT);
	}

	if (!nResult)
	{
		strcpy(lpszGPCode, "0");
		strcpy(lpszDisuseDay, "0");
		strcpy(lpszUsePeriod, "0");
	}
	return nResult;
}

// ===========================================================================
// 0x10018580, size 0x725
// RNo of IP in IPList. Returns RNo if exactly 1 row, 0 if none / multiple rows / error.
// Multiple rows: logs message (format string has %s but original calls DefaultLogPrint without pushing IP).
// ===========================================================================
DLLEXPORT int PCSearchIPRNo(char *lpszIP)
{
	_ConnectionPtr pConn = NULL;		// var_1C
	_RecordsetPtr pRs = NULL;			// var_20
	char szConnect[1024] = "";			// var_480
	int nCount = 0;						// var_28
	_variant_t vRNo;					// var_38
	_variant_t vUnused;					// var_68, unused

	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	char szQuery[2048] = "";			// var_C80
	// 009 (D026): bounded and escaped; on failure return 0 like the ADO error path.
	if (!SqlFormat(szQuery, sizeof(szQuery), " SELECT RNo FROM IPList WHERE IP = '%s' ", SqlLit(lpszIP)))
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
				else
					nCount = pRs->RecordCount;	// here via wrapper 0x10003760 (GetRecordCount)
			}
			else
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
		}
		else
		{
			// Original prints "hrCon Error" when hrConn SUCCEEDS (and likewise for hrRs); preserved.
			DefaultLogPrint("DB open Error \r\n");
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
	}
	catch (_com_error e)	// funclet 0x10018B78: log then return 0 (no Close, only Release via destructor)
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		return 0;
	}
	// D006: original catch (CException *e), funclet 0x10018C13: calls virtual slot 0 of e (omitted), returns 0.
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

	int nRNo;
	if (VT_HAS_VALUE(vRNo))
		nRNo = (long)vRNo;
	else
		nRNo = 0;
	if (nCount > 1)
		DefaultLogPrint("%s is IPList? IP?? \r\n");
	return nRNo;
}

// ===========================================================================
// 0x10018ED0, size 0xA60
// Insert IPChangeLog. From IPAddress1 onward: empty string / 0 writes NULL, otherwise '<value>'.
// EditDate = current time, Note = 'Auto'. Returns 1 if Execute ran, 0 otherwise.
// nFlag (param 19) is only printed in the error log line.
// ===========================================================================
DLLEXPORT int PCInsIPChangeLog(char *lpszUserID, char *lpszMinNum, char *lpszGPCode,
							   char *lpszIPAddress1, char *lpszIPAddress2, char *lpszIPAddress3,
							   char *lpszBonusIP, int nIPCount, int nAddIPCount,
							   char *lpszRegistDay, char *lpszDisuseDay, int nUsePeriod,
							   int nIdx, int nRNo, char *lpszPMNo, char *lpszPPMNo,
							   char *lpszPid, char *lpszFlag, int nFlag)
{
	_ConnectionPtr pConn = NULL;
	char szConnect[1024] = "";		// var_A6C
	int nResult = 0;				// var_3C
	char szQuery[1024] = "";		// var_46C (long SQL query could overflow, as in original)
	char szItem[30] = "";			// var_38

	time_t tNow;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	char szEditDate[512] = "";		// var_66C
	// 009 (D026): every piece is bounded and every string value escaped. bOk turns false at the first
	// piece that does not fit (the original overflowed szItem / szQuery instead); later steps are
	// skipped and the function returns 0, like the ADO error path, before any connection is made.
	bool bOk = SqlFormat(szEditDate, sizeof(szEditDate), "%04d-%02d-%02d %02d:%02d:%02d",
		ptm->tm_year + 1900, ptm->tm_mon + 1, ptm->tm_mday, ptm->tm_hour, ptm->tm_min, ptm->tm_sec);

	bOk = bOk && SqlFormat(szQuery, sizeof(szQuery),
		"insert into IPChangeLog(userid, MinNum,GPCode, IPAddress1, IPAddress2, IPAddress3, BonusIP, IPCount, AddIPCount, RegistDay, DisuseDay,  UsePeriod, Idx, EditDate, RNo, PMNo, PPMNo, Pid, Flag, Note) values('%s','%s','%s',",
		SqlLit(lpszUserID), SqlLit(lpszMinNum), SqlLit(lpszGPCode));

	if (!strcmp(lpszIPAddress1, ""))
		bOk = bOk && SafeCopy(szItem, sizeof(szItem), "NULL,");
	else
		bOk = bOk && SqlFormat(szItem, sizeof(szItem), "'%s',", SqlLit(lpszIPAddress1));
	bOk = bOk && SafeCopy(szQuery + strlen(szQuery), sizeof(szQuery) - strlen(szQuery), szItem);

	if (!strcmp(lpszIPAddress2, ""))
		bOk = bOk && SafeCopy(szItem, sizeof(szItem), "NULL,");
	else
		bOk = bOk && SqlFormat(szItem, sizeof(szItem), "'%s',", SqlLit(lpszIPAddress2));
	bOk = bOk && SafeCopy(szQuery + strlen(szQuery), sizeof(szQuery) - strlen(szQuery), szItem);

	if (!strcmp(lpszIPAddress3, ""))
		bOk = bOk && SafeCopy(szItem, sizeof(szItem), "NULL,");
	else
		bOk = bOk && SqlFormat(szItem, sizeof(szItem), "'%s',", SqlLit(lpszIPAddress3));
	bOk = bOk && SafeCopy(szQuery + strlen(szQuery), sizeof(szQuery) - strlen(szQuery), szItem);

	if (!strcmp(lpszBonusIP, ""))
		bOk = bOk && SafeCopy(szItem, sizeof(szItem), "NULL,");
	else
		bOk = bOk && SqlFormat(szItem, sizeof(szItem), "'%s',", SqlLit(lpszBonusIP));
	bOk = bOk && SafeCopy(szQuery + strlen(szQuery), sizeof(szQuery) - strlen(szQuery), szItem);

	if (nIPCount == 0)
		bOk = bOk && SafeCopy(szItem, sizeof(szItem), "NULL,");
	else
		bOk = bOk && SqlFormat(szItem, sizeof(szItem), "'%d',", nIPCount);
	bOk = bOk && SafeCopy(szQuery + strlen(szQuery), sizeof(szQuery) - strlen(szQuery), szItem);

	if (nAddIPCount == 0)
		bOk = bOk && SafeCopy(szItem, sizeof(szItem), "NULL,");
	else
		bOk = bOk && SqlFormat(szItem, sizeof(szItem), "'%d',", nAddIPCount);
	bOk = bOk && SafeCopy(szQuery + strlen(szQuery), sizeof(szQuery) - strlen(szQuery), szItem);

	if (!strcmp(lpszRegistDay, ""))
		bOk = bOk && SafeCopy(szItem, sizeof(szItem), "NULL,");
	else
		bOk = bOk && SqlFormat(szItem, sizeof(szItem), "'%s',", SqlLit(lpszRegistDay));
	bOk = bOk && SafeCopy(szQuery + strlen(szQuery), sizeof(szQuery) - strlen(szQuery), szItem);

	if (!strcmp(lpszDisuseDay, ""))
		bOk = bOk && SafeCopy(szItem, sizeof(szItem), "NULL,");
	else
		bOk = bOk && SqlFormat(szItem, sizeof(szItem), "'%s',", SqlLit(lpszDisuseDay));
	bOk = bOk && SafeCopy(szQuery + strlen(szQuery), sizeof(szQuery) - strlen(szQuery), szItem);

	if (nUsePeriod == 0)
		bOk = bOk && SafeCopy(szItem, sizeof(szItem), "NULL,");
	else
		bOk = bOk && SqlFormat(szItem, sizeof(szItem), "'%d',", nUsePeriod);
	bOk = bOk && SafeCopy(szQuery + strlen(szQuery), sizeof(szQuery) - strlen(szQuery), szItem);

	if (nIdx == 0)
		bOk = bOk && SafeCopy(szItem, sizeof(szItem), "NULL,");
	else
		bOk = bOk && SqlFormat(szItem, sizeof(szItem), "'%d',", nIdx);
	bOk = bOk && SafeCopy(szQuery + strlen(szQuery), sizeof(szQuery) - strlen(szQuery), szItem);

	bOk = bOk && SqlFormat(szItem, sizeof(szItem), "'%s',", SqlLit(szEditDate));
	bOk = bOk && SafeCopy(szQuery + strlen(szQuery), sizeof(szQuery) - strlen(szQuery), szItem);

	if (nRNo == 0)
		bOk = bOk && SafeCopy(szItem, sizeof(szItem), "NULL,");
	else
		bOk = bOk && SqlFormat(szItem, sizeof(szItem), "'%d',", nRNo);
	bOk = bOk && SafeCopy(szQuery + strlen(szQuery), sizeof(szQuery) - strlen(szQuery), szItem);

	if (!strcmp(lpszPMNo, ""))
		bOk = bOk && SafeCopy(szItem, sizeof(szItem), "NULL,");
	else
		bOk = bOk && SqlFormat(szItem, sizeof(szItem), "'%s',", SqlLit(lpszPMNo));
	bOk = bOk && SafeCopy(szQuery + strlen(szQuery), sizeof(szQuery) - strlen(szQuery), szItem);

	if (!strcmp(lpszPPMNo, ""))
		bOk = bOk && SafeCopy(szItem, sizeof(szItem), "NULL,");
	else
		bOk = bOk && SqlFormat(szItem, sizeof(szItem), "'%s',", SqlLit(lpszPPMNo));
	bOk = bOk && SafeCopy(szQuery + strlen(szQuery), sizeof(szQuery) - strlen(szQuery), szItem);

	if (!strcmp(lpszPid, ""))
		bOk = bOk && SafeCopy(szItem, sizeof(szItem), "NULL,");
	else
		bOk = bOk && SqlFormat(szItem, sizeof(szItem), "'%s',", SqlLit(lpszPid));
	bOk = bOk && SafeCopy(szQuery + strlen(szQuery), sizeof(szQuery) - strlen(szQuery), szItem);

	if (!strcmp(lpszFlag, ""))
		bOk = bOk && SafeCopy(szItem, sizeof(szItem), "NULL,");
	else
		bOk = bOk && SqlFormat(szItem, sizeof(szItem), "'%s',", SqlLit(lpszFlag));
	bOk = bOk && SafeCopy(szQuery + strlen(szQuery), sizeof(szQuery) - strlen(szQuery), szItem);

	bOk = bOk && SafeCopy(szQuery + strlen(szQuery), sizeof(szQuery) - strlen(szQuery), "'Auto')");
	if (!bOk)
		return 0;

	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);

	try
	{
		if (FAILED(pConn.CreateInstance(__uuidof(Connection))))
		{
			DefaultLogPrintf("DB ?? ??E%s %s \r\n", lpszUserID, szQuery);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nResult = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x100198A1
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%d|%s \r\n", lpszUserID, nFlag, szQuery);
	}
	// D006: original catch (CException *e), funclet 0x10019907: calls virtual slot 0 of e (omitted).
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%d|%s \r\n", lpszUserID, nFlag, szQuery);
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return nResult;
}

// ===========================================================================
// 0x10019BD0, size 0x52A
// Add IP to IPList (PMNo, RNo, IP). lpszIPRange is "a.b.c.d" (single IP) or "a.b.c.d-e" (range d..e).
// Returns 1 if connection opened (even for an empty range), 0 otherwise.
// ===========================================================================
DLLEXPORT int PCInsIPList(char *lpszPMNo, int nRNo, char *lpszIPRange, int nFlag)
{
	_ConnectionPtr pConn = NULL;
	char szConnect[1024] = "";		// var_CC8
	char szQuery[2096] = "";		// var_8C8
	char szYear[12] = "";			// var_50 (original 10; Phase 009 Step 3c: "%04d" of an int needs up to 12)
	char szYY[10] = "";				// var_44
	int nResult = 0;				// var_30

	// Current year (last 2 digits in szYY): computed then unused.
	time_t tNow;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	sprintf(szYear, "%04d", ptm->tm_year + 1900);
	strncpy(szYY, szYear + 2, 2);

	char szPrefix[25] = "";			// var_88: "a.b.c"
	// szStart / szEnd: 4 adjacent bytes in original frame (var_24, var_20). Original bug, preserved (D005):
	// an IP part >= 1000 writes 5+ bytes, overflowing szStart into szEnd (and szEnd into next slot). Newer
	// compilers may lay out the stack differently, so loop bounds (atoi) in that case may differ from original.
	// Phase 009 Step 3c: fixed; SplitIPRange refuses a part above 999 and this function returns 0.
	char szStart[4] = "";			// var_24
	char szEnd[4] = "";				// var_20
	szYY[2] = '\0';
	// Original branches on SplitIPRange return value (0x100045A0 returns start != 0 after swap):
	// called at 10019CD7, saved to var_28 at 10019CDC, branched at 10019E91 / 10019F1D.
	int nSplit = SplitIPRange(lpszIPRange, szPrefix, szStart, szEnd);	// var_28
	// Phase 009 Step 3c: SplitIPRange now returns -1 (all outputs "") for a NULL / over-long range, a
	// prefix over 24 characters or a part above 999 (the original overflowed szIP / szPrefix / szStart /
	// szEnd). Stop before connecting and return 0, as when no connection opens.
	if (nSplit < 0)
		return 0;
	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	int nStart = atoi(szStart);		// var_34
	int nEnd = atoi(szEnd);			// var_2C

	try
	{
		if (FAILED(pConn.CreateInstance(__uuidof(Connection))))
		{
			DefaultLogPrintf("DB ?? ??E%s %s \r\n", lpszPMNo, szQuery);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);
			if (pConn->State)
			{
				// 009 (D026): a failed SqlFormat stops like an ADO error would (rows already inserted
				// stay, the rest are skipped) and nResult stays 0; the cleanup below runs.
				bool bSqlOk = true;
				if (nSplit == 0)
				{
					// Single IP: "a.b.c" + "." + end (end = d after swap).
					bSqlOk = SqlFormat(szQuery, sizeof(szQuery), "insert into IPList(PMNo, RNo, IP) values('%s', %d,'%s.%s' )",
						SqlLit(lpszPMNo), nRNo, SqlLit(szPrefix), SqlLit(szEnd));
					if (bSqlOk)
					{
						VARIANT vRecordsAffected;
						VariantInit(&vRecordsAffected);
						pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
				}
				else if (nSplit == 1)
				{
					for (int i = nStart; i <= nEnd; i++)
					{
						DefaultLogPrintf(" i = %d \r\n", i);
						bSqlOk = SqlFormat(szQuery, sizeof(szQuery), "insert into IPList(PMNo, RNo, IP) values('%s', %d,'%s.%d' )",
							SqlLit(lpszPMNo), nRNo, SqlLit(szPrefix), i);
						if (!bSqlOk)
							break;
						VARIANT vRecordsAffected;
						VariantInit(&vRecordsAffected);
						pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
						VariantClear(&vRecordsAffected);
					}
				}
				if (bSqlOk)
					nResult = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x10019FB7
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%d|%s \r\n", lpszPMNo, nFlag, szQuery);
	}
	// D006: original catch (CException *e), funclet 0x1001A023: calls virtual slot 0 of e (omitted).
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%d|%s \r\n", lpszPMNo, nFlag, szQuery);
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return nResult;
}

// ===========================================================================
// 0x1001A250, size 0x437
// DELETE IPList by RNo. Returns 1 if Execute ran, 0 otherwise. nFlag is only printed in error log.
// ===========================================================================
DLLEXPORT int PCDelIPList(int nRNo, int nFlag)
{
	_ConnectionPtr pConn = NULL;
	char szConnect[1024] = "";		// var_470
	char szQuery[2096] = "";		// var_CA0
	char szYear[12] = "";			// var_40 (original 10; Phase 009 Step 3c: "%04d" of an int needs up to 12)
	char szYY[10] = "";				// var_34
	int nResult = 0;				// var_20

	// Current year and two start / end strings copied from PCInsIPList: computed then unused.
	time_t tNow;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	sprintf(szYear, "%04d", ptm->tm_year + 1900);
	strncpy(szYY, szYear + 2, 2);
	char szStart[4] = "";			// var_28
	char szEnd[4] = "";				// var_24
	szYY[2] = '\0';
	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	int nStart = atoi(szStart);
	int nEnd = atoi(szEnd);
	(void)nStart;
	(void)nEnd;

	try
	{
		if (FAILED(pConn.CreateInstance(__uuidof(Connection))))
		{
			DefaultLogPrintf("DB ?? ??E%d %s \r\n", nRNo, szQuery);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);
			// 009 (D026): a failed SqlFormat skips Execute; nResult stays 0 and the cleanup below runs.
			if (pConn->State
				&& SqlFormat(szQuery, sizeof(szQuery), "DELETE FROM IPList  WHERE RNo =%d ", nRNo))
			{
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nResult = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1001A54A
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%d|%d|%s \r\n", nRNo, nFlag, szQuery);
	}
	// D006: original catch (CException *e), funclet 0x1001A5B0: calls virtual slot 0 of e (omitted).
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%d|%d|%s \r\n", nRNo, nFlag, szQuery);
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return nResult;
}

// ===========================================================================
// 0x1001A7A0, size 0x43B
// DELETE RegIPAddress by userid, RNo. Returns 1 if Execute ran, 0 otherwise. nFlag is only printed in error log.
// ===========================================================================
DLLEXPORT int PCDelRegIP(char *lpszUserID, int nRNo, int nFlag)
{
	_ConnectionPtr pConn = NULL;
	char szConnect[1024] = "";		// var_470
	char szQuery[2096] = "";		// var_CA0
	char szYear[12] = "";			// var_40 (original 10; Phase 009 Step 3c: "%04d" of an int needs up to 12)
	char szYY[10] = "";				// var_34
	int nResult = 0;				// var_20

	// Current year and two start / end strings copied from PCInsIPList: computed then unused.
	time_t tNow;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	sprintf(szYear, "%04d", ptm->tm_year + 1900);
	strncpy(szYY, szYear + 2, 2);
	char szStart[4] = "";			// var_28
	char szEnd[4] = "";				// var_24
	szYY[2] = '\0';
	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	int nStart = atoi(szStart);
	int nEnd = atoi(szEnd);
	(void)nStart;
	(void)nEnd;

	try
	{
		if (FAILED(pConn.CreateInstance(__uuidof(Connection))))
		{
			DefaultLogPrintf("DB ?? ??E%s %s \r\n", lpszUserID, szQuery);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);
			// 009 (D026): a failed SqlFormat skips Execute; nResult stays 0 and the cleanup below runs.
			if (pConn->State
				&& SqlFormat(szQuery, sizeof(szQuery), "DELETE FROM RegIPAddress  WHERE userid='%s' AND RNo =%d ", SqlLit(lpszUserID), nRNo))
			{
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nResult = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1001AA9E
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%d|%s \r\n", lpszUserID, nFlag, szQuery);
	}
	// D006: original catch (CException *e), funclet 0x1001AB04: calls virtual slot 0 of e (omitted).
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%d|%s \r\n", lpszUserID, nFlag, szQuery);
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return nResult;
}

// ===========================================================================
// 0x1001ACF0, size 0x43B
// UPDATE RegIPAddress SET Active='1' by userid, RNo. Returns 1 if Execute ran, 0 otherwise.
// nFlag is only printed in error log.
// ===========================================================================
DLLEXPORT int PCUPDateRegIP(char *lpszUserID, int nRNo, int nFlag)
{
	_ConnectionPtr pConn = NULL;
	char szConnect[1024] = "";		// var_470
	char szQuery[2096] = "";		// var_CA0
	char szYear[12] = "";			// var_40 (original 10; Phase 009 Step 3c: "%04d" of an int needs up to 12)
	char szYY[10] = "";				// var_34
	int nResult = 0;				// var_20

	// Current year and two start / end strings copied from PCInsIPList: computed then unused.
	time_t tNow;
	time(&tNow);
	struct tm *ptm = localtime(&tNow);
	sprintf(szYear, "%04d", ptm->tm_year + 1900);
	strncpy(szYY, szYear + 2, 2);
	char szStart[4] = "";			// var_28
	char szEnd[4] = "";				// var_24
	szYY[2] = '\0';
	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	int nStart = atoi(szStart);
	int nEnd = atoi(szEnd);
	(void)nStart;
	(void)nEnd;

	try
	{
		if (FAILED(pConn.CreateInstance(__uuidof(Connection))))
		{
			DefaultLogPrintf("DB ?? ??E%s %s \r\n", lpszUserID, szQuery);
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);
			// 009 (D026): a failed SqlFormat skips Execute; nResult stays 0 and the cleanup below runs.
			if (pConn->State
				&& SqlFormat(szQuery, sizeof(szQuery), "UPDATE RegIPAddress  SET Active='1' WHERE userid='%s'  AND RNo =%d ", SqlLit(lpszUserID), nRNo))
			{
				VARIANT vRecordsAffected;
				VariantInit(&vRecordsAffected);
				pConn->Execute(szQuery, &vRecordsAffected, adCmdText);
				VariantClear(&vRecordsAffected);
				nResult = 1;
			}
		}
	}
	catch (_com_error e)	// funclet 0x1001AFEE
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		BillingDBErrorPrintf("%s|%d|%s \r\n", lpszUserID, nFlag, szQuery);
	}
	// D006: original catch (CException *e), funclet 0x1001B054: calls virtual slot 0 of e (omitted).
	catch (std::bad_alloc &)
	{
		BillingDBErrorPrintf("%s|%d|%s \r\n", lpszUserID, nFlag, szQuery);
	}

	if (pConn)
	{
		if (pConn->State)
			pConn->Close();
		pConn.Release();
	}
	return nResult;
}

// ===========================================================================
// 0x1001B240, size 0x1321
// Event (Event table, Active='1') for IP. Reads 11 columns but uses only ENo (StartDay converted
// to time_t and discarded). Returns ENo if exactly 1 row, 0 if none / ADO error.
// ===========================================================================
DLLEXPORT int SearchEvent(char *lpszIP)
{
	_ConnectionPtr pConn = NULL;		// var_24
	_RecordsetPtr pRs = NULL;			// var_1C
	char szConnect[1024] = "";			// var_534
	int bFound = 0;						// var_20
	// Declaration order matches original VariantInit order (= destructor order).
	_variant_t vENo;					// var_64
	_variant_t vEventCode;				// var_A4
	_variant_t vAppCode;				// var_F4
	_variant_t vAccMethod;				// var_84
	_variant_t vPGCode;					// var_B4
	_variant_t vUserGubun;				// var_94
	_variant_t vPayGubun;				// var_C4
	_variant_t vUsePeriod;				// var_E4
	_variant_t vPeriodUnit;				// var_74
	_variant_t vStartDay;				// var_54
	_variant_t vEndDay;					// var_D4

	sprintf(szConnect, DbConnFmt(g_szPCDBIP), g_szPCDBName, g_szPCDBIP);
	char szQuery[2048] = "";			// var_D34
	// 009 (D026): bounded and escaped; on failure return 0 like the ADO error path.
	if (!SqlFormat(szQuery, sizeof(szQuery),
		" SELECT ENo, EventCode, AppCode, AccMethod, PGCode, UserGubun,  PayGubun, UsePeriod, PeriodUnit, StartDay, EndDay FROM  Event  WHERE IP = '%s' AND Active='1' ",
		SqlLit(lpszIP)))
		return 0;

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (FAILED(hrConn) || FAILED(hrRs))
		{
			// Original prints "hrCon Error" when hrConn SUCCEEDS (and likewise for hrRs); preserved.
			DefaultLogPrint("DB open Error \r\n");
			if (SUCCEEDED(hrConn))
				DefaultLogPrint("DB open hrCon Error \r\n");
			if (SUCCEEDED(hrRs))
				DefaultLogPrint("DB open hrRs Error \r\n");
		}
		else
		{
			pConn->CursorLocation = adUseServer;	// original pushes 2
			pConn->CommandTimeout = g_nCommandTimeout;
			pConn->Open(szConnect, g_szPCDBID, g_szPCDBPWD, adConnectUnspecified);
			if (!pConn->State)
			{
				DefaultLogPrint("DB Close Error\r\n");
			}
			else
			{
				pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);
				if (pRs->RecordCount == 1)
				{
					vENo        = pRs->Fields->GetItem("ENo")->Value;
					vEventCode  = pRs->Fields->GetItem("EventCode")->Value;
					vAppCode    = pRs->Fields->GetItem("AppCode")->Value;
					vAccMethod  = pRs->Fields->GetItem("AccMethod")->Value;
					vPGCode     = pRs->Fields->GetItem("PGCode")->Value;
					vUserGubun  = pRs->Fields->GetItem("UserGubun")->Value;
					vPayGubun   = pRs->Fields->GetItem("PayGubun")->Value;
					vUsePeriod  = pRs->Fields->GetItem("UsePeriod")->Value;
					vPeriodUnit = pRs->Fields->GetItem("PeriodUnit")->Value;
					vStartDay   = pRs->Fields->GetItem("StartDay")->Value;
					vEndDay     = pRs->Fields->GetItem("EndDay")->Value;
					bFound = 1;
				}
				else
				{
					bFound = 0;
				}
			}
		}
	}
	catch (_com_error e)	// funclet 0x1001C28C: log then return 0 (no Close, only Release via destructor)
	{
		DefaultLogPrintf("DB Error %s %s\r\n", (const char *)e.Description(), szQuery);
		return 0;
	}
	// D006: original catch (CException *e), funclet 0x1001C400: calls virtual slot 0 of e (omitted), returns 0.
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

	int nENo;
	if (VT_HAS_VALUE(vENo))
		nENo = (long)vENo;
	else
		nENo = 0;

	// StartDay: convert to time_t and discard result.
	// UNCERTAIN: original only assigns 6 fields of tm; tm_isdst / tm_wday / tm_yday uninitialized.
	if (VT_HAS_VALUE(vStartDay) && bFound)
	{
		SYSTEMTIME stTime;
		struct tm tmTime;
		VariantTimeToSystemTime(vStartDay.date, &stTime);
		tmTime.tm_year = stTime.wYear - 1900;
		tmTime.tm_mon = stTime.wMonth - 1;
		tmTime.tm_mday = stTime.wDay;
		tmTime.tm_hour = stTime.wHour;
		tmTime.tm_min = stTime.wMinute;
		tmTime.tm_sec = stTime.wSecond;
		mktime(&tmTime);
	}
	return nENo;
}
