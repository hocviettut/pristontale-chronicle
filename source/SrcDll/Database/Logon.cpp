// Logon.cpp - group G6a: SQLLogon, PCSearchReserv
// Reconstructed from server/Database.dll (VC7) per re/dump/Database/funcs, 2026-12-10.
// Faithful reconstruction: preserves original behavior, including bugs. Fixes will be done in a later step.
#include "DatabaseDll.h"
#include "../../Shared/SqlSafe.h"

// Original checks "has value" with two comparisons: vt != VT_NULL then vt != VT_EMPTY.
#define VT_HAS_VALUE(v)		((v).vt != VT_NULL && (v).vt != VT_EMPTY)

// Phase 009 Step 3 (K025): sizes World.exe gives SQLLogon. lpszGPCode is szGPCode[16] at its only call
// site (OnSever.cpp:27117); s_guid is szGuid[128]. AccountDB GameUser: userid varchar(32), Passwd
// varchar(32), ServerName varchar(50), Channel varchar(50).
#define SQLLOGON_GPCODE_OUT		16
#define SQLLOGON_USERID_MAX		32

// Phase 009 Step 3: password and server-name compare. The original used lstrcmpiA, which compares by the
// user's locale rules: on code page 1252 it ignores 0xAD (soft hyphen) anywhere and treats e.g. "ss" and
// 0xDF as equal, so an empty stored password matched the client password "\xAD". Kept: case-insensitive
// for ASCII letters (players may rely on it); every other byte must be equal. No collation is involved.
// Phase 009 Step 3c: on a DBCS code page (K024) the byte after a CP_ACP lead byte is a trail byte that
// may lie in 'A'-'Z' / 'a'-'z'; it is compared exactly, so two different double-byte characters never
// match. Both strings are walked in step (a lead byte must be equal on both sides to continue).
static int AsciiCaseEqual(const char *a, const char *b)
{
	for (;; ++a, ++b)
	{
		unsigned char ca = (unsigned char)*a, cb = (unsigned char)*b;
		if (ca == cb && ca != '\0' && IsDBCSLeadByte(ca))
		{
			++a, ++b;
			if (*a != *b)
				return 0;
			if (*a == '\0')
				return 1;
			continue;
		}
		if (ca >= 'A' && ca <= 'Z')
			ca = (unsigned char)(ca - 'A' + 'a');
		if (cb >= 'A' && cb <= 'Z')
			cb = (unsigned char)(cb - 'A' + 'a');
		if (ca != cb)
			return 0;
		if (ca == '\0')
			return 1;
	}
}

