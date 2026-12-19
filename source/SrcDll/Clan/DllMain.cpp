// DllMain.cpp - entry point for Clan.dll
#include "ClanDll.h"

// 0x10009D30, size 0x7F
// Original was an MFC extension DLL: on attach it called AfxInitExtensionModule (MFC70 #990,
// returning 0 on failure) and new CDynLinkLibrary (MFC70 #317); on detach it called
// AfxTermExtensionModule (MFC70 #1066). Rebuilt DLL drops MFC and omits those three calls,
// keeping the rest in the exact same order.
// INTENTIONALLY DIFFERS FROM ORIGINAL (D014, 007-01): GetRegistryInfo replaced by LoadDbConfig(hModule),
// reading database.conf beside the DLL (path from hModule), in the same slot (after CoInitialize,
// before srand). LoadDbConfig calls kernel32 APIs only (safe in DllMain; verified with tools/test-conf).
BOOL APIENTRY DllMain(HMODULE hModule, DWORD dwReason, LPVOID lpReserved)
{
    (void)lpReserved;

    if (dwReason == DLL_PROCESS_ATTACH)
    {
        CoInitialize(NULL);
        LoadDbConfig(hModule);
        srand((unsigned int)time(NULL));
        return TRUE;
    }
    if (dwReason == DLL_PROCESS_DETACH)
    {
        CoUninitialize();
    }
    return TRUE;
}
