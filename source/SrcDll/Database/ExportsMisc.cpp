// ExportsMisc.cpp - small exports: GetServerName, GetGPCode, Hello, SODRecord_Web.
// Group G0 infrastructure, 2026-12-10.
#include "DatabaseDll.h"
#include <wininet.h>
#include "../../Shared/SqlSafe.h"

// 0x10003E70, size 0x1B
// Original leaves return value unset (eax holds pointer past source string); returns 0 here.
// Phase 009 Step 3c: out-buffer contract GetServerName:lpszServerName = SERVER_NAME_LEN (52). World.exe
// does not call it (K025); every caller in this DLL passes a char[SERVER_NAME_LEN] (or larger) buffer, and
// g_szServerName is char[SERVER_NAME_LEN], so the copy fits.
DLLEXPORT int GetServerName(char *lpszServerName)
{
    strcpy(lpszServerName, g_szServerName);
    return 0;
}

// 0x10003EA0, size 0x111
// Parse GPCode (e.g. "PT?-?U..."): char [2] == 'G' -> PG = "1", otherwise -> "0".
// Return value by char [5]: 'U' -> 0, 'T' -> 1, 'F' -> 2 if [6] == 'H' else 3, 'O' -> 4, other -> 3.
// Length < 6: returns -1, does not write PG.
// Phase 009 Step 3: GPCode comes from World.exe (szGPCode[16], K025) or PCSearchReserv; a value that does
// not fit szGPCode[18] (or NULL) returns -1 like a too-short one (World only skips its billing copy).
DLLEXPORT int GetGPCode(char *GPCode, char *PG)
{
    char szGPCode[18] = { 0 };
    if (!SafeCopy(szGPCode, sizeof(szGPCode), GPCode))
        return -1;
    if (strlen(szGPCode) < 6)
        return -1;

    // Phase 009 Step 3c: out-buffer contract GetGPCode:PG = 2 ("0" / "1" and the NUL). World.exe passes
    // szPG[16] (K025); the smallest caller here is szPG[2] (K5.cpp, K8.cpp SQLLogout).
    if (szGPCode[2] == 'G')
        strcpy(PG, "1");
    else
        strcpy(PG, "0");

    switch (szGPCode[5])
    {
    case 'U':
        return 0;
    case 'T':
        return 1;
    case 'F':
        if (szGPCode[6] == 'H')
            return 2;
        return 3;
    case 'O':
        return 4;
    default:
        return 3;
    }
}

// 0x10004030, size 0x16
DLLEXPORT int Hello(char *str)
{
    printf("%s", str);
    return 0;
}

// 0x100048D0, size 0x16 (added in 005-03)
// Subclass CInternetSession::OnStatusCallback (vtable 0x1004F428, slot 5; ctor 0x10004800),
// used in SODRecord_Web and SetCIInfo. Original: __thiscall, 4 params; status 21
// (INTERNET_STATUS_CONNECTED_TO_SERVER) prints "Connection made!".
// Rebuild uses WinInet directly without that class, so nothing calls this; kept for documentation.
// Verified (005-05): neither SODRecord_Web (0x100065B0) nor SetCIInfo (0x10020680) calls
// CInternetSession::EnableStatusCallback. On the session object only ctor (0x10004800,
// calling MFC70 #367 with dwFlags = 0), GetHttpConnection (#2617), Close (#1310), and dtor
// (#596) are called; no other MFC70 call takes the session. Thus in both functions' flow
// the original does not run this either (assuming MFC70 ctor does not auto-enable callback;
// MFC70 internals cannot be cross-checked from Database.dll).
void CALLBACK SessionStatusCallback(HINTERNET hInternet, DWORD_PTR dwContext,
                                    DWORD dwInternetStatus, LPVOID lpvStatusInformation,
                                    DWORD dwStatusInformationLength)
{
    (void)hInternet; (void)dwContext; (void)lpvStatusInformation; (void)dwStatusInformationLength;
    if (dwInternetStatus == INTERNET_STATUS_CONNECTED_TO_SERVER)
        printf("Connection made!");
}

