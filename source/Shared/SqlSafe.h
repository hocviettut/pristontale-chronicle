// SqlSafe.h: safe SQL text building for the rebuilt Database.dll and Clan.dll (phase 009, D026).
//
// The rebuilt DLLs build SQL as text, like the originals. Phase 009 keeps that (ordinary input gives
// byte-identical SQL, so the phase 006 comparison stays a regression suite) and closes the injection
// holes with four rules:
//
//   SqlLit(s)    value for a quoted string literal '...': every ' is doubled. Use only between quotes.
//   SqlIdent(s)  value for an identifier (table / server / database name part): s itself when it is
//                1..SQL_IDENT_MAX characters of [A-Za-z0-9_], otherwise the invalid marker.
//   SqlInt(s)    a string used as a number outside quotes: s itself when it is an optional '-' and
//                1..10 digits, otherwise the invalid marker.
//   SqlFormat    bounded sprintf for SQL. Returns false (and leaves "") when the text does not fit or
//                when it contains the invalid marker; the caller must then fail the call. It never
//                returns a truncated query: a cut escape ('' -> ') would reopen the hole.
//
// Typical use at a site (the temporaries live until the end of the full expression):
//
//   if (!SqlFormat(szQuery, sizeof(szQuery), "SELECT RNo FROM IPList WHERE IP = '%s'", SqlLit(lpszIP)))
//       return <the export's error return>;
//
// NULL strings: MSVC sprintf prints "(null)" for a NULL %s. SqlLit(NULL) gives the same "(null)" (same SQL
// as before); SqlIdent(NULL) and SqlInt(NULL) are invalid.
//
// The original's error paths log the query text. A failed SqlFormat leaves "", so such a log line is
// empty; sites decide whether to log the reason.
//
// DBCS: the query text reaches ADO as a _bstr_t, converted with the process ANSI code page (CP_ACP).
// Measured with MultiByteToWideChar (tools/sqlsafe-test): on code pages 932, 949, 936 and 950 a lead
// byte followed by ' is converted to ONE character, so the quote disappears. A value ending in a lead
// byte would eat the closing quote of its literal, and a lead byte before an escaped '' would leave one
// bare quote. The earlier note here ("trail bytes are never 0x27, so doubling is safe") was wrong.
// SqlLit therefore refuses (invalid marker) a value with a lead byte of the ANSI code page that is
// followed by ' or by the end of the value. On single-byte code pages (1252 on this host) nothing
// changes.
#pragma once

#include <windows.h>
#include <stdarg.h>
#include <stdio.h>
#include <string.h>
#include <string>

#ifndef SQL_IDENT_MAX
#define SQL_IDENT_MAX 64
#endif

namespace sqlsafe_detail
{
	// A byte that never occurs in a valid query. SqlIdent / SqlInt return it on invalid input and
	// SqlFormat fails when it sees it in the result.
	static const char kInvalid[] = "\x01<invalid SQL argument>\x01";
	const char kInvalidByte = '\x01';
}

// Escaped copy of a string for use between single quotes. Implicitly converts to const char * so it
// can be passed straight to SqlFormat's variable arguments through .c_str() (see SqlLit below).
class SqlLitText
{
public:
	// cp: the code page the query is converted with; CP_ACP except in the unit tests.
	explicit SqlLitText(const char *s, UINT cp = CP_ACP) : m_failed(false)
	{
		// std::string allocates; the original's sprintf could not throw here (D006). On bad_alloc the
		// text becomes the invalid marker, so SqlFormat fails into the export's own error path.
		try
		{
			if (s == NULL)
			{
				m_text = "(null)";
				return;
			}
			for (const char *p = s; *p; ++p)
			{
				if (IsDBCSLeadByteEx(cp, (BYTE)*p))
				{
					// A lead byte must be followed by a trail byte that is not ' (see the DBCS note).
					if (p[1] == '\0' || p[1] == '\'')
					{
						m_failed = true;
						return;
					}
					m_text += *p;
					++p;
					m_text += *p;
					continue;
				}
				if (*p == '\'')
					m_text += '\'';
				m_text += *p;
			}
		}
		catch (...)
		{
			m_failed = true;
		}
	}
	const char *c_str() const { return m_failed ? sqlsafe_detail::kInvalid : m_text.c_str(); }
private:
	std::string m_text;
	bool m_failed;
};

// Varargs cannot take a class, so SqlLit is a macro that yields the char pointer of a temporary.
#define SqlLit(s) (SqlLitText(s).c_str())
// For the unit tests: the same with an explicit code page.
#define SqlLitCp(s, cp) (SqlLitText((s), (cp)).c_str())

// Trailing spaces are allowed and kept: a char(N) column (e.g. a channel TABLE_NAME) comes back padded,
// and the original put the padded value into the SQL as it was. Spaces elsewhere are refused.
inline const char *SqlIdent(const char *s)
{
	if (s == NULL || *s == '\0' || *s == ' ')
		return sqlsafe_detail::kInvalid;
	size_t n = 0;
	const char *p = s;
	for (; *p && *p != ' '; ++p, ++n)
	{
		char c = *p;
		bool ok = (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '_';
		if (!ok || n >= SQL_IDENT_MAX)
			return sqlsafe_detail::kInvalid;
	}
	for (; *p; ++p)
	{
		if (*p != ' ')
			return sqlsafe_detail::kInvalid;
	}
	return s;
}

inline const char *SqlInt(const char *s)
{
	if (s == NULL)
		return sqlsafe_detail::kInvalid;
	const char *p = s;
	if (*p == '-')
		++p;
	size_t n = 0;
	for (; *p; ++p, ++n)
	{
		if (*p < '0' || *p > '9' || n >= 10)
			return sqlsafe_detail::kInvalid;
	}
	return n == 0 ? sqlsafe_detail::kInvalid : s;
}

// Bounded sprintf for SQL text. True only when the whole text fits in cap bytes (with its NUL) and holds
// no invalid marker. On false, dst is "" (when cap > 0).
inline bool SqlFormatV(char *dst, size_t cap, const char *fmt, va_list ap)
{
	if (dst == NULL || cap == 0)
		return false;
	int n = _vsnprintf_s(dst, cap, _TRUNCATE, fmt, ap);
	if (n < 0 || (size_t)n >= cap || memchr(dst, sqlsafe_detail::kInvalidByte, (size_t)n) != NULL)
	{
		dst[0] = '\0';
		return false;
	}
	return true;
}

inline bool SqlFormat(char *dst, size_t cap, const char *fmt, ...)
{
	va_list ap;
	va_start(ap, fmt);
	bool ok = SqlFormatV(dst, cap, fmt, ap);
	va_end(ap);
	return ok;
}

// Bounded copy for fixed buffers (phase 009 Step 3): true only when src fits whole; never truncates.
// On false, dst is "" (when cap > 0). NULL src is false.
inline bool SafeCopy(char *dst, size_t cap, const char *src)
{
	if (dst == NULL || cap == 0)
		return false;
	if (src == NULL)
	{
		dst[0] = '\0';
		return false;
	}
	size_t n = strlen(src);
	if (n >= cap)
	{
		dst[0] = '\0';
		return false;
	}
	memcpy(dst, src, n + 1);
	return true;
}
