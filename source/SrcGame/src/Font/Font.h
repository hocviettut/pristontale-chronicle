#ifndef FONT_H
#define FONT_H


#ifndef _W_SERVER

#define BMFONT

#ifdef BMFONT

#include <Windows.h>
#include <cstdint>
#include <string>
#include <unordered_map>

enum Weight : uint8_t
{
	normal,
	bold
};

enum class Style : uint8_t
{
	normal,
	italic
};

class Font
{
private:
	struct CharDescriptor
	{
		//clean 16 bytes
		unsigned short x, y;
		unsigned short width, height;
		float xOffset, yOffset;
		float xAdvance;
		unsigned short page;

		CharDescriptor() : x(0), y(0), width(0), height(0), xOffset(0), yOffset(0),
			xAdvance(0), page(0)
		{
		}
	};
	struct Charset
	{
		unsigned short lineHeight;
		unsigned short base;
		unsigned short width, height;
		unsigned short pages;
		CharDescriptor chars[256];
		std::unordered_map<uint32_t, CharDescriptor> unicodeChars;

		Charset()
		{
			lineHeight = 0;
			base = 0;
			width = 0;
			height = 0;
			pages = 0;

			ZeroMemory(&chars, sizeof(chars));
		}

		const CharDescriptor* findChar(uint32_t codepoint) const
		{
			if(codepoint < 256)
				return &chars[codepoint];
			auto it = unicodeChars.find(codepoint);
			if(it != unicodeChars.end())
				return &it->second;
			if(chars['?'].width > 0 || chars['?'].xAdvance > 0)
				return &chars['?'];
			return &chars[' '];
		}
	};

	std::string filename; // xxx.fnt	
	int texture;          // font material texture
	std::string texturename;

	Weight weight;


	COLORREF colour;      // colour of the letters

	Charset *charsetDesc; // Hold the font info

	bool released; // verify if you've already released font resources before quitting. If released == false, destructor is going to invoke release()

public:
	Font();
	~Font();

	bool initialize(const char* filename, const char* texturename);
	bool reset();
	bool release();

	void setTextColour(COLORREF colour);
	COLORREF getTextColour() const;
	bool drawText(const std::string &text, int x, int y, int count = 0);

	unsigned int getTextWidth(const char*text, int count = 0);
	unsigned int getTextHeight(const char*text, int count = 0);

private:
	bool loadTexture(const char* name);
	bool parse(std::istream& stream);

};

extern Font *font[2];

#endif

#endif // _W_SERVER

#endif // FONT_H
