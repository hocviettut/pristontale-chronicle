#include "Hook.h"
#include "vtablehook.h"
#include <Windows.h>
#include "Font\Font.h"
#include "Localization\Localization.h"
#include "smLib3d\smDsx.h"
#include "NetType.h"

#include <iostream>

using namespace std;

#ifndef _W_SERVER
#ifdef BMFONT

Weight weight = Weight::normal;

void *Detour(BYTE *source, const BYTE *destination, const int length)
{
	DWORD back;

	void *memory = VirtualAlloc(NULL, length + 5, MEM_RESERVE | MEM_COMMIT, PAGE_EXECUTE_READWRITE);

	BYTE *jmp = (BYTE*)memory;


	VirtualProtect(source, length, PAGE_READWRITE, &back);
	memcpy(jmp, source, length);

	jmp += length;

	jmp[0] = 0xE9;
	*(DWORD*)(jmp + 1) = (DWORD)(source + length - jmp) - 5;

	source[0] = 0xE9;
	*(DWORD*)(source + 1) = (DWORD)(destination - source) - 5;

	VirtualProtect(source, length, back, &back);

	return (jmp - length);
}

BOOL WINAPI hook_DeleteObject(HGDIOBJ hObject)
{
	if(hObject != (HGDIOBJ)0x11111111 && hObject != (HGDIOBJ)0x22222222)
		return _DeleteObject(hObject);
	else
		return 0;
}

HGDIOBJ WINAPI hook_SelectObject(HDC hdc, HGDIOBJ hgdiobj)
{

	if(hgdiobj == (HGDIOBJ)0x11111111)
	{
		weight = Weight::normal;
	}
	else if(hgdiobj == (HGDIOBJ)0x22222222)
	{
		weight = Weight::bold;
	}
	else
	{
		return _SelectObject(hdc, hgdiobj);
	}

	return 0;
}

int WINAPI hook_SetBkMode(HDC hdc, int iBkMode)
{
	return 0;
}

COLORREF WINAPI hook_SetTextColor(HDC hdc, COLORREF crColor)
{
	COLORREF prevColor = NULL;

	if(font[weight])
	{
		prevColor = font[weight]->getTextColour();

		font[weight]->setTextColour(crColor);
	}

	return prevColor;
}

BOOL WINAPI hook_TextOut(HDC hdc, int nXStart, int nYStart, LPCTSTR lpString, int cchString)
{

	if(font[weight] && lpString)
	{
		int len = (cchString >= 0) ? cchString : lstrlenA(lpString);
		if(len > 0)
		{
			std::string translated;
			if(Localization::isVietnamese() && Localization::translateDisplay(lpString, len, translated))
				font[weight]->drawText(translated, nXStart, nYStart, static_cast<int>(translated.length()));
			else
				font[weight]->drawText(std::string(lpString, len), nXStart, nYStart, len);
		}
	}

	return TRUE;
}

HBITMAP WINAPI hook_CreateCompatibleBitmap(HDC hdc, int nWidth, int nHeight)
{
	return _CreateCompatibleBitmap(hdc, nWidth, nHeight);
	//return 0;
}

HDC WINAPI hook_CreateCompatibleDC(HDC hdc)
{
	return _CreateCompatibleDC(hdc);
	//return HDC(0x4);
}

// This hook makes the DirectDrawCreate call return an error
HDC WINAPI hook_CreateDC(LPCTSTR lpszDriver, LPCTSTR lpszDevice, LPCTSTR lpszOutput, const DEVMODE *lpInitData)
{
	return _CreateDC(lpszDriver, lpszDevice, lpszOutput, lpInitData);
}

HBRUSH WINAPI hook_CreateSolidBrush(COLORREF crColor)
{
	return _CreateSolidBrush(crColor);
}

int WINAPI hook_SetDIBitsToDevice(HDC hdc, int XDest, int YDest, DWORD dwWidth, DWORD dwHeight, int XSrc, int YSrc, UINT uStartScan, UINT cScanLines, const VOID*lpvBits, const BITMAPINFO *lpbmi, UINT fuColorUse)
{
	if(hdc)
		return _SetDIBitsToDevice(hdc, XDest, YDest, dwWidth, dwHeight, XSrc, YSrc, uStartScan, cScanLines, lpvBits, lpbmi, fuColorUse);
	else
		return 0;
}

HGDIOBJ WINAPI hook_GetStockObject(int fnObject)
{
	return 0;
}

