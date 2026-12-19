#include "Localization.h"

#include <algorithm>
#include <cctype>
#include <cstdint>
#include <fstream>
#include <unordered_map>
#include <vector>

namespace
{
	struct PatternRule
	{
		std::vector<std::string> enParts; // N+1 literal pieces around N "{}" slots
		std::vector<std::string> viParts;
		int score = 0;
	};

	bool g_viActive = false;
	std::string g_lang = "en";
	std::unordered_map<std::string, std::string> g_exactMap;
	std::unordered_map<uint32_t, std::string> g_itemsByCode;
	std::vector<PatternRule> g_patterns;

	std::string toLowerAscii(std::string s)
	{
		for (char &ch : s)
			ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
		return s;
	}

	bool isFilePresent(const char *path)
	{
		DWORD attr = GetFileAttributesA(path);
		return attr != INVALID_FILE_ATTRIBUTES && !(attr & FILE_ATTRIBUTE_DIRECTORY);
	}

	std::string unescapeField(const std::string &raw)
	{
		std::string out;
		out.reserve(raw.size());
		for (size_t i = 0; i < raw.size(); ++i)
		{
			if (raw[i] == '\\' && i + 1 < raw.size())
			{
				char next = raw[i + 1];
				if (next == 't') { out.push_back('\t'); ++i; continue; }
				if (next == 'n') { out.push_back('\n'); ++i; continue; }
				if (next == 'r') { out.push_back('\r'); ++i; continue; }
				if (next == '\\') { out.push_back('\\'); ++i; continue; }
			}
			out.push_back(raw[i]);
		}
		return out;
	}

	bool hasValidUtf8Multibyte(const char *s, int len)
	{
		bool seenMulti = false;
		for (int i = 0; i < len;)
		{
			unsigned char c = static_cast<unsigned char>(s[i]);
			if (c < 0x80)
			{
				++i;
				continue;
			}
			int seqLen = 0;
			if ((c & 0xE0) == 0xC0) seqLen = 2;
			else if ((c & 0xF0) == 0xE0) seqLen = 3;
			else if ((c & 0xF8) == 0xF0) seqLen = 4;
			else return false;

			if (i + seqLen > len) return false;
			for (int k = 1; k < seqLen; ++k)
			{
				if ((static_cast<unsigned char>(s[i + k]) & 0xC0) != 0x80)
					return false;
			}
			seenMulti = true;
			i += seqLen;
		}
		return seenMulti;
	}

	std::vector<std::string> splitTemplate(const std::string &tmpl)
	{
		std::vector<std::string> parts;
		size_t pos = 0;
		while (true)
		{
			size_t found = tmpl.find("{}", pos);
			if (found == std::string::npos)
			{
				parts.push_back(tmpl.substr(pos));
				break;
			}
			parts.push_back(tmpl.substr(pos, found - pos));
			pos = found + 2;
		}
		return parts;
	}

	void loadExactTsv(const char *path, bool overwrite)
	{
		std::ifstream in(path, std::ios::in | std::ios::binary);
		if (!in.is_open()) return;

		std::string line;
		while (std::getline(in, line))
		{
			if (!line.empty() && line.back() == '\r')
				line.pop_back();
			if (line.empty() || line[0] == '#')
				continue;

			size_t tab = line.find('\t');
			if (tab == std::string::npos) continue;

			std::string key = unescapeField(line.substr(0, tab));
			std::string val = unescapeField(line.substr(tab + 1));
			if (key.empty() || val.empty()) continue;

			if (overwrite || g_exactMap.find(key) == g_exactMap.end())
				g_exactMap[key] = val;
		}
	}

	void loadItemsTsv(const char *path)
	{
		std::ifstream in(path, std::ios::in | std::ios::binary);
		if (!in.is_open()) return;

		std::string line;
		while (std::getline(in, line))
		{
			if (!line.empty() && line.back() == '\r')
				line.pop_back();
			if (line.empty() || line[0] == '#')
				continue;

			size_t t1 = line.find('\t');
			if (t1 == std::string::npos) continue;
			size_t t2 = line.find('\t', t1 + 1);
			if (t2 == std::string::npos) continue;

			std::string codeHex = line.substr(0, t1);
			std::string enName = unescapeField(line.substr(t1 + 1, t2 - t1 - 1));
			std::string viName = unescapeField(line.substr(t2 + 1));
			if (viName.empty()) continue;

			if (!codeHex.empty())
			{
				uint32_t code = static_cast<uint32_t>(std::strtoul(codeHex.c_str(), nullptr, 16));
				if (code != 0)
					g_itemsByCode[code] = viName;
			}
			if (!enName.empty() && g_exactMap.find(enName) == g_exactMap.end())
				g_exactMap[enName] = viName;
		}
	}

