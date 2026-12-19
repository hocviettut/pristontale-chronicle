// AbiCheck.cpp - compile-time check: Database.dll export signatures match LPFN_* typedefs in
// source/Shared/DllAbi.h (World.exe GetProcAddress contract; 008-01, D015).
// Any mismatch in type, arity, return type, or calling convention fails compilation. Generates no code.
#include "DatabaseDll.h"
#include <type_traits>

#define ABI_CHECK(fn, lpfn) \
	static_assert(std::is_same<decltype(&fn), lpfn>::value, "DllAbi: signature mismatch for " #fn " vs " #lpfn)

ABI_CHECK(SQLLogon,            LPFN_SQLLogon);
ABI_CHECK(SQLLogout,           LPFN_SQLLogout);
ABI_CHECK(UserUseTime,         LPFN_UserUseTime);
ABI_CHECK(PCUseTime,           LPFN_PCUseTime);
ABI_CHECK(SetGameUser,         LPFN_SetGameUser);
ABI_CHECK(GetGPCode,           LPFN_GetGPCode);
ABI_CHECK(PCUse,               LPFN_PCUse);
ABI_CHECK(PCSearchReserv,      LPFN_PCSearchReserv);
ABI_CHECK(PCRNoReservProduct,  LPFN_PCRNoReservProduct);

ABI_CHECK(CharLog,             LPFN_CharLog);
ABI_CHECK(GameLog,             LPFN_GameLog);
ABI_CHECK(CharRecordLog,       LPFN_CharRecordLog);

ABI_CHECK(ServerDown,          LPFN_ServerDown);
ABI_CHECK(ServerExit,          LPFN_ServerExit);

ABI_CHECK(LogITEMRecord,       LPFN_LogITEMRecord);
ABI_CHECK(LogITEMTradeRecord,  LPFN_LogITEMTradeRecord);
ABI_CHECK(LogITEMPostRecord,   LPFN_LogITEMPostRecord);

ABI_CHECK(WithSOD2RecordRanks, LPFN_WithSOD2RecordRanks);
ABI_CHECK(ClanMoney,           LPFN_ClanMoney);
ABI_CHECK(SiegeMoney,          LPFN_SiegeMoney);
ABI_CHECK(SiegeMoneyTax,       LPFN_SiegeMoneyTax);

// time_t inside DLL is 32-bit (_USE_32BIT_TIME_T enforced by DatabaseDll.h), matching __time32_t in DllAbi.h.
static_assert(sizeof(time_t) == 4, "DllAbi: Database.dll time_t must be 4 bytes");