HFONT WINAPI hook_CreateFont(int nHeight, int nWidth, int nEscapement, int nOrientation, int fnWeight, DWORD fdwItalic, DWORD fdwUnderline, DWORD fdwStrikeOut, DWORD fdwCharSet, DWORD fdwOutputPrecision, DWORD fdwClipPrecision, DWORD fdwQuality, DWORD fdwPitchAndFamily, LPCTSTR lpszFace)
{
	if(fnWeight == FW_THIN)
	{
		return HFONT(0x11111111);
	}
	else if(fnWeight == FW_ULTRABOLD)
	{
		return HFONT(0x22222222);
	}



	return HFONT(0x11111111);
}

BOOL WINAPI hook_GetTextExtentPoint(HDC Chdc, LPCTSTR lpString, int cbString, LPSIZE lpSize)
{
	if(font[weight] && lpString && lpSize)
	{
		int len = (cbString >= 0) ? cbString : lstrlenA(lpString);
		std::string translated;
		const char *target = lpString;
		int targetLen = len;
		if(len > 0 && Localization::isVietnamese() && Localization::translateDisplay(lpString, len, translated))
		{
			target = translated.c_str();
			targetLen = static_cast<int>(translated.length());
		}

		unsigned int width = font[weight]->getTextWidth(target, targetLen);
		unsigned int height = font[weight]->getTextHeight(target, targetLen);

		lpSize->cx = width;
		lpSize->cy = height;

		return TRUE;
	}

	return FALSE;
}

BOOL WINAPI hook_GetTextExtentPoint32(HDC hdc, LPCTSTR lpString, int c, LPSIZE lpSize)
{
	return hook_GetTextExtentPoint(hdc, lpString, c, lpSize);
}

int WINAPI hook_GetObject(HGDIOBJ hgdiobj, int cbBuffer, LPVOID lpvObject)
{
	return 0;
}

int WINAPI hook_GetDIBits(HDC hdc, HBITMAP hbmp, UINT uStartScan, UINT cScanLines, LPVOID lpvBits, LPBITMAPINFO lpbi, UINT uUsage)
{
	return 0;
}

int WINAPI hook_DeleteDC(HDC hdc)
{
	if(hdc)
		return _DeleteDC(hdc);
	else
		return 0;
}



void hooks()
{
	_GetTextExtentPoint32 = (H_GetTextExtentPoint32)GetProcAddress(GetModuleHandle("GDI32.dll"), "GetTextExtentPoint32A");
	_GetTextExtentPoint32 = (H_GetTextExtentPoint32)Detour((BYTE*)_GetTextExtentPoint32, (BYTE*)&hook_GetTextExtentPoint32, 5);

	_GetTextExtentPoint = (H_GetTextExtentPoint)GetProcAddress(GetModuleHandle("GDI32.dll"), "GetTextExtentPointA");
	_GetTextExtentPoint = (H_GetTextExtentPoint)Detour((BYTE*)_GetTextExtentPoint, (BYTE*)&hook_GetTextExtentPoint, 5);

	_SelectObject = (H_SelectObject)GetProcAddress(GetModuleHandle("GDI32.dll"), "SelectObject");
	_SelectObject = (H_SelectObject)Detour((BYTE*)_SelectObject, (BYTE*)&hook_SelectObject, 5);

	_SetBkMode = (H_SetBkMode)GetProcAddress(GetModuleHandle("GDI32.dll"), "SetBkMode");
	_SetBkMode = (H_SetBkMode)Detour((BYTE*)_SetBkMode, (BYTE*)&hook_SetBkMode, 5);

	_SetTextColor = (H_SetTextColor)GetProcAddress(GetModuleHandle("GDI32.dll"), "SetTextColor");
	_SetTextColor = (H_SetTextColor)Detour((BYTE*)_SetTextColor, (BYTE*)&hook_SetTextColor, 5);

	_TextOut = (H_TextOut)GetProcAddress(GetModuleHandle("GDI32.dll"), "TextOutA");
	_TextOut = (H_TextOut)Detour((BYTE*)_TextOut, (BYTE*)&hook_TextOut, 5);


	_CreateFont = (H_CreateFont)GetProcAddress(GetModuleHandle("GDI32.dll"), "CreateFontA");
	_CreateFont = (H_CreateFont)Detour((BYTE*)_CreateFont, (BYTE*)&hook_CreateFont, 5);
}

#endif
#endif