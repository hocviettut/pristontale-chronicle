// AbiCheck.cpp - compile-time check: Clan.dll export signatures match LPFN_* typedefs in
// source/Shared/DllAbi.h (World.exe GetProcAddress contract; 008-01, D015).
// Any mismatch in type, arity, return type, or calling convention fails compilation. Generates no code.
#include "ClanDll.h"
#include "../../Shared/DllAbi.h"
#include <type_traits>

#define ABI_CHECK(fn, lpfn) \
	static_assert(std::is_same<decltype(&fn), lpfn>::value, "DllAbi: signature mismatch for " #fn " vs " #lpfn)

ABI_CHECK(GetTicket,       LPFN_GetTicket);
ABI_CHECK(ClanUserTicKet,  LPFN_ClanUserTicKet);
ABI_CHECK(ClanUserTicKets, LPFN_ClanUserTicKets);
ABI_CHECK(ClanPointInsert, LPFN_ClanPointInsert);
ABI_CHECK(ClanUserMarkNum, LPFN_ClanUserMarkNum);
