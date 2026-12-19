// DllAbi.h - giao dien World.exe <-> Database.dll / Clan.dll (giai doan 008, D015).
// Dung chung cho may chu (source/SrcServer, qua DllServer.h) va DLL dung lai
// (source/SrcDll/Database/LogItem.h, source/SrcDll/*/AbiCheck.cpp).
//
// Bo cuc goi va chu ky export theo DLL goc (VC7, time_t 4 byte), da doi chieu ma may
// (005-03, ra soat 005-04; K004, K009). Phia may chu theo DLL, DLL khong doi (D015).
// Lech la dich loi ngay: static_assert duoi day (bo cuc, dich o ca hai phia),
// AbiCheck.cpp o moi DLL (chu ky: is_same<decltype(&Export), LPFN_Export>).
//
// Tep ASCII. Chi phu thuoc <windows.h>, <time.h>, <stddef.h>.
#ifndef DLLABI_H
#define DLLABI_H

#include <windows.h>
#include <time.h>
#include <stddef.h>

// Co o ten trong goi log cua DLL goc (may chu: ACCOUNT_SIZE 21, NAME_SIZE 32 - khac, K009).
#define DLLABI_ACCOUNT_LEN	32
#define DLLABI_NAME_LEN		24

// ---------------------------------------------------------------------------
// Goi log vat pham (LogITEMRecord / LogITEMTradeRecord / LogITEMPostRecord).
// Ten struct giu nhu may chu; DLL dat ten LOGITEM* bang typedef (LogItem.h).
// ---------------------------------------------------------------------------
#pragma pack(push, 8)

struct _LogITEM
{
	DWORD	dwCode;								// +00 ItemCode
	DWORD	dwINo[2];							// +04 ItemINo, ItemINo_1
};

struct LogITEM
{
	int		size;								// +00
	char	UserID[DLLABI_ACCOUNT_LEN];			// +04
	char	CharName[DLLABI_NAME_LEN];			// +24
	long	IP;									// +3C (in_addr)
	int		Flag;								// +40
	int		ItemCount;							// +44
	_LogITEM Item[32];							// +48
};

struct LogITEM_TRADE
{
	int		size;								// +00
	char	UserID[DLLABI_ACCOUNT_LEN];			// +04
	char	CharName[DLLABI_NAME_LEN];			// +24
	long	IP;									// +3C
	int		Flag;								// +40
	char	TUserID[DLLABI_ACCOUNT_LEN];		// +44
	char	TCharName[DLLABI_NAME_LEN];			// +64
	long	TIP;								// +7C
	int		Money;								// +80
	int		ItemCount;							// +84
	_LogITEM Item[32];							// +88
};

struct LogGiftITEM
{
	int		size;								// +00
	char	UserID[DLLABI_ACCOUNT_LEN];			// +04
	char	CharName[DLLABI_NAME_LEN];			// +24
	long	IP;									// +3C (in_addr)
	int		Flag;								// +40
	long	GNo;								// +44
	char	TEL[16];							// +48 (DLL khong doc)
	_LogITEM Gitem;								// +58
};

#pragma pack(pop)

static_assert(sizeof(_LogITEM) == 0x0C, "DllAbi: sizeof(_LogITEM)");
static_assert(offsetof(_LogITEM, dwCode) == 0x00, "DllAbi: _LogITEM.dwCode");
static_assert(offsetof(_LogITEM, dwINo) == 0x04, "DllAbi: _LogITEM.dwINo");

static_assert(offsetof(LogITEM, size) == 0x00, "DllAbi: LogITEM.size");
static_assert(offsetof(LogITEM, UserID) == 0x04, "DllAbi: LogITEM.UserID");
static_assert(offsetof(LogITEM, CharName) == 0x24, "DllAbi: LogITEM.CharName");
static_assert(offsetof(LogITEM, IP) == 0x3C, "DllAbi: LogITEM.IP");
static_assert(offsetof(LogITEM, Flag) == 0x40, "DllAbi: LogITEM.Flag");
static_assert(offsetof(LogITEM, ItemCount) == 0x44, "DllAbi: LogITEM.ItemCount");
static_assert(offsetof(LogITEM, Item) == 0x48, "DllAbi: LogITEM.Item");
static_assert(sizeof(LogITEM) == 0x1C8, "DllAbi: sizeof(LogITEM)");

