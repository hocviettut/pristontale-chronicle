#define NOMINMAX
#include "WindowRenderer.h"
#include <gl/GL.h>

#pragma comment(lib, "opengl32.lib")

namespace
{
	// SDL2 is optional. Resolve only the video API from the executable's directory.
	struct SDL_Window;
	struct SDLVideo
	{
		HMODULE dll = LoadLibraryExW(L"SDL2.dll", nullptr, LOAD_LIBRARY_SEARCH_APPLICATION_DIR);
		int (__cdecl *init)(unsigned) = nullptr;
		void (__cdecl *quit)(unsigned) = nullptr;
		int (__cdecl *hint)(const char *, const char *) = nullptr;
		SDL_Window *(__cdecl *wrap)(const void *) = nullptr;
		void (__cdecl *destroy)(SDL_Window *) = nullptr;
		void *(__cdecl *createContext)(SDL_Window *) = nullptr;
		void (__cdecl *deleteContext)(void *) = nullptr;
		void (__cdecl *swap)(SDL_Window *) = nullptr;
		int (__cdecl *interval)(int) = nullptr;
		void *(__cdecl *proc)(const char *) = nullptr;
		static constexpr unsigned video = 0x20;
		bool started = false;

		template<class T> bool load(T &fn, const char *name)
		{
			fn = reinterpret_cast<T>(GetProcAddress(dll, name));
			return fn != nullptr;
		}

		bool start()
		{
			if (!dll || !load(init, "SDL_InitSubSystem") || !load(quit, "SDL_QuitSubSystem") ||
				!load(hint, "SDL_SetHint") || !load(wrap, "SDL_CreateWindowFrom") ||
				!load(destroy, "SDL_DestroyWindow") || !load(createContext, "SDL_GL_CreateContext") ||
				!load(deleteContext, "SDL_GL_DeleteContext") || !load(swap, "SDL_GL_SwapWindow") ||
				!load(interval, "SDL_GL_SetSwapInterval") || !load(proc, "SDL_GL_GetProcAddress"))
				return false;
			started = init(video) == 0;
			return started;
		}

		~SDLVideo()
		{
			if (started)
				quit(video);
			if (dll)
				FreeLibrary(dll);
		}
	};

	GLenum blend(DWORD value)
	{
		switch (value)
		{
		case D3DBLEND_ZERO: return GL_ZERO;
		case D3DBLEND_SRCALPHA: return GL_SRC_ALPHA;
		case D3DBLEND_INVSRCALPHA: return GL_ONE_MINUS_SRC_ALPHA;
		case D3DBLEND_SRCCOLOR: return GL_SRC_COLOR;
		case D3DBLEND_INVSRCCOLOR: return GL_ONE_MINUS_SRC_COLOR;
		default: return GL_ONE;
		}
	}

	class OpenGLRenderer final : public WindowRenderer
	{
		struct Texture final : Image
		{
			GLuint id = 0;
			~Texture() override { glDeleteTextures(1, &id); }
		};
		SDLVideo sdl;
		HWND hwnd = nullptr;
		SDL_Window *window = nullptr;
		void *context = nullptr;
		using Activate = void (APIENTRY *)(GLenum);
		Activate active = nullptr, clientActive = nullptr;
		using Secondary = void (APIENTRY *)(GLint, GLenum, GLsizei, const void *);
		Secondary secondary = nullptr;
		int units = 0, previous = 0;

		static constexpr GLenum texture0 = 0x84C0, combine = 0x8570, combineRGB = 0x8571;
		static constexpr GLenum rgbScale = 0x8573, addSigned = 0x8574, subtract = 0x84E7;
		static constexpr GLenum clampEdge = 0x812F, colorSum = 0x8458, secondaryArray = 0x845E;

	public:
		const char *name() const override { return "opengl"; }

		bool start(HWND handle)
		{
			hwnd = handle;
			if (!sdl.start())
				return false;
			sdl.hint("SDL_VIDEO_FOREIGN_WINDOW_OPENGL", "1");
			window = sdl.wrap(handle);
			if (!window)
				return false;
			context = sdl.createContext(window);
			if (!context)
				return false;
			active = reinterpret_cast<Activate>(sdl.proc("glActiveTexture"));
			clientActive = reinterpret_cast<Activate>(sdl.proc("glClientActiveTexture"));
			secondary = reinterpret_cast<Secondary>(sdl.proc("glSecondaryColorPointer"));
			if (!active || !clientActive || !secondary)
				return false;
			glGetIntegerv(0x84E2, &units); // GL_MAX_TEXTURE_UNITS
			if (units < 1)
				return false;
			sdl.interval(1);
			glMatrixMode(GL_PROJECTION);
			glOrtho(-1, 1, -1, 1, 0, -1);
			glMatrixMode(GL_MODELVIEW);
			glDepthFunc(GL_LEQUAL);
			glEnableClientState(GL_VERTEX_ARRAY);
			glEnableClientState(GL_COLOR_ARRAY);
			glEnableClientState(secondaryArray);
			glEnable(colorSum);
			return true;
		}

