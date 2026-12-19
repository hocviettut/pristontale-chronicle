// DllMain.cpp - entry point for Database.dll.
// Group G0 infrastructure, 2026-12-10.
#include "DatabaseDll.h"

// 0x10036DD0, size 0x6E
// Original was an MFC extension DLL. MFC70 ordinal calls (inferred from call sites):
//   990  AfxInitExtensionModule(extensionDLL /*0x10060260*/, hInstance) -> returning 0 fails DllMain
//   703  operator new(0x40) ; 317 CDynLinkLibrary::CDynLinkLibrary(extensionDLL, FALSE)
//   1066 AfxTermExtensionModule(extensionDLL, FALSE)
// Rebuilt DLL omits MFC and always returns TRUE.
// Original: CoInitialize -> GetRegistryInfo (return ignored) on attach; CoUninitialize on detach.
// INTENTIONALLY DIFFERS FROM ORIGINAL (D014, 007-01): GetRegistryInfo replaced by LoadDbConfig(hInstance),
// reading database.conf beside the DLL (path from hInstance), in the same order, return ignored.
// LoadDbConfig calls kernel32 APIs only (GetModuleFileNameA, GetPrivateProfileStringA,
// CreateDirectoryA, CreateFileA for logging): safe in DllMain; verified with tools/test-conf.
// Note: CoInitialize runs on the DLL loader thread (World.exe main thread), as in the original.
BOOL APIENTRY DllMain(HINSTANCE hInstance, DWORD dwReason, LPVOID lpReserved)
{
    if (dwReason == DLL_PROCESS_ATTACH)
    {
        CoInitialize(NULL);
        LoadDbConfig(hInstance);
        // original: if (!AfxInitExtensionModule(extensionDLL, hInstance)) return 0;
        //           new CDynLinkLibrary(extensionDLL);
    }
    else if (dwReason == DLL_PROCESS_DETACH)
    {
        CoUninitialize();
        // original: AfxTermExtensionModule(extensionDLL);
    }
    return TRUE;
}