static_assert(offsetof(LogITEM_TRADE, size) == 0x00, "DllAbi: LogITEM_TRADE.size");
static_assert(offsetof(LogITEM_TRADE, UserID) == 0x04, "DllAbi: LogITEM_TRADE.UserID");
static_assert(offsetof(LogITEM_TRADE, CharName) == 0x24, "DllAbi: LogITEM_TRADE.CharName");
static_assert(offsetof(LogITEM_TRADE, IP) == 0x3C, "DllAbi: LogITEM_TRADE.IP");
static_assert(offsetof(LogITEM_TRADE, Flag) == 0x40, "DllAbi: LogITEM_TRADE.Flag");
static_assert(offsetof(LogITEM_TRADE, TUserID) == 0x44, "DllAbi: LogITEM_TRADE.TUserID");
static_assert(offsetof(LogITEM_TRADE, TCharName) == 0x64, "DllAbi: LogITEM_TRADE.TCharName");
static_assert(offsetof(LogITEM_TRADE, TIP) == 0x7C, "DllAbi: LogITEM_TRADE.TIP");
static_assert(offsetof(LogITEM_TRADE, Money) == 0x80, "DllAbi: LogITEM_TRADE.Money");
static_assert(offsetof(LogITEM_TRADE, ItemCount) == 0x84, "DllAbi: LogITEM_TRADE.ItemCount");
static_assert(offsetof(LogITEM_TRADE, Item) == 0x88, "DllAbi: LogITEM_TRADE.Item");
static_assert(sizeof(LogITEM_TRADE) == 0x208, "DllAbi: sizeof(LogITEM_TRADE)");

static_assert(offsetof(LogGiftITEM, size) == 0x00, "DllAbi: LogGiftITEM.size");
static_assert(offsetof(LogGiftITEM, UserID) == 0x04, "DllAbi: LogGiftITEM.UserID");
static_assert(offsetof(LogGiftITEM, CharName) == 0x24, "DllAbi: LogGiftITEM.CharName");
static_assert(offsetof(LogGiftITEM, IP) == 0x3C, "DllAbi: LogGiftITEM.IP");
static_assert(offsetof(LogGiftITEM, Flag) == 0x40, "DllAbi: LogGiftITEM.Flag");
static_assert(offsetof(LogGiftITEM, GNo) == 0x44, "DllAbi: LogGiftITEM.GNo");
static_assert(offsetof(LogGiftITEM, TEL) == 0x48, "DllAbi: LogGiftITEM.TEL");
static_assert(offsetof(LogGiftITEM, Gitem) == 0x58, "DllAbi: LogGiftITEM.Gitem");
static_assert(sizeof(LogGiftITEM) == 0x64, "DllAbi: sizeof(LogGiftITEM)");

// ---------------------------------------------------------------------------
// Export ma World.exe nap (GetProcAddress). Ten LPFN_<ten export>, chu ky chep dung
// nguyen mau DLL (Exports_*.h, ClanDll.h). Ham World.exe nap ma DLL khong co
// (EventSQLLogon, EventSQLLogout, PollRecord...) giu typedef rieng trong DllServer.cpp.
// time_t o giao dien la __time32_t: DLL goc dich VC7, time_t 4 byte (K004).
// ---------------------------------------------------------------------------

// Database.dll
typedef int (__cdecl *LPFN_SQLLogon)(char *lpszPID, char *lpszPWD, char *lpszIP, char *lpszGPCode,
	char *lpszDisuseDay, char *lpszUsePeriod, char *s_guid, char *lpszPCRNo, char *lpszGubunCode);
typedef int (__cdecl *LPFN_SQLLogout)(char *lpszPID, char *lpszCID, char *lpszIP, char *lpszGPCode,
	__time32_t lpszDisuseDay, int lpszUsePeriod, char *s_guid, int PCRNo);
typedef int (__cdecl *LPFN_UserUseTime)(char *lpszPID, char *lpszCID, char *lpszIP, char *lpszServerName,
	char *lpszGPCode, int nUseTime, char *pFlag);
