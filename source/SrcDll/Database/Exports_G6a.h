// Exports_G6a.h - group G6a: SQLLogon, PCSearchReserv (Logon.cpp)
#pragma once

// 0x10036E60, size 0x3F26. Signature matches LPFN_SQLLogon (BILLING_METER_RATE build) in DllServer.cpp.
// Out params lpszDisuseDay / lpszUsePeriod / lpszPCRNo / lpszGubunCode are actually 4-byte pointers (time_t / int).
DLLEXPORT int SQLLogon(char *lpszPID, char *lpszPWD, char *lpszIP, char *lpszGPCode,
					   char *lpszDisuseDay, char *lpszUsePeriod, char *s_guid,
					   char *lpszPCRNo, char *lpszGubunCode);

// 0x1003BD90, size 0x67F. Signature matches LPFN_PCSearchReserv in DllServer.cpp.
// Disassembly reads only the first 8 arguments (IP and s_guid unused).
DLLEXPORT int PCSearchReserv(char *lpszuserid, int lpszRNo, char *lpszGPCode, char *IP,
							 char *NewRNo, char *NewGPCode, char *NewDisuseDay,
							 char *NewUsePeriod, char *s_guid);
