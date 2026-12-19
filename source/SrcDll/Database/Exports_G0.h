#pragma once
// Exports_G0.h - small G0 infrastructure exports (implementations in ExportsMisc.cpp).
DLLEXPORT int GetServerName(char *lpszServerName);       // 0x10003E70
DLLEXPORT int GetGPCode(char *GPCode, char *PG);         // 0x10003EA0
DLLEXPORT int Hello(char *str);                          // 0x10004030
DLLEXPORT int SODRecord_Web(char *sno);                  // 0x100065B0
