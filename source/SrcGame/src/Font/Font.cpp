#include "Font.h"
#include <Windows.h>
#include <string>
#include <sstream>
#include <fstream>
#include "smLib3d\smd3d.h"

#ifndef _W_SERVER
#ifdef BMFONT

Font *font[2];

namespace
{
	uint32_t nextUtf8Codepoint(const char *s, int len, int &pos)
	{
		unsigned char c0 = static_cast<unsigned char>(s[pos]);
		if(c0 < 0x80)
		{
			++pos;
			return c0;
		}
		if((c0 & 0xE0) == 0xC0 && pos + 1 < len)
		{
			unsigned char c1 = static_cast<unsigned char>(s[pos + 1]);
			if((c1 & 0xC0) == 0x80)
			{
				uint32_t cp = ((c0 & 0x1Fu) << 6) | (c1 & 0x3Fu);
				if(cp >= 0x80)
				{
					pos += 2;
					return cp;
				}
			}
		}
		else if((c0 & 0xF0) == 0xE0 && pos + 2 < len)
		{
			unsigned char c1 = static_cast<unsigned char>(s[pos + 1]);
			unsigned char c2 = static_cast<unsigned char>(s[pos + 2]);
			if((c1 & 0xC0) == 0x80 && (c2 & 0xC0) == 0x80)
			{
				uint32_t cp = ((c0 & 0x0Fu) << 12) | ((c1 & 0x3Fu) << 6) | (c2 & 0x3Fu);
				if(cp >= 0x800)
				{
					pos += 3;
					return cp;
				}
			}
		}
		else if((c0 & 0xF8) == 0xF0 && pos + 3 < len)
		{
			unsigned char c1 = static_cast<unsigned char>(s[pos + 1]);
			unsigned char c2 = static_cast<unsigned char>(s[pos + 2]);
			unsigned char c3 = static_cast<unsigned char>(s[pos + 3]);
			if((c1 & 0xC0) == 0x80 && (c2 & 0xC0) == 0x80 && (c3 & 0xC0) == 0x80)
			{
				uint32_t cp = ((c0 & 0x07u) << 18) | ((c1 & 0x3Fu) << 12) | ((c2 & 0x3Fu) << 6) | (c3 & 0x3Fu);
				if(cp >= 0x10000 && cp <= 0x10FFFF)
				{
					pos += 4;
					return cp;
				}
			}
		}
		++pos;
		return c0;
	}
}

Font::Font()
{
	charsetDesc = new Charset();
	texture = 0;
	released = false;
	colour = 0;

	filename.clear();
	texturename.clear();
}
Font::~Font()
{
	if(!released)
	{
		release();
	}

}

bool Font::initialize(const char* filename, const char* texturename)
{
	if(!filename)
	{
		Log::getInstance()->output(LOG_ERROR, "[Font Error]: Font name cannot be empty. [%s]", filename);
		return false;
	}

	this->filename = filename;
	this->texturename = texturename ? texturename : "";

	loadTexture(this->texturename.c_str());

	std::ifstream file(filename, std::ios::in);

	if(file.is_open())
	{
		parse(file);

		file.close();

		return true;
	}

	return false;
}
bool Font::parse(std::istream& stream)
{
	std::string Line;
	std::string Read, Key, Value;
	std::size_t i;

	while(std::getline(stream, Line))
	{
		std::stringstream LineStream;
		LineStream << Line;

		Read.clear();
		LineStream >> Read;

		if(Read == "common")
		{
			while(LineStream >> Read)
			{
				i = Read.find('=');
				if(i == std::string::npos) continue;
				Key = Read.substr(0, i);
				Value = Read.substr(i + 1);

				std::stringstream Converter(Value);
				if(Key == "lineHeight")
					Converter >> charsetDesc->lineHeight;
				else if(Key == "base")
					Converter >> charsetDesc->base;
				else if(Key == "scaleW")
					Converter >> charsetDesc->width;
				else if(Key == "scaleH")
					Converter >> charsetDesc->height;
				else if(Key == "pages")
					Converter >> charsetDesc->pages;
			}
		}
		else if(Read == "char")
		{
			unsigned int CharID = 0;
			CharDescriptor desc;

			while(LineStream >> Read)
			{
				i = Read.find('=');
				if(i == std::string::npos) continue;
				Key = Read.substr(0, i);
				Value = Read.substr(i + 1);

				std::stringstream Converter(Value);
				if(Key == "id")
					Converter >> CharID;
				else if(Key == "x")
					Converter >> desc.x;
				else if(Key == "y")
					Converter >> desc.y;
				else if(Key == "width")
					Converter >> desc.width;
				else if(Key == "height")
					Converter >> desc.height;
				else if(Key == "xoffset")
					Converter >> desc.xOffset;
				else if(Key == "yoffset")
					Converter >> desc.yOffset;
				else if(Key == "xadvance")
					Converter >> desc.xAdvance;
				else if(Key == "page")
					Converter >> desc.page;
			}

			if(CharID < 256)
				charsetDesc->chars[CharID] = desc;
			else
				charsetDesc->unicodeChars[CharID] = desc;
		}
	}

	return true;
}
unsigned int Font::getTextWidth(const char * text, int count)
{
	if(!text || !charsetDesc)
		return 0;

	if(count <= 0)
	{
		count = static_cast<int>(strlen(text));
	}

	float x = 0;
	int i = 0;
	while(i < count)
	{
		uint32_t cp = nextUtf8Codepoint(text, count, i);
		const CharDescriptor *ch = charsetDesc->findChar(cp);
		x += ch->xAdvance;
	}

	return static_cast<unsigned int>(x);
}

