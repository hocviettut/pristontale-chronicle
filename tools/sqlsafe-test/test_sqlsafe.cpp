// Unit tests for source/Shared/SqlSafe.h (phase 009). Build and run: tools/sqlsafe-test/run.bat
#include "../../source/Shared/SqlSafe.h"
#include <stdio.h>
#include <windows.h>
#include <string.h>

static int g_fail = 0, g_run = 0;

static void check(bool cond, const char *what)
{
	++g_run;
	if (!cond)
	{
		++g_fail;
		printf("FAIL: %s\n", what);
	}
}

// Number of ' left after converting s with code page cp, as ADO's _bstr_t does with the ANSI code page.
static int WireQuotes(UINT cp, const char *s)
{
	wchar_t w[512];
	int n = MultiByteToWideChar(cp, 0, s, -1, w, 512);
	int nq = 0;
	for (int i = 0; i < n; ++i)
		if (w[i] == L'\'')
			++nq;
	return n > 0 ? nq : -1;
}

int main()
{
	char q[64];

	// Ordinary input: byte-identical to sprintf.
	char ref[64];
	sprintf(ref, "SELECT RNo FROM IPList WHERE IP = '%s'", "10.0.0.1");
	check(SqlFormat(q, sizeof(q), "SELECT RNo FROM IPList WHERE IP = '%s'", SqlLit("10.0.0.1")), "plain ok");
	check(strcmp(q, ref) == 0, "plain identical to sprintf");

	// Quotes are doubled.
	check(SqlFormat(q, sizeof(q), "WHERE u = '%s'", SqlLit("a' OR '1'='1")), "quote ok");
	check(strcmp(q, "WHERE u = 'a'' OR ''1''=''1'") == 0, "quote doubled");
	check(SqlFormat(q, sizeof(q), "'%s'", SqlLit("'")) && strcmp(q, "''''") == 0, "single quote");
	check(SqlFormat(q, sizeof(q), "'%s'", SqlLit("';--")) && strcmp(q, "''';--'") == 0, "quote comment");

	// DBCS lead byte (Shift-JIS 0x82) before a quote: the quote is still doubled, the lead byte kept.
	check(SqlFormat(q, sizeof(q), "'%s'", SqlLit("\x82'")) && strcmp(q, "'\x82'''") == 0, "dbcs lead + quote");

	// NULL literal prints like MSVC sprintf.
	sprintf(ref, "'%s'", (const char *)NULL);
	check(SqlFormat(q, sizeof(q), "'%s'", SqlLit(NULL)) && strcmp(q, ref) == 0, "null literal as sprintf");

	// Overflow fails and leaves "" (never a truncated query).
	char sm8[8];
	check(!SqlFormat(sm8, sizeof(sm8), "'%s'", SqlLit("abcdef")), "exact overflow fails");
	check(sm8[0] == '\0', "overflow leaves empty");
	check(SqlFormat(sm8, sizeof(sm8), "'%s'", SqlLit("abcd")) && strcmp(sm8, "'abcd'") == 0, "fits exactly-1");
	check(!SqlFormat(sm8, sizeof(sm8), "'%s'", SqlLit("abc''")), "escape growth overflow fails");
	check(!SqlFormat(q, 0, "x"), "cap 0 fails");

	// Identifiers.
	check(strcmp(SqlIdent("Server1"), "Server1") == 0, "ident ok");
	check(strcmp(SqlIdent("S_1"), "S_1") == 0, "ident underscore");
	check(!SqlFormat(q, sizeof(q), "SELECT * FROM %sLog", SqlIdent("x; DROP")), "ident with space fails");
	check(!SqlFormat(q, sizeof(q), "FROM %s", SqlIdent("")), "ident empty fails");
	check(!SqlFormat(q, sizeof(q), "FROM %s", SqlIdent(NULL)), "ident null fails");
	check(!SqlFormat(q, sizeof(q), "FROM %s", SqlIdent("a]b")), "ident bracket fails");
	check(SqlFormat(q, sizeof(q), "FROM %sX", SqlIdent("Excite   ")) && strcmp(q, "FROM Excite   X") == 0,
		"ident trailing spaces kept");
	check(!SqlFormat(q, sizeof(q), "FROM %s", SqlIdent("Ex cite")), "ident inner space fails");
	check(!SqlFormat(q, sizeof(q), "FROM %s", SqlIdent("   ")), "ident spaces only fails");
	check(!SqlFormat(q, sizeof(q), "FROM %s", SqlIdent("Excite  ;")), "ident char after spaces fails");
	char longid[SQL_IDENT_MAX + 2];
	memset(longid, 'a', sizeof(longid) - 1);
	longid[sizeof(longid) - 1] = '\0';
	check(!SqlFormat(q, sizeof(q), "%s", SqlIdent(longid)), "ident too long fails");
	longid[SQL_IDENT_MAX] = '\0';
	char big[128];
	check(SqlFormat(big, sizeof(big), "%s", SqlIdent(longid)), "ident max length ok");

	// Integers.
	check(SqlFormat(q, sizeof(q), "RNo = %s", SqlInt("123")) && strcmp(q, "RNo = 123") == 0, "int ok");
	check(SqlFormat(q, sizeof(q), "%s", SqlInt("-5")), "negative int ok");
	check(!SqlFormat(q, sizeof(q), "%s", SqlInt("1 OR 1=1")), "int injection fails");
	check(!SqlFormat(q, sizeof(q), "%s", SqlInt("")), "int empty fails");
	check(!SqlFormat(q, sizeof(q), "%s", SqlInt("-")), "int sign only fails");
	check(!SqlFormat(q, sizeof(q), "%s", SqlInt("12345678901")), "int 11 digits fails");

	// A literal that contains the marker byte fails safe.
	check(!SqlFormat(q, sizeof(q), "'%s'", SqlLit("a\x01")), "marker byte in literal fails");

	// Other conversions behave like sprintf.
	sprintf(ref, "%d %I64d %02d %c", -7, (__int64)1 << 40, 3, 'Z');
	check(SqlFormat(q, sizeof(q), "%d %I64d %02d %c", -7, (__int64)1 << 40, 3, 'Z') && strcmp(q, ref) == 0,
		"numeric conversions identical");

	// DBCS. The query reaches ADO converted with the ANSI code page. Measured fact on Windows (kept here so a
	// change shows up): on the DBCS code pages a lead byte followed by ' becomes one character, so the
	// quote is lost.
	{
		const UINT cps[] = { 932, 949, 936, 950 };
		for (int c = 0; c < 4; ++c)
		{
			char what[128];
			sprintf(what, "measured: cp%u lead 0x82 swallows the next quote", cps[c]);
			check(WireQuotes(cps[c], "'X\x82'") == 1, what);

			// SqlLit refuses a lead byte before ' or at the end of the value.
			sprintf(what, "cp%u: lead byte at end refused", cps[c]);
			check(!SqlFormat(q, sizeof(q), "'%s'", SqlLitCp("X\x82", cps[c])), what);
			sprintf(what, "cp%u: lead byte before quote refused", cps[c]);
			check(!SqlFormat(q, sizeof(q), "'%s'", SqlLitCp("\x82' OR 1=1--", cps[c])), what);
			sprintf(what, "cp%u: lead + trail kept as is", cps[c]);
			check(SqlFormat(q, sizeof(q), "'%s'", SqlLitCp("a\x82\xA0z", cps[c])) && strcmp(q, "'a\x82\xA0z'") == 0,
				what);

			// End to end: every query SqlFormat accepts keeps all its quotes after the conversion.
			const char *vals[] = { "\x82", "a\x82", "\x82'", "'\x82", "\x82\x82", "\x82\x82\x82", "a'b\x82\xA0'",
				"\x81\x27\x27", "x\x82\x82'", "\xE0'", "\xFE'", "plain'x" };
			for (int i = 0; i < 12; ++i)
			{
				for (int j = 0; j < 12; ++j)
				{
					char big2[256];
					if (!SqlFormat(big2, sizeof(big2), "WHERE a='%s' AND b='%s'", SqlLitCp(vals[i], cps[c]),
							SqlLitCp(vals[j], cps[c])))
						continue;
					int narrow = 0;
					for (const char *p = big2; *p; ++p)
						if (*p == '\'')
							++narrow;
					sprintf(what, "cp%u: no quote lost for values %d, %d", cps[c], i, j);
					check(WireQuotes(cps[c], big2) == narrow, what);
				}
			}
		}
		// The host code page used by the DLLs (1252 here) is single-byte: ordinary bytes are untouched.
		check(SqlFormat(q, sizeof(q), "'%s'", SqlLitCp("\x82'", 1252)) && strcmp(q, "'\x82'''") == 0,
			"cp1252: high byte before quote escaped as before");
	}

	// SafeCopy.
	char b4[4];
	check(SafeCopy(b4, sizeof(b4), "abc") && strcmp(b4, "abc") == 0, "safecopy fits");
	check(!SafeCopy(b4, sizeof(b4), "abcd") && b4[0] == '\0', "safecopy overflow fails, empty");
	check(!SafeCopy(b4, sizeof(b4), NULL) && b4[0] == '\0', "safecopy null fails");
	check(SafeCopy(b4, sizeof(b4), "") && b4[0] == '\0', "safecopy empty ok");

	printf("sqlsafe tests: %d run, %d failed\n", g_run, g_fail);
	return g_fail ? 1 : 0;
}