// ===========================================================================
// 0x10036E60, size 0x3F26
// Login: read GameUser row, compare password, check block / delete / server,
// compute billing package and PC bang, generate session GUID, log game entry.
// Returns: 1 success
//          0 connection error / ADO error / no row (RecordCount != 1)
//         -1 empty userid, or userid column NULL
//         -2 empty password, or wrong password; phase 009: Passwd column NULL, or longer than 32
//          0 phase 009 also: userid longer than 32 (no SQL sent), Channel longer than 50, or a GPCode
//            longer than 15 for World's buffer
//         -3 BlockChk = 1
//         -8 DelChk = 1
//         -4 inuse = 1 and DB ServerName differs from this server
//         -5 expired, failed to get new package; or PCSearchIP returns -5
//         -6 PCSearchIP returns -6
// ===========================================================================
DLLEXPORT int SQLLogon(char *lpszPID, char *lpszPWD, char *lpszIP, char *lpszGPCode,
					   char *lpszDisuseDay, char *lpszUsePeriod, char *s_guid,
					   char *lpszPCRNo, char *lpszGubunCode)
{
	// Output parameter is typed char*, but original writes 4 bytes (32-bit time_t / int).
	time_t *pDisuseDay = (time_t *)lpszDisuseDay;
	int *pUsePeriod = (int *)lpszUsePeriod;
	int *pPCRNo = (int *)lpszPCRNo;
	int *pGubunCode = (int *)lpszGubunCode;

	CoInitialize(NULL);

	_ConnectionPtr pConn = NULL;
	_RecordsetPtr pRs = NULL;
	int bUserOK = 0;			// var_44: row read and valid
	int nUsePeriod = 0;			// var_40

	// Declaration order matches VariantInit order in original (= destructor order).
	_variant_t vUserid;			// column 0
	_variant_t vPasswd;			// column 1
	_variant_t vRegistDay;		// column 4
	_variant_t vDisuseDay;		// column 5
	_variant_t vUsePeriod;		// column 6
	_variant_t vGameCode;		// column 2
	_variant_t vGPCode;			// column 3
	_variant_t vCredit;			// column 7
	_variant_t vEventChk;		// column 9
	_variant_t vSelectChk;		// column 8
	_variant_t vBlockChk;		// column 10
	_variant_t vInuse;			// column 11
	_variant_t vDelChk;			// column 12
	_variant_t vServerName;		// column 13
	_variant_t vEditDay;		// column 14
	_variant_t vRNo;			// column 15
	_variant_t vSNo;			// column 16
	_variant_t vUnused1;		// unused
	_variant_t vUnused2;		// unused
	_variant_t vUnused3;		// unused
	_variant_t vChannel;		// column 17
	_variant_t vBNum;			// column 18
	// Confirmed (005-05): original also reassigns vt = VT_EMPTY for all 22 variables right after
	// (0x10036FE1-0x1003706E; redundant, no behavior change).

	// Phase 009 Step 3: buffers that take DB columns are sized from the column (+1 for the NUL) and
	// filled with SafeCopy; the original's szPasswd[12] / szDBServerName[12] overflowed on a password or
	// server name longer than 11 characters, and szChannel[50] on a 50-character channel.
	char szChannel[51] = "";		// var_23C (original 50)
	char szQuery[2048] = "";		// var_1578
	char szConnect[1024] = "";		// var_D78
	char szPasswd[33] = "";			// var_1D4 (original 12)
	char szDBServerName[51] = "";	// var_208 (original 12)
	int bOutTooLong = 0;			// phase 009: a value did not fit lpszGPCode (World's szGPCode[16])
	char szTable[50] = "";			// var_428
	char szPCGPCode[20] = "";		// var_1E8
	char szPCDisuseDay[20] = "";	// var_1FC
	char szPCUsePeriod[24] = "";	// var_254
	char szServerName[52] = "";		// var_3F4 (original 50; phase 009: g_szServerName is 52)

	strcpy(lpszGPCode, "0");
	*pDisuseDay = 0;
	*pUsePeriod = 0;
	*pPCRNo = 0;
	strcpy(s_guid, "0");

	char szPCRNo[12] = "";			// var_1C8 (original 10; phase 009: an int as text needs up to 12)
	char szPCInfo[25] = "";			// var_3C0
	int nGPType = 0;				// var_48: 0 'U', 1 'T', 2 'F'/other, 3 'O'
	int bPCRoom = 0;				// var_12C

	*pGubunCode = 32;

	GetServerName(szServerName);
	GetGameUserTable(lpszPID, szTable);

	if (!strcmp(lpszPID, ""))
	{
		CoUninitialize();
		return -1;
	}

	if (!strcmp(lpszPWD, ""))
	{
		CoUninitialize();
		return -2;
	}

	// Phase 009 Step 3: a userid longer than the column cannot name an account; refuse it before any SQL
	// with 0, the value the original returns when the SELECT finds no row (only the SQL is saved). World.exe
	// does not bound the packet field (K025), so up to ~68 characters can arrive here; 0 is a refusal for
	// World.exe (never -5 or 1, K025). An overlong password needs no check here: no buffer holds it, and it
	// cannot equal a varchar(32) column, so it fails the compare below with -2 as in the original.
	if (strnlen(lpszPID, SQLLOGON_USERID_MAX + 1) > SQLLOGON_USERID_MAX)
	{
		DefaultLogPrintf("SQLLogon: userid longer than %d refused\r\n", SQLLOGON_USERID_MAX);
		CoUninitialize();
		return 0;
	}

#if 0
	// Original backdoor: passwordless login. Removed for security 2026-12-10.
	// 0x10037653 called 0x10004060 (thunk sub_100013D4) with (lpszPWD, lpszIP):
	// first parameter is the PASSWORD typed by the player, not userid. Ran before DB lookup,
	// so any userid could log in if IP was a fixed IP (details kept local only, K005) and password was in a fixed list.
	// Original block: set fixed GPCode, *pDisuseDay = now + 36000, UsePeriod = PCRNo = 0,
	// Gubun = 32, fixed s_guid; called SetStartDayTime2, GameOnOut (log game entry);
	// CoUninitialize; return 1.
	if (IsDevBypassLogin(lpszPWD, lpszIP))
	{
		CoUninitialize();
		return 1;
	}
#endif

	// Original also pushed g_szAccountIP though format string had only one %s; now Data Source (D014, see DatabaseDll.h).
	sprintf(szConnect, DbConnFmt(g_szAccountIP), g_szAccountDBName, g_szAccountIP);
	// Phase 009: szTable comes from GetGameUserTable (fixed set, may hold [0GameUser]): not SqlIdent.
	// A rejected query fails the login like a DB error: out values are already reset above.
	if (!SqlFormat(szQuery, sizeof(szQuery),
		"SELECT userid, Passwd, GameCode, GPCode, RegistDay, DisuseDay,  UsePeriod, Credit, SelectChk, EventChk, BlockChk, inuse, DelChk, ServerName, EditDay, RNo, SNo, Channel, BNum FROM %s WHERE userid = '%s' ",
		szTable, SqlLit(lpszPID)))
	{
		CoUninitialize();
		return 0;
	}

	try
	{
		HRESULT hrConn = pConn.CreateInstance(__uuidof(Connection));
		HRESULT hrRs = pRs.CreateInstance(__uuidof(Recordset));
		if (FAILED(hrConn) || FAILED(hrRs))
		{
			if (pRs)
			{
				if (pRs->State == adStateOpen)
					pRs->Close();
				pRs.Release();
			}
			BillingDBErrorPrint("DB ERROR DB Connection Error.\r\n");
			CoUninitialize();
			return 0;
		}

		pConn->CursorLocation = adUseServer;	// original pushes 2
		pConn->CommandTimeout = g_nCommandTimeout;
		pConn->Open(szConnect, g_szAccountID, g_szAccountDBPWD, adConnectUnspecified);

		if (pConn->State == adStateClosed)
		{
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
			BillingDBErrorPrint("DB ERROR DB open Error.\r\n");
			CoUninitialize();
			return 0;
		}

		pRs->Open(szQuery, _variant_t((IDispatch *)pConn, true), adOpenStatic, adLockReadOnly, adCmdText);

		if (pRs->RecordCount == 1)
		{
			vUserid     = pRs->Fields->GetItem((long)0)->Value;
			vPasswd     = pRs->Fields->GetItem((long)1)->Value;
			vGameCode   = pRs->Fields->GetItem((long)2)->Value;
			vGPCode     = pRs->Fields->GetItem((long)3)->Value;
			vRegistDay  = pRs->Fields->GetItem((long)4)->Value;
			vDisuseDay  = pRs->Fields->GetItem((long)5)->Value;
			vUsePeriod  = pRs->Fields->GetItem((long)6)->Value;
			vCredit     = pRs->Fields->GetItem((long)7)->Value;
			vSelectChk  = pRs->Fields->GetItem((long)8)->Value;
			vEventChk   = pRs->Fields->GetItem((long)9)->Value;
			vBlockChk   = pRs->Fields->GetItem((long)10)->Value;
			vInuse      = pRs->Fields->GetItem((long)11)->Value;
			vDelChk     = pRs->Fields->GetItem((long)12)->Value;
			vServerName = pRs->Fields->GetItem((long)13)->Value;
			vEditDay    = pRs->Fields->GetItem((long)14)->Value;
			vRNo        = pRs->Fields->GetItem((long)15)->Value;
			vSNo        = pRs->Fields->GetItem((long)16)->Value;
			vChannel    = pRs->Fields->GetItem((long)17)->Value;
			vBNum       = pRs->Fields->GetItem((long)18)->Value;
			bUserOK = 1;
		}
	}
	catch (_com_error e)	// FuncInfo: catch by value (adj 0), handler calls ~_com_error
	{
		DefaultLogPrintf("%s's DB Error %s %s\r\n", lpszPID, (const char *)e.Description(), szQuery);
		strcpy(lpszGPCode, "0");
		*pDisuseDay = 0;
		*pUsePeriod = 0;
		*pPCRNo = 0;
		strcpy(s_guid, "0");
		bUserOK = 0;
	}
	// D006: original catch (CException *e) (MFC70), funclet 0x10038CED. Original calls virtual
	// slot 0 of e (CObject::GetRuntimeClass), discards result, no Delete(): omit that call.
	catch (std::bad_alloc &)
	{
		DefaultLogPrintf("%s's  DB Error\r\n", lpszPID);
		strcpy(lpszGPCode, "0");
		*pDisuseDay = 0;
		*pUsePeriod = 0;
		*pPCRNo = 0;
		strcpy(s_guid, "0");
		bUserOK = 0;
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

	if (!bUserOK)
	{
		CoUninitialize();
		return 0;
	}

	// Read but unused (compiler keeps operator long call).
	long nEventChk = 0;
	if (VT_HAS_VALUE(vEventChk))
		nEventChk = (long)vEventChk;

	if (VT_HAS_VALUE(vBlockChk) && (long)vBlockChk == 1)
	{
		*pDisuseDay = 0;
		*pUsePeriod = 0;
		*pPCRNo = 0;
		strcpy(s_guid, "0");
		strcpy(lpszGPCode, "0");
		CoUninitialize();
		return -3;
	}

	if (VT_HAS_VALUE(vDelChk) && (long)vDelChk == 1)
	{
		*pDisuseDay = 0;
		*pUsePeriod = 0;
		*pPCRNo = 0;
		strcpy(s_guid, "0");
		strcpy(lpszGPCode, "0");
		CoUninitialize();
		return -8;
	}

	if (!VT_HAS_VALUE(vUserid))
	{
		*pDisuseDay = 0;
		*pUsePeriod = 0;
		*pPCRNo = 0;
		strcpy(s_guid, "0");
		strcpy(lpszGPCode, "0");
		CoUninitialize();
		return -1;
	}

	// Phase 009 Step 3: a NULL Passwd column fails the login with -2 (wrong password). The original only
	// cleared bUserOK and went on to the billing branch, which returns 1 or -5; World.exe turns -5 into a
	// successful login (K025), so any password logged in to such an account. The stored password is now
	// compared at full length (the original's szPasswd[12] overflowed past 11 characters), with
	// AsciiCaseEqual instead of lstrcmpiA (see there), and a stored password that is empty after
	// TrimString is refused (the client cannot send an empty one, line above, but "\xAD" matched it).
	// Kept from the original: TrimString on the stored value; case-insensitive for ASCII letters.
	{
		int bPasswdOK = 0;
		if (VT_HAS_VALUE(vPasswd))
		{
			_bstr_t bstrPasswd = vPasswd;
			const char *pszStored = (const char *)bstrPasswd;
			if (pszStored == NULL)
			{
				DefaultLogPrintf("SQLLogon: %s's password is missing, login refused\r\n", lpszPID);
			}
			else if (!SafeCopy(szPasswd, sizeof(szPasswd), pszStored))
			{
				DefaultLogPrintf("SQLLogon: %s's stored password longer than %d refused\r\n", lpszPID,
					(int)sizeof(szPasswd) - 1);
			}
			else
			{
				TrimString(szPasswd);
				if (szPasswd[0] == '\0')
					DefaultLogPrintf("SQLLogon: %s's stored password is empty, login refused\r\n", lpszPID);
				else
					bPasswdOK = AsciiCaseEqual(szPasswd, lpszPWD);	// ASCII case-insensitive compare
			}
		}
		else
		{
			DefaultLogPrintf("SQLLogon: %s's password is NULL, login refused\r\n", lpszPID);
		}
		if (!bPasswdOK)
		{
			*pDisuseDay = 0;
			*pUsePeriod = 0;
			*pPCRNo = 0;
			strcpy(s_guid, "0");
			strcpy(lpszGPCode, "0");
			CoUninitialize();
			return -2;
		}
	}

	if (VT_HAS_VALUE(vInuse) && bUserOK && (long)vInuse == 1 && VT_HAS_VALUE(vServerName))
	{
		_bstr_t bstrServer = vServerName;
		// Phase 009: a server name that does not fit counts as "logged in on another server" (-4); compared
		// with AsciiCaseEqual like the password (lstrcmpiA ignored bytes such as 0xAD).
		if (!SafeCopy(szDBServerName, sizeof(szDBServerName), (const char *)bstrServer)
			|| !AsciiCaseEqual(szServerName, szDBServerName))
		{
			*pDisuseDay = 0;
			*pUsePeriod = 0;
			*pPCRNo = 0;
			strcpy(s_guid, "0");
			strcpy(lpszGPCode, "0");
			CoUninitialize();
			return -4;
		}
	}

	int bChannel;					// var_18
	if (VT_HAS_VALUE(vChannel) && bUserOK)
	{
		bChannel = 1;
		_bstr_t bstrChannel = vChannel;
		// Phase 009: a channel that does not fit fails the login like a DB error (0); out values reset.
		if (!SafeCopy(szChannel, sizeof(szChannel), (const char *)bstrChannel))
		{
			DefaultLogPrintf("SQLLogon: %s's channel missing or longer than %d refused\r\n", lpszPID,
				(int)sizeof(szChannel) - 1);
			*pDisuseDay = 0;
			*pUsePeriod = 0;
			*pPCRNo = 0;
			strcpy(s_guid, "0");
			strcpy(lpszGPCode, "0");
			CoUninitialize();
			return 0;
		}
	}
	else
	{
		bChannel = 0;
	}

	// Read but unused.
	long nBNum = 0;
	if (VT_HAS_VALUE(vBNum) && bUserOK)
		nBNum = (long)vBNum;

	// Single tm variable shared for RegistDay and DisuseDay (same stack slot in original).
	// Confirmed (005-05): original only assigns 6 fields (0x10039BAA-0x10039BDC,
	// 0x10039E2F-0x10039E61); tm_isdst / tm_wday / tm_yday uninitialized
	// (normalized after the first mktime call).
	struct tm tmTime;
	SYSTEMTIME stTime;

	// RegistDay: convert to time_t then discard result.
	if (VT_HAS_VALUE(vRegistDay) && bUserOK)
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

	char szGPCode[1024] = "";		// var_978
	if (VT_HAS_VALUE(vGPCode) && bUserOK)
	{
		_bstr_t bstrGPCode = vGPCode;
		// Phase 009: bounded copies. The out buffer is World's szGPCode[16] (K025); a value that does not
		// fit (or a missing string) fails the login with 0 here, before any billing write, like the
		// Channel check. szGPCode keeps the original 1024 bytes.
		if (!SafeCopy(szGPCode, sizeof(szGPCode), (const char *)bstrGPCode)
			|| !SafeCopy(lpszGPCode, SQLLOGON_GPCODE_OUT, (const char *)bstrGPCode))	// copy untrimmed string
		{
			DefaultLogPrintf("SQLLogon: %s's GPCode missing or longer than %d refused\r\n", lpszPID,
				SQLLOGON_GPCODE_OUT - 1);
			*pDisuseDay = 0;
			*pUsePeriod = 0;
			*pPCRNo = 0;
			strcpy(s_guid, "0");
			strcpy(lpszGPCode, "0");
			CoUninitialize();
			return 0;
		}
		TrimString(szGPCode);
		if (strlen(szGPCode) >= 6)
		{
			switch (szGPCode[5])
			{
			case 'U':
				nGPType = 0;
				break;
			case 'T':
				nGPType = 1;
				g_nTimeGPCode = 1;
				if (VT_HAS_VALUE(vUsePeriod))
					nUsePeriod = (long)vUsePeriod;
				else
					nUsePeriod = 0;
				break;
			case 'F':
				nGPType = 2;
				if (VT_HAS_VALUE(vUsePeriod))
					nUsePeriod = (long)vUsePeriod;
				else
					nUsePeriod = 0;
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
			bUserOK = 0;
		}
	}

	// Active package (GetBillingNum type 1)
	char szOldGPCode[50] = "";		// var_45C
	char szOldStartDay[50] = "";	// var_490
	char szOldEndDay[50] = "";		// var_4C4
	char szOldPMNo[BILLING_PMNO_BUF] = "";		// var_4F8 (original 50; phase 009: EXTERNAL_ID varchar(128))
	// New package (GetBillingNum type 3)
	char szNewGPCode[50] = "";		// var_288
	char szNewStartDay[50] = "";	// var_35C
	char szNewEndDay[50] = "";		// var_328
	char szNewLeftTime[50] = "";	// var_394
	char szNewPMNo[BILLING_PMNO_BUF] = "";		// var_2F4 (original 50; phase 009: EXTERNAL_ID varchar(128))
	char szOldChargeForm[2] = "";	// var_22 (2 byte)
	char szNewChargeForm[2] = "";	// var_3C (2 byte)

	int nRet;
	int nBillingNum;				// var_24 / var_40 in original

	if (VT_HAS_VALUE(vDisuseDay) && bUserOK)
	{
		VariantTimeToSystemTime(vDisuseDay.date, &stTime);
		tmTime.tm_year = stTime.wYear - 1900;
		tmTime.tm_mon = stTime.wMonth - 1;
		tmTime.tm_mday = stTime.wDay;
		tmTime.tm_hour = stTime.wHour;
		tmTime.tm_min = stTime.wMinute;
		tmTime.tm_sec = stTime.wSecond;
		time_t tDisuseDay = mktime(&tmTime);
		time_t tCur = 0;
		time(&tCur);

		if (tDisuseDay < tCur)
		{
			// Expired: close old package, open new package.
			bUserOK = 0;
			if (bChannel > 0)
			{
				// Confirmed (005-05): args 5 and 7 are both szOldStartDay (original pushes the same
				// var_490 buffer at 0x10039EB2 and 0x10039EA4).
				int nOldBillingNum = GetBillingNum(lpszPID, szChannel, 1, szOldGPCode, szOldStartDay,
					szOldEndDay, szOldStartDay, szOldChargeForm, szOldPMNo);
				if (nOldBillingNum > 0)
				{
					SetBilling(lpszPID, szChannel, nOldBillingNum, szOldGPCode, 2);
					SetBillingLog(nOldBillingNum, szChannel, lpszPID, "GameServer", "02", "JungUseEnd");
				}
				nBillingNum = GetBillingNum(lpszPID, szChannel, 3, szNewGPCode, szNewStartDay,
					szNewEndDay, szNewLeftTime, szNewChargeForm, szNewPMNo);
				if (nBillingNum < 0)
				{
					Sleep(500);
					nBillingNum = GetBillingNum(lpszPID, szChannel, 3, szNewGPCode, szNewStartDay,
						szNewEndDay, szNewLeftTime, szNewChargeForm, szNewPMNo);
				}
				// Phase 009: a package GPCode that cannot fit World's szGPCode[16] is not used (no SetBilling etc.);
				// bOutTooLong then fails the login with 0 below (the -5 set on this path is not returned).
				if (nBillingNum > 0 && strlen(szNewGPCode) >= SQLLOGON_GPCODE_OUT)
				{
					bOutTooLong = 1;
					nBillingNum = 0;
				}
				if (nBillingNum > 0)
				{
					SetGameUserGPCode(lpszPID, szChannel, nBillingNum, szNewGPCode,
						atol(szNewStartDay), atol(szNewEndDay), atoi(szNewLeftTime), 1);
					if (!strcmp(szNewPMNo, "0"))
						SetPersonalMember(lpszPID, szChannel, nBillingNum, szNewPMNo, 0);
					else
						SetPersonalMember(lpszPID, szChannel, nBillingNum, szNewPMNo, 1);
					SetBilling(lpszPID, szChannel, nBillingNum, szNewGPCode, 1);
					SetBillingLog(nBillingNum, szChannel, lpszPID, "GameServer", "01", "JungUseStart");
					*pDisuseDay = atol(szNewEndDay);
					*pUsePeriod = 0;
					*pPCRNo = 0;
					if (!SafeCopy(lpszGPCode, SQLLOGON_GPCODE_OUT, szNewGPCode))
						bOutTooLong = 1;
					nRet = 1;
				}
				else
				{
					*pDisuseDay = 0;
					*pUsePeriod = 0;
					*pPCRNo = 0;
					strcpy(s_guid, "0");
					strcpy(lpszGPCode, "0");
					nRet = -5;
				}
			}
			else if (SearchChannelDetail(lpszPID, szChannel) > 0)
			{
				nBillingNum = GetBillingNum(lpszPID, szChannel, 3, szNewGPCode, szNewStartDay,
					szNewEndDay, szNewLeftTime, szNewChargeForm, szNewPMNo);
				DefaultLogPrintf("GetBillingNum %d %s %s %s %s %s %s\r\n", nBillingNum, szChannel,
					szNewGPCode, szNewStartDay, szNewEndDay, szNewChargeForm, szNewPMNo);
				// Phase 009: a package GPCode that cannot fit World's szGPCode[16] is not used (no SetBilling etc.);
				// bOutTooLong then fails the login with 0 below (the -5 set on this path is not returned).
				if (nBillingNum > 0 && strlen(szNewGPCode) >= SQLLOGON_GPCODE_OUT)
				{
					bOutTooLong = 1;
					nBillingNum = 0;
				}
				if (nBillingNum > 0)
				{
					SetBilling(lpszPID, szChannel, nBillingNum, szNewGPCode, 1);
					SetBillingLog(nBillingNum, szChannel, lpszPID, "GameServer", "01", "JungUseStart");
					SetGameUserGPCode(lpszPID, szChannel, nBillingNum, szNewGPCode,
						atol(szNewStartDay), atol(szNewEndDay), atoi(szNewLeftTime), 1);
					SetPersonalMember(lpszPID, szChannel, nBillingNum, szNewPMNo, strcmp(szNewPMNo, "0") != 0);
					*pDisuseDay = atol(szNewEndDay);
					*pUsePeriod = 0;
					*pPCRNo = 0;
					if (!SafeCopy(lpszGPCode, SQLLOGON_GPCODE_OUT, szNewGPCode))
						bOutTooLong = 1;
					nRet = 1;
				}
				else
				{
					*pDisuseDay = 0;
					*pUsePeriod = 0;
					*pPCRNo = 0;
					strcpy(s_guid, "0");
					strcpy(lpszGPCode, "0");
					nRet = -5;
				}
			}
			else
			{
				*pDisuseDay = 0;
				*pUsePeriod = 0;
				*pPCRNo = 0;
				strcpy(s_guid, "0");
				strcpy(lpszGPCode, "0");
				nRet = -5;
			}
		}
		else
		{
			// Still valid.
			*pDisuseDay = tDisuseDay;
			*pUsePeriod = nUsePeriod;
			*pPCRNo = 0;
			bUserOK = 1;
			nRet = 1;
		}
	}
	else
	{
		// No DisuseDay (or deleted flag): look up channel then get new package.
		char szChannel2[50] = "";	// var_2C0
		if (SearchChannelDetail(lpszPID, szChannel2) > 0)
		{
			nBillingNum = GetBillingNum(lpszPID, szChannel2, 3, szNewGPCode, szNewStartDay,
				szNewEndDay, szNewLeftTime, szNewChargeForm, szNewPMNo);
			DefaultLogPrintf("GetBillingNum %d %s %s %s %s %s %s\r\n", nBillingNum, szChannel2,
				szNewGPCode, szNewStartDay, szNewEndDay, szNewChargeForm, szNewPMNo);
			// Phase 009: a package GPCode that cannot fit World's szGPCode[16] is not used (no SetBilling etc.);
			// bOutTooLong then fails the login with 0 below (the -5 set on this path is not returned).
			if (nBillingNum > 0 && strlen(szNewGPCode) >= SQLLOGON_GPCODE_OUT)
			{
				bOutTooLong = 1;
				nBillingNum = 0;
			}
			if (nBillingNum > 0)
			{
				SetBilling(lpszPID, szChannel2, nBillingNum, szNewGPCode, 1);
				SetBillingLog(nBillingNum, szChannel2, lpszPID, "GameServer", "01", "JungUseStart");
				SetGameUserGPCode(lpszPID, szChannel2, nBillingNum, szNewGPCode,
					atol(szNewStartDay), atol(szNewEndDay), atoi(szNewLeftTime), 1);
				SetPersonalMember(lpszPID, szChannel2, nBillingNum, szNewPMNo, strcmp(szNewPMNo, "0") != 0);
				*pDisuseDay = atol(szNewEndDay);
				*pUsePeriod = 0;
				*pPCRNo = 0;
				if (!SafeCopy(lpszGPCode, SQLLOGON_GPCODE_OUT, szNewGPCode))
					bOutTooLong = 1;
				nRet = 1;
			}
			else
			{
				*pDisuseDay = 0;
				*pUsePeriod = 0;
				*pPCRNo = 0;
				strcpy(s_guid, "0");
				strcpy(lpszGPCode, "0");
				nRet = -5;
			}
		}
		else
		{
			*pDisuseDay = 0;
			*pUsePeriod = 0;
			*pPCRNo = 0;
			strcpy(s_guid, "0");
			strcpy(lpszGPCode, "0");
			nRet = -5;
		}
	}

	// PC bang: if IP belongs to a PC bang, use PC bang GPCode / expiration.
	if (g_nPCCheck == 1)
	{
		int nPCRet = PCSearchIP(lpszIP, szPCRNo, szPCInfo, szPCGPCode, szPCDisuseDay, szPCUsePeriod);
		DefaultLogPrintf("PCbang Pccheck(%d) PCChk(%d) \r\n", g_nPCCheck, nPCRet);
		if (nPCRet)
		{
			if (nPCRet == 1)
			{
				// Both branches identical in original (if (bUserOK && nGPType != 1) ... else ..., both copied
				// szPCGPCode); one bounded copy here.
				if (!SafeCopy(lpszGPCode, SQLLOGON_GPCODE_OUT, szPCGPCode))
					bOutTooLong = 1;
				*pDisuseDay = atol(szPCDisuseDay);
				*pUsePeriod = atoi(szPCUsePeriod);
				*pPCRNo = atoi(szPCRNo);
				nRet = 1;
				bPCRoom = 1;
			}
			else if (nPCRet == -5)
			{
				if (!bUserOK)
				{
					*pDisuseDay = atol(szPCDisuseDay);
					*pUsePeriod = atoi(szPCUsePeriod);
					*pPCRNo = -5;
					nRet = -5;
				}
			}
			else if (nPCRet == -6 && !bUserOK)
			{
				*pDisuseDay = atol(szPCDisuseDay);
				*pUsePeriod = atoi(szPCUsePeriod);
				*pPCRNo = -6;
				nRet = -6;
			}
		}
	}

	// Read current time but unused.
	time_t tLogon = 0;
	time(&tLogon);

	// Phase 009 Step 3: a GPCode that did not fit World's szGPCode[16] fails the login like a DB error
	// (0, a refusal for World.exe, K025), with the out values reset. The original overflowed the caller.
	if (bOutTooLong)
	{
		DefaultLogPrintf("SQLLogon: %s's GPCode longer than %d refused\r\n", lpszPID, SQLLOGON_GPCODE_OUT - 1);
		*pDisuseDay = 0;
		*pUsePeriod = 0;
		*pPCRNo = 0;
		strcpy(s_guid, "0");
		strcpy(lpszGPCode, "0");
		nRet = 0;
	}

	if (nRet == 1)
	{
		GUID guid = GUID_NULL;
		CoCreateGuid(&guid);
		char szGUID[128] = "";		// var_578
		// Original pushes 11 GUID values twice (22 args, add esp 60h); second set is redundant.
		sprintf(szGUID, "%08lX-%04X-%04x-%02X%02X-%02X%02X%02X%02X%02X%02X",
			guid.Data1, guid.Data2, guid.Data3,
			guid.Data4[0], guid.Data4[1], guid.Data4[2], guid.Data4[3],
			guid.Data4[4], guid.Data4[5], guid.Data4[6], guid.Data4[7],
			guid.Data1, guid.Data2, guid.Data3,
			guid.Data4[0], guid.Data4[1], guid.Data4[2], guid.Data4[3],
			guid.Data4[4], guid.Data4[5], guid.Data4[6], guid.Data4[7]);
		strcpy(s_guid, szGUID);
		*pGubunCode = 32;
		time_t tNow;				// var_40
		time(&tNow);
		if (bPCRoom)
		{
			int nPCRNo = atoi(szPCRNo);
			SetStartDayTime2(lpszPID, tNow, nPCRNo, g_szServerName, s_guid, lpszIP, lpszGPCode);
			GameOnOut(lpszPID, lpszGPCode, lpszIP, szGUID, tNow, 1, nPCRNo);
		}
		else
		{
			SetStartDayTime2(lpszPID, tNow, 0, g_szServerName, s_guid, lpszIP, lpszGPCode);
			GameOnOut(lpszPID, lpszGPCode, lpszIP, szGUID, tNow, 1, 0);
		}
	}

	DefaultLogPrintf("SQLLogon===== %s's sRet[%d] lpszGPCode[%s] lpszDisuseDay [%d] lpszUsePeriod [%d] lpszPCRNo [%d] [%d]\r\n",
		lpszPID, nRet, lpszGPCode, *pDisuseDay, *pUsePeriod, *pPCRNo, *pGubunCode);

	CoUninitialize();
	return nRet;
}

// ===========================================================================
// 0x1003BD90, size 0x67F
// Switch package when a player in a PC bang runs out of time: if GPCode type is 0 or 3
// and PG = 0, close active package, get new package, write to GameUser.
// No try/catch. Returns 1 if a new package is obtained, else 0.
// IP and s_guid unused.
// ===========================================================================
DLLEXPORT int PCSearchReserv(char *lpszuserid, int lpszRNo, char *lpszGPCode, char *IP,
							 char *NewRNo, char *NewGPCode, char *NewDisuseDay,
							 char *NewUsePeriod, char *s_guid)
{
	int *pNewRNo = (int *)NewRNo;
	time_t *pNewDisuseDay = (time_t *)NewDisuseDay;
	int *pNewUsePeriod = (int *)NewUsePeriod;

	CoInitialize(NULL);

	char szServerName[52] = "";		// var_108 (original 50; phase 009: g_szServerName is 52)

	*pNewDisuseDay = 0;
	*pNewUsePeriod = 0;
	*pNewRNo = 0;
	strcpy(NewGPCode, "0");

	char szChannel[50] = "";		// var_2A8
	char szOldGPCode[50] = "";		// var_170
	char szOldStartDay[50] = "";	// var_A0
	char szOldEndDay[50] = "";		// var_6C
	char szOldChargeForm[50] = "";	// var_38
	char szOldPMNo[BILLING_PMNO_BUF] = "";		// var_D4 (original 50; phase 009: EXTERNAL_ID varchar(128))
	char szNewGPCode[50] = "";		// var_274
	char szNewStartDay[50] = "";	// var_1A4
	char szNewEndDay[50] = "";		// var_20C
	char szPG[3] = "";				// var_2B4 (3 byte)
	int nRet = 0;					// var_2B0
	char szNewLeftTime[50] = "";	// var_1D8
	char szNewChargeForm[50] = "";	// var_13C
	char szNewPMNo[BILLING_PMNO_BUF] = "";		// var_240 (original 50; phase 009: EXTERNAL_ID varchar(128))

	// Read current time but unused.
	time_t tNow = 0;
	time(&tNow);

	int nChannel = SearchChannelDetail(lpszuserid, szChannel);
	int nGPCode = GetGPCode(lpszGPCode, szPG);
	int nPG = atoi(szPG);
	GetServerName(szServerName);
	DefaultLogPrintf("PCSearchReserv lpszuserid[%s] lpszRNo[%d] lpszGPCode[%s] Gubun[%d] PGGubun[%d] \r\n",
		lpszuserid, lpszRNo, lpszGPCode, nGPCode, nPG);

	int nOldBillingNum;
	int nBillingNum;

	// case 0 and case 3 are identical in original.
	switch (nGPCode)
	{
	case 0:
		if (!nPG && nChannel > 0)
		{
			// Confirmed (005-05): arg 7 is szServerName (original pushes var_108, buffer of
			// GetServerName at 0x1003BF5C, at 0x1003BFBB; buffer gets overwritten).
			nOldBillingNum = GetBillingNum(lpszuserid, szChannel, 1, szOldGPCode, szOldStartDay,
				szOldEndDay, szServerName, szOldChargeForm, szOldPMNo);
			DefaultLogPrintf("PCSearchReserv GetBillingNum %s BNum[%d] ==================\r\n", lpszuserid, nOldBillingNum);
			// Does not check nOldBillingNum > 0 (as original).
			SetBilling(lpszuserid, szChannel, nOldBillingNum, szOldGPCode, 2);
			SetBillingLog(nOldBillingNum, szChannel, lpszuserid, "GameServer", "02", "JungUseEnd");
			nBillingNum = GetBillingNum(lpszuserid, szChannel, 3, szNewGPCode, szNewStartDay,
				szNewEndDay, szNewLeftTime, szNewChargeForm, szNewPMNo);
			if (nBillingNum < 0)
			{
				Sleep(500);
				nBillingNum = GetBillingNum(lpszuserid, szChannel, 3, szNewGPCode, szNewStartDay,
					szNewEndDay, szNewLeftTime, szNewChargeForm, szNewPMNo);
			}
			// Phase 009: NewGPCode is szGPCode[16] in World's struct (K025); a package GPCode that cannot fit
			// is not used (no SetBilling etc.) and the call returns 0 as when no package is found.
			if (nBillingNum > 0 && strlen(szNewGPCode) >= SQLLOGON_GPCODE_OUT)
			{
				DefaultLogPrintf("PCSearchReserv: %s's package GPCode longer than %d not used\r\n", lpszuserid,
					SQLLOGON_GPCODE_OUT - 1);
				nBillingNum = 0;
			}
			if (nBillingNum > 0)
			{
				DefaultLogPrintf("PCSearchReserv GetBillingNum %s RBNum[%d]  ==================\r\n", lpszuserid, nBillingNum);
				SetBilling(lpszuserid, szChannel, nBillingNum, szNewGPCode, 1);
				SetGameUserGPCode(lpszuserid, szChannel, nBillingNum, szNewGPCode,
					atol(szNewStartDay), atol(szNewEndDay), atoi(szNewLeftTime), 1);
				SetPersonalMember(lpszuserid, szChannel, nBillingNum, szNewPMNo, strcmp(szNewPMNo, "0") != 0);
				*pNewDisuseDay = atol(szNewEndDay);
				*pNewUsePeriod = 0;
				*pNewRNo = 0;
				// Fits (checked above); the result still decides, so a failed copy can never report success.
				nRet = SafeCopy(NewGPCode, SQLLOGON_GPCODE_OUT, szNewGPCode) ? 1 : 0;
			}
		}
		break;

	case 3:
		if (!nPG && nChannel > 0)
		{
			// Confirmed (005-05): arg 7 is szServerName (var_108, 0x1003C1E6; same as case 0).
			nOldBillingNum = GetBillingNum(lpszuserid, szChannel, 1, szOldGPCode, szOldStartDay,
				szOldEndDay, szServerName, szOldChargeForm, szOldPMNo);
			DefaultLogPrintf("PCSearchReserv GetBillingNum %s BNum[%d] ==================\r\n", lpszuserid, nOldBillingNum);
			SetBilling(lpszuserid, szChannel, nOldBillingNum, szOldGPCode, 2);
			SetBillingLog(nOldBillingNum, szChannel, lpszuserid, "GameServer", "02", "JungUseEnd");
			nBillingNum = GetBillingNum(lpszuserid, szChannel, 3, szNewGPCode, szNewStartDay,
				szNewEndDay, szNewLeftTime, szNewChargeForm, szNewPMNo);
			if (nBillingNum < 0)
			{
				Sleep(500);
				nBillingNum = GetBillingNum(lpszuserid, szChannel, 3, szNewGPCode, szNewStartDay,
					szNewEndDay, szNewLeftTime, szNewChargeForm, szNewPMNo);
			}
			// Phase 009: NewGPCode is szGPCode[16] in World's struct (K025); a package GPCode that cannot fit
			// is not used (no SetBilling etc.) and the call returns 0 as when no package is found.
			if (nBillingNum > 0 && strlen(szNewGPCode) >= SQLLOGON_GPCODE_OUT)
			{
				DefaultLogPrintf("PCSearchReserv: %s's package GPCode longer than %d not used\r\n", lpszuserid,
					SQLLOGON_GPCODE_OUT - 1);
				nBillingNum = 0;
			}
			if (nBillingNum > 0)
			{
				DefaultLogPrintf("PCSearchReserv GetBillingNum %s RBNum[%d]  ==================\r\n", lpszuserid, nBillingNum);
				SetBilling(lpszuserid, szChannel, nBillingNum, szNewGPCode, 1);
				SetGameUserGPCode(lpszuserid, szChannel, nBillingNum, szNewGPCode,
					atol(szNewStartDay), atol(szNewEndDay), atoi(szNewLeftTime), 1);
				SetPersonalMember(lpszuserid, szChannel, nBillingNum, szNewPMNo, strcmp(szNewPMNo, "0") != 0);
				*pNewDisuseDay = atol(szNewEndDay);
				*pNewUsePeriod = 0;
				*pNewRNo = 0;
				// Fits (checked above); the result still decides, so a failed copy can never report success.
				nRet = SafeCopy(NewGPCode, SQLLOGON_GPCODE_OUT, szNewGPCode) ? 1 : 0;
			}
		}
		break;

	default:
		break;
	}

	CoUninitialize();
	return nRet;
}