unsigned int Font::getTextHeight(const char * text, int count)
{
	if(!text || !charsetDesc)
		return 0;

	if(count <= 0)
	{
		count = static_cast<int>(strlen(text));
	}

	unsigned int height = 0;

	if(count > 0)
	{
		int pos = 0;
		uint32_t cp = nextUtf8Codepoint(text, count, pos);
		height = charsetDesc->findChar(cp)->height;
		if(height == 0)
			height = charsetDesc->lineHeight;
	}

	return height;
}


bool Font::reset()
{
	return loadTexture(texturename.c_str());
}
bool Font::release()
{
	filename.clear();

	if(charsetDesc)
	{
		delete charsetDesc;
		charsetDesc = nullptr;
	}

	colour = NULL;

	released = true;

	return true;
}
void Font::setTextColour(COLORREF colour)
{
	byte alpha = 255;
	byte red = RGB_GETBLUE(colour);
	byte green = RGB_GETGREEN(colour);
	byte blue = RGB_GETRED(colour);

	this->colour = RGBA_MAKE(red, green, blue, alpha);
}
COLORREF Font::getTextColour() const
{
	return colour;
}
bool Font::drawText(const std::string &text, int x, int y, int count)
{
	if(!charsetDesc || charsetDesc->width == 0 || charsetDesc->height == 0)
		return false;

	float curX = static_cast<float>(x);

	if(count <= 0)
	{
		count = static_cast<int>(text.length());
	}

	renderDevice.BeginScene();

	int i = 0;
	const char *raw = text.c_str();
	while(i < count)
	{
		uint32_t cp = nextUtf8Codepoint(raw, count, i);
		const CharDescriptor *ch = charsetDesc->findChar(cp);

		DRZD3DTLVERTEX vertex[4];

		for(int cnt = 0; cnt < 4; cnt++)
		{
			vertex[cnt].sz = 0;
			vertex[cnt].rhw = 1;
			vertex[cnt].color = getTextColour();
			vertex[cnt].specular = NULL;
		}

		unsigned short charX = ch->x;
		unsigned short charY = ch->y;
		unsigned short width = ch->width;
		unsigned short height = ch->height;
		float offsetX = ch->xOffset;
		float offsetY = ch->yOffset;
		float xAdvance = ch->xAdvance;

		//upper left
		vertex[0].tu = static_cast<float>(charX) / static_cast<float>(charsetDesc->width);
		vertex[0].tv = static_cast<float>(charY) / static_cast<float>(charsetDesc->height);
		vertex[0].sx = static_cast<float>(curX + offsetX);
		vertex[0].sy = static_cast<float>(y + offsetY);

		//upper right
		vertex[1].tu = static_cast<float>(charX + width) / static_cast<float>(charsetDesc->width);
		vertex[1].tv = static_cast<float>(charY) / static_cast<float>(charsetDesc->height);
		vertex[1].sx = static_cast<float>(curX + width + offsetX);
		vertex[1].sy = static_cast<float>(y + offsetY);

		//lower left
		vertex[2].tu = static_cast<float>(charX) / static_cast<float>(charsetDesc->width);
		vertex[2].tv = static_cast<float>(charY + height) / static_cast<float>(charsetDesc->height);
		vertex[2].sx = static_cast<float>(curX + offsetX);
		vertex[2].sy = static_cast<float>(y + height + offsetY);

		//lower right
		vertex[3].tu = static_cast<float>(charX + width) / static_cast<float>(charsetDesc->width);
		vertex[3].tv = static_cast<float>(charY + height) / static_cast<float>(charsetDesc->height);
		vertex[3].sx = static_cast<float>(curX + width + offsetX);
		vertex[3].sy = static_cast<float>(y + height + offsetY);

		if(renderDevice.IsDevice() != NULL && smMaterial[texture].smTexture[0] && smMaterial[texture].smTexture[0]->lpD3DTexture)
		{
			renderDevice.SetRenderState(D3DRENDERSTATE_CULLMODE, D3DCULL_NONE);

			renderDevice.SetTextureStageState(0, D3DTSS_MINFILTER, D3DTFN_POINT);
			renderDevice.SetTextureStageState(0, D3DTSS_MAGFILTER, D3DTFG_POINT);

			renderDevice.SetTexture(0, smMaterial[texture].smTexture[0]->lpD3DTexture);
			renderDevice.DrawPrimitive(D3DPT_TRIANGLESTRIP, D3DFVF_TLVERTEX, vertex, 4, NULL);
		}

		curX += xAdvance;
	}

	renderDevice.EndScene();

	return true;
}
bool Font::loadTexture(const char* name)
{
	texture = CreateTextureMaterial(const_cast<char*>(name), NULL, 0, 0, 0, SMMAT_BLEND_ALPHA);

	return true;
}

#endif
#endif