// Thu tu tham so theo ma may (005-04): khong co GPCode; lpszUnused khong doc.
typedef int (__cdecl *LPFN_PCUseTime)(char *lpszPID, char *lpszCID, char *lpszServerName, int nUseTime,
	char *lpszIP, char *lpszUnused, char *pFlag);
typedef int (__cdecl *LPFN_SetGameUser)(char *lpszPID, char *lpszCID, char *ServerName, char *pFlag);
typedef int (__cdecl *LPFN_GetGPCode)(char *GPCode, char *PG);
typedef int (__cdecl *LPFN_PCUse)(char *lpszPID, char *lpszGPCode, char *lpszServerName, char *lpszIP,
	int nRNo, char *s_guid);
typedef int (__cdecl *LPFN_PCSearchReserv)(char *lpszuserid, int lpszRNo, char *lpszGPCode, char *IP,
	char *NewRNo, char *NewGPCode, char *NewDisuseDay, char *NewUsePeriod, char *s_guid);
typedef int (__cdecl *LPFN_PCRNoReservProduct)(int lpszRNo, char *lpszGPCode);

typedef int (__cdecl *LPFN_CharLog)(char *lpszPID, int lpszCharType, char *lpszLID, char *lpszGPCode,
	char *lpszIP, char *lpszServerName, int lpszGameLevel, int lpszExp, int lpszGameMoney, int nFlag);
typedef int (__cdecl *LPFN_GameLog)(char *lpszPID, int lpszCharType, char *lpszCID, char *lpszGPCode,
	char *lpszIP, char *m_guid, int m_nServerPacket, int m_nClientPacket, int nFlag);
typedef int (__cdecl *LPFN_CharRecordLog)(char *lpszPID, int nCharType, char *lpszLID, char *lpszGPCode,
	char *lpszIP, char *lpszServerName, int nGameLevel, __int64 nExp, int nGameMoney, int nFlag);

typedef int (__cdecl *LPFN_ServerDown)(void);
typedef int (__cdecl *LPFN_ServerExit)(void);

typedef int (__cdecl *LPFN_LogITEMRecord)(char *lpszPID, LogITEM *lpLogItem);
typedef int (__cdecl *LPFN_LogITEMTradeRecord)(char *lpszPID, LogITEM_TRADE *lpLogItem);
typedef int (__cdecl *LPFN_LogITEMPostRecord)(char *lpszPID, LogGiftITEM *lpGiftItem);

typedef int (__cdecl *LPFN_WithSOD2RecordRanks)(char *lpszUserID, char *lpszCharName, int CharType, int point,
	int KillCount, int GLevel, int TotalPoint, int TotalUser, int SuccessUser, int PCRNo,
	char *lpszGPCode, char *lpszIP, long servertime);
typedef int (__cdecl *LPFN_ClanMoney)(char *lpszPID, char *GameLogonID, int lpszClanMoney, int Gubun);
typedef __int64 (__cdecl *LPFN_SiegeMoney)(char *lpszPID, char *GameLogonID, __int64 lpszSiegeMoney, int Gubun);
typedef int (__cdecl *LPFN_SiegeMoneyTax)(char *lpszClanMarkNum, __int64 lpszMx, __int64 lpszAg, __int64 lpszSh,
	__int64 lpszPo1, __int64 lpszPo2, __int64 lpszPo3, __int64 lpszFo, __int64 lpszWp, __int64 lpszSk,
	__int64 lpszTt, __int64 lpszTax);

// Clan.dll
typedef int (__cdecl *LPFN_GetTicket)(void);
typedef int (__cdecl *LPFN_ClanUserTicKet)(char *lpszuserid, char *lpszChName, char *lpszIP, int TicketNum, int gubun);
typedef int (__cdecl *LPFN_ClanUserTicKets)(char *lpszuserid, char *lpszChName, char *lpszIP, int TicketNum,
	int gubun, int CharType, int CharLevel);
typedef int (__cdecl *LPFN_ClanPointInsert)(char *lpszuserid, char *lpszChName, char *lpszIP, int TicketNum, int Cpoint);
typedef int (__cdecl *LPFN_ClanUserMarkNum)(char *lpszuserid, char *lpszChName);

#endif // DLLABI_H