	void loadPatternsTsv(const char *path)
	{
		std::ifstream in(path, std::ios::in | std::ios::binary);
		if (!in.is_open()) return;

		std::string line;
		while (std::getline(in, line))
		{
			if (!line.empty() && line.back() == '\r')
				line.pop_back();
			if (line.empty() || line[0] == '#')
				continue;

			size_t tab = line.find('\t');
			if (tab == std::string::npos) continue;

			std::string enTmpl = unescapeField(line.substr(0, tab));
			std::string viTmpl = unescapeField(line.substr(tab + 1));
			if (enTmpl.empty() || viTmpl.empty()) continue;

			PatternRule rule;
			rule.enParts = splitTemplate(enTmpl);
			rule.viParts = splitTemplate(viTmpl);
			if (rule.enParts.size() < 2 || rule.enParts.size() != rule.viParts.size())
				continue;

			int litLen = 0;
			for (const std::string &p : rule.enParts)
				litLen += static_cast<int>(p.size());
			if (litLen < 2) continue;

			rule.score = litLen * 100 - static_cast<int>(rule.enParts.size() - 1);
			g_patterns.push_back(std::move(rule));
		}

		std::sort(g_patterns.begin(), g_patterns.end(),
			[](const PatternRule &a, const PatternRule &b) { return a.score > b.score; });
	}

	bool tryExactLookup(const std::string &text, std::string &out)
	{
		auto it = g_exactMap.find(text);
		if (it != g_exactMap.end())
		{
			out = it->second;
			return true;
		}

		// Try trimmed leading/trailing horizontal spaces while keeping wrappers intact.
		size_t lead = 0;
		while (lead < text.size() && (text[lead] == ' ' || text[lead] == '\t'))
			++lead;
		size_t trail = text.size();
		while (trail > lead && (text[trail - 1] == ' ' || text[trail - 1] == '\t'))
			--trail;

		if (lead > 0 || trail < text.size())
		{
			std::string core = text.substr(lead, trail - lead);
			it = g_exactMap.find(core);
			if (it != g_exactMap.end())
			{
				out = text.substr(0, lead) + it->second + text.substr(trail);
				return true;
			}
		}

		// Try stripping a trailing ':' when base key matches.
		if (trail > lead + 1 && text[trail - 1] == ':')
		{
			std::string coreNoColon = text.substr(lead, trail - lead - 1);
			it = g_exactMap.find(coreNoColon);
			if (it != g_exactMap.end())
			{
				out = text.substr(0, lead) + it->second + ":" + text.substr(trail);
				return true;
			}
		}

		return false;
	}

	bool matchPattern(const PatternRule &rule, const std::string &input, std::vector<std::string> &captures)
	{
		const auto &parts = rule.enParts;
		if (input.size() < parts[0].size() || input.compare(0, parts[0].size(), parts[0]) != 0)
			return false;

		const std::string &tail = parts.back();
		if (input.size() < parts[0].size() + tail.size())
			return false;
		if (!tail.empty() && input.compare(input.size() - tail.size(), tail.size(), tail) != 0)
			return false;

		captures.clear();
		size_t pos = parts[0].size();
		size_t limit = input.size() - tail.size();

		for (size_t i = 1; i + 1 < parts.size(); ++i)
		{
			const std::string &sep = parts[i];
			size_t found = sep.empty() ? limit : input.find(sep, pos);
			if (found == std::string::npos || found > limit)
				return false;
			captures.push_back(input.substr(pos, found - pos));
			pos = found + sep.size();
		}

		captures.push_back(input.substr(pos, limit - pos));
		return true;
	}

	bool translateSingleSegment(const std::string &text, std::string &out, int depth)
	{
		if (text.empty()) return false;
		if (tryExactLookup(text, out)) return true;

		if (depth > 0) return false;

		std::vector<std::string> captures;
		for (const PatternRule &rule : g_patterns)
		{
			if (!matchPattern(rule, text, captures))
				continue;

			out = rule.viParts[0];
			for (size_t i = 0; i < captures.size(); ++i)
			{
				std::string subOut;
				if (!captures[i].empty() && tryExactLookup(captures[i], subOut))
					out += subOut;
				else
					out += captures[i];
				out += rule.viParts[i + 1];
			}
			return true;
		}

		return false;
	}
}

namespace Localization
{
	void init(const std::string &lang)
	{
		g_exactMap.clear();
		g_itemsByCode.clear();
		g_patterns.clear();

		std::string norm = toLowerAscii(lang);
		if (norm == "vi" || norm == "vietnamese")
		{
			g_lang = "vi";
			g_viActive = true;

			loadExactTsv(".\\vi\\strings.tsv", true);
			loadExactTsv(".\\vi\\names.tsv", false);
			loadExactTsv(".\\vi\\npc_chats.tsv", false);
			loadItemsTsv(".\\vi\\items.tsv");
			loadPatternsTsv(".\\vi\\patterns.tsv");
		}
		else
		{
			g_lang = "en";
			g_viActive = false;
		}
	}

	bool isVietnamese()
	{
		return g_viActive;
	}