// 0x100065B0, size 0x257
// Sends GET to Japanese server's SOD page, ignores response body. Returns 0, or 2 on network error.
// Original uses MFC WinInet classes:
//   CInternetSession (subclass, vtable 0x1004F428) session("CI App", 1, PRE_CONFIG_INTERNET_ACCESS);
//   try {
//     strURL.Format(...); AfxParseURL(strURL, dwServiceType, strServer, strObject, nPort);
//     pServer = session.GetHttpConnection(strServer, nPort, NULL, NULL);
//     pFile = pServer->OpenRequest(HTTP_VERB_GET, strObject, NULL, 1, NULL, NULL, 0x24200000);
//     pFile->AddRequestHeaders(szHeaders, HTTP_ADDREQ_FLAG_ADD_IF_NEW, -1);
//     pFile->SendRequest(); pFile->QueryInfoStatusCode(dwRet);
//     pFile->QueryInfo(HTTP_QUERY_CONTENT_LENGTH, strLen); pFile->Close(); pServer->Close();
//   } catch (CInternetException *e) { nResult = 2; e->Delete(); }
//   delete pFile; delete pServer; session.Close();
// Rebuild calls the corresponding WinInet APIs directly; MFC throws CInternetException when API
// fails -> returns 2 at those points here.
// UNCERTAIN: if InternetOpen fails, original throws out of session ctor (outside try);
// returns 2 here. MFC OpenRequest uses "HTTP/1.0" when pstrVersion is NULL.
DLLEXPORT int SODRecord_Web(char *sno)
{
    char szHeaders[] = "Accept: text/*\r\nUser-Agent: SQL\r\n";
    int  nResult = 0;

    HINTERNET hSession = InternetOpenA("CI App", INTERNET_OPEN_TYPE_PRECONFIG, NULL, NULL, 0);
    if (hSession == NULL)
        return 2;

    HINTERNET hConnect = NULL;
    HINTERNET hRequest = NULL;
    do
    {
        CString strURL;
        strURL.Format("http://www.pristontale.jp/Sod/Sod.asp?sno=%s", sno);

        // AfxParseURL
        char szServer[INTERNET_MAX_HOST_NAME_LENGTH] = { 0 };
        char szObject[INTERNET_MAX_URL_LENGTH]       = { 0 };
        char szExtra[INTERNET_MAX_URL_LENGTH]        = { 0 };
        URL_COMPONENTSA uc;
        memset(&uc, 0, sizeof(uc));
        uc.dwStructSize     = sizeof(uc);
        uc.lpszHostName     = szServer;
        uc.dwHostNameLength = sizeof(szServer);
        uc.lpszUrlPath      = szObject;
        uc.dwUrlPathLength  = sizeof(szObject);
        uc.lpszExtraInfo    = szExtra;
        uc.dwExtraInfoLength = sizeof(szExtra);
        InternetCrackUrlA(strURL, 0, 0, &uc);
        CString strObject = szObject;
        strObject += szExtra;          // AfxParseURL merges the ?sno=... part into strObject

        hConnect = InternetConnectA(hSession, szServer, uc.nPort, NULL, NULL,
                                    INTERNET_SERVICE_HTTP, 0, 1);
        if (hConnect == NULL) { nResult = 2; break; }

        hRequest = HttpOpenRequestA(hConnect, "GET", strObject, "HTTP/1.0", NULL, NULL,
                                    0x24200000, 1);
        if (hRequest == NULL) { nResult = 2; break; }

        // MFC AddRequestHeaders (#885 at 0x100066BE) returns BOOL without throwing; original ignores result
        // (next insn 0x100066C3 pushes SendRequest args without checking eax) and still sends.
        HttpAddRequestHeadersA(hRequest, szHeaders, (DWORD)-1, HTTP_ADDREQ_FLAG_ADD_IF_NEW);

        if (!HttpSendRequestA(hRequest, NULL, 0, NULL, 0)) { nResult = 2; break; }

        DWORD dwStatus = 0;
        DWORD dwLen    = sizeof(dwStatus);
        HttpQueryInfoA(hRequest, HTTP_QUERY_STATUS_CODE | HTTP_QUERY_FLAG_NUMBER, &dwStatus, &dwLen, NULL);

        char  szContentLen[64] = { 0 };
        DWORD dwBuf = sizeof(szContentLen);
        HttpQueryInfoA(hRequest, HTTP_QUERY_CONTENT_LENGTH, szContentLen, &dwBuf, NULL);
    } while (0);

    if (hRequest != NULL)
        InternetCloseHandle(hRequest);
    if (hConnect != NULL)
        InternetCloseHandle(hConnect);
    InternetCloseHandle(hSession);
    return nResult;
}
