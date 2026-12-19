#pragma once

#include <Windows.h>
#include <string>
#include <vector>

namespace Localization
{
	void init(const std::string &lang);
	bool isVietnamese();
	const std::string &language();

	// Resolve a game data relative path to ".\vi\<rel>" when Vietnamese is active and present on disk.
	std::string resolvePath(const char *path);

	// Translate an English/ASCII display string slice into UTF-8 Vietnamese when active.
	// Returns true and writes to 'out' when a translation is applied; leaves 'out' untouched otherwise.
	bool translateDisplay(const char *src, int len, std::string &out);

	// Translate an item's display name by exact item CODE (falling back to exact string map).
	bool translateItemName(DWORD code, const char *origName, std::string &out);

	// Measure rendered pixel width using active BMFont/GDI hook metrics.
	int measureTextWidth(const char *str, HFONT fontHandle = nullptr);

	// Wrap a single line on word boundaries (UTF-8 safe) so each output line fits within maxWidthPx.
	void wrapLineByWidth(const std::string &line, int maxWidthPx, HFONT fontHandle, std::vector<std::string> &outLines);
}