	const std::string &language()
	{
		return g_lang;
	}

	std::string resolvePath(const char *path)
	{
		if (!path || !path[0])
			return std::string();

		if (!g_viActive)
			return std::string(path);

		std::string rel(path);
		for (char &ch : rel)
		{
			if (ch == '/') ch = '\\';
		}

		// Preserve absolute paths (drive letter or UNC paths).
		if ((rel.size() >= 2 && rel[1] == ':') || (rel.size() >= 2 && rel[0] == '\\' && rel[1] == '\\'))
			return rel;

		while (rel.size() >= 2 && rel[0] == '.' && rel[1] == '\\')
			rel.erase(0, 2);
		while (!rel.empty() && rel[0] == '\\')
			rel.erase(0, 1);

		if (rel.size() >= 3 &&
			(rel[0] == 'v' || rel[0] == 'V') &&
			(rel[1] == 'i' || rel[1] == 'I') &&
			rel[2] == '\\')
		{
			return ".\\" + rel;
		}

		std::string candidate = ".\\vi\\" + rel;
		if (isFilePresent(candidate.c_str()))
			return candidate;

		return std::string(path);
	}

	bool translateDisplay(const char *src, int len, std::string &out)
	{
		if (!g_viActive || !src)
			return false;

		int actualLen = len;
		if (actualLen < 0)
			actualLen = static_cast<int>(strlen(src));
		if (actualLen <= 0)
			return false;

		if (hasValidUtf8Multibyte(src, actualLen))
			return false;

		std::string input(src, static_cast<size_t>(actualLen));
		if (translateSingleSegment(input, out, 0))
			return true;

		if (input.find('\n') == std::string::npos && input.find('\r') == std::string::npos)
			return false;

		std::string combined;
		bool anyChanged = false;
		size_t pos = 0;
		while (pos < input.size())
		{
			size_t br = input.find_first_of("\r\n", pos);
			std::string line = (br == std::string::npos) ? input.substr(pos) : input.substr(pos, br - pos);
			std::string lineOut;
			if (translateSingleSegment(line, lineOut, 0))
			{
				combined += lineOut;
				anyChanged = true;
			}
			else
			{
				combined += line;
			}
			if (br == std::string::npos) break;
			combined.push_back(input[br]);
			pos = br + 1;
		}

		if (anyChanged)
		{
			out = std::move(combined);
			return true;
		}
		return false;
	}

	bool translateItemName(DWORD code, const char *origName, std::string &out)
	{
		if (!g_viActive || !origName || !origName[0])
			return false;

		int len = static_cast<int>(strlen(origName));
		if (hasValidUtf8Multibyte(origName, len))
			return false;

		if (translateDisplay(origName, len, out))
			return true;

		auto it = g_itemsByCode.find(static_cast<uint32_t>(code));
		if (it != g_itemsByCode.end())
		{
			out = it->second;
			return true;
		}

		return false;
	}

	int measureTextWidth(const char *str, HFONT fontHandle)
	{
		if (!str || !str[0])
			return 0;

		if (fontHandle)
			SelectObject(NULL, fontHandle);

		SIZE sz = {};
		int len = lstrlenA(str);
		if (GetTextExtentPoint32A(NULL, str, len, &sz) && sz.cx > 0)
			return static_cast<int>(sz.cx);

		return len * 7;
	}

	void wrapLineByWidth(const std::string &line, int maxWidthPx, HFONT fontHandle, std::vector<std::string> &outLines)
	{
		if (line.empty() || maxWidthPx <= 0 || measureTextWidth(line.c_str(), fontHandle) <= maxWidthPx)
		{
			outLines.push_back(line);
			return;
		}

		size_t lead = 0;
		while (lead < line.size() && line[lead] == ' ')
			++lead;

		if (lead >= line.size())
		{
			outLines.push_back(std::string());
			return;
		}

		std::string indent = (lead <= 8) ? line.substr(0, lead) : std::string();
		std::string current = indent;
		size_t pos = lead;

		while (pos < line.size())
		{
			while (pos < line.size() && line[pos] == ' ')
				++pos;
			if (pos >= line.size())
				break;

			size_t nextSpace = line.find(' ', pos);
			std::string word = (nextSpace == std::string::npos) ? line.substr(pos) : line.substr(pos, nextSpace - pos);
			pos = (nextSpace == std::string::npos) ? line.size() : nextSpace + 1;

			std::string candidate = (current == indent) ? (current + word) : (current + " " + word);
			if (measureTextWidth(candidate.c_str(), fontHandle) <= maxWidthPx)
			{
				current = std::move(candidate);
			}
			else
			{
				if (current.size() > indent.size())
				{
					outLines.push_back(current);
					current = indent + word;
				}
				else
				{
					outLines.push_back(candidate);
					current = indent;
				}
			}
		}

		if (current.size() > indent.size() || outLines.empty())
			outLines.push_back(current);
	}
}