		~OpenGLRenderer() override
		{
			releaseImages();
			if (context)
				sdl.deleteContext(context);
			if (window)
				sdl.destroy(window);
		}

		void clear(DWORD flags, DWORD color) override
		{
			RECT rect = {};
			GetClientRect(hwnd, &rect);
			glViewport(0, 0, rect.right, rect.bottom);
			glClearColor(((color >> 16) & 255) / 255.f, ((color >> 8) & 255) / 255.f,
				(color & 255) / 255.f, 1);
			glDepthMask(GL_TRUE);
			glClear((flags & D3DCLEAR_TARGET ? GL_COLOR_BUFFER_BIT : 0) |
				(flags & D3DCLEAR_ZBUFFER ? GL_DEPTH_BUFFER_BIT : 0));
		}

		bool present() override
		{
			sdl.swap(window);
			return true;
		}

		std::unique_ptr<Image> upload(int w, int h, const DWORD *pixels) override
		{
			auto texture = std::make_unique<Texture>();
			active(texture0);
			glGenTextures(1, &texture->id);
			glBindTexture(GL_TEXTURE_2D, texture->id);
			glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, pixels);
			return texture;
		}

		HRESULT submit(const State &s, const Vertex *v, UINT count, bool strip) override
		{
			if (s.depth) glEnable(GL_DEPTH_TEST); else glDisable(GL_DEPTH_TEST);
			glDepthMask(s.write);
			if (s.blend) glEnable(GL_BLEND); else glDisable(GL_BLEND);
			glBlendFunc(blend(s.src), blend(s.dst));
			glAlphaFunc(GL_GEQUAL, s.cutoff);
			glEnable(GL_ALPHA_TEST);
			if (s.cull == D3DCULL_NONE) glDisable(GL_CULL_FACE); else glEnable(GL_CULL_FACE);
			glCullFace(s.cull == D3DCULL_CW ? GL_BACK : GL_FRONT);

			int layers = s.count < units ? s.count : units;
			for (int i = 0; i < layers || i < previous; ++i)
			{
				active(texture0 + i);
				clientActive(texture0 + i);
				if (i >= layers)
				{
					glDisable(GL_TEXTURE_2D);
					glDisableClientState(GL_TEXTURE_COORD_ARRAY);
					continue;
				}
				auto &layer = s.layers[i];
				glEnable(GL_TEXTURE_2D);
				glBindTexture(GL_TEXTURE_2D, static_cast<Texture *>(layer.image)->id);
				GLint filter = layer.linear ? GL_LINEAR : GL_NEAREST;
				glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, filter);
				glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, filter);
				glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, layer.clamp ? clampEdge : GL_REPEAT);
				glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, layer.clamp ? clampEdge : GL_REPEAT);
				GLint op = GL_MODULATE, scale = 1;
				switch (layer.operation)
				{
				case D3DTOP_MODULATE2X: scale = 2; break;
				case D3DTOP_MODULATE4X: scale = 4; break;
				case D3DTOP_ADD: op = GL_ADD; break;
				case D3DTOP_ADDSIGNED: op = addSigned; break;
				case D3DTOP_ADDSIGNED2X: op = addSigned; scale = 2; break;
				case D3DTOP_SUBTRACT: op = subtract; break;
				}
				glTexEnvi(GL_TEXTURE_ENV, GL_TEXTURE_ENV_MODE, combine);
				glTexEnvi(GL_TEXTURE_ENV, combineRGB, op);
				glTexEnvi(GL_TEXTURE_ENV, rgbScale, scale);
				glEnableClientState(GL_TEXTURE_COORD_ARRAY);
				glTexCoordPointer(2, GL_FLOAT, sizeof(Vertex), v->uv[i]);
			}
			previous = layers;
			glVertexPointer(4, GL_FLOAT, sizeof(Vertex), &v->x);
			glColorPointer(4, GL_UNSIGNED_BYTE, sizeof(Vertex), &v->color);
			secondary(3, GL_UNSIGNED_BYTE, sizeof(Vertex), &v->specular);
			glDrawArrays(strip ? GL_TRIANGLE_STRIP : GL_TRIANGLES, 0, count);
			return S_OK;
		}
	};
}

std::unique_ptr<WindowRenderer> openGLRenderer(HWND window)
{
	auto renderer = std::make_unique<OpenGLRenderer>();
	if (!renderer->start(window))
		return nullptr;
	return renderer;
}
