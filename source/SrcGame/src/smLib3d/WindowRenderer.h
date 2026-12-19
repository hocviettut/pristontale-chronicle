#pragma once

#include <windows.h>
#include <d3d.h>
#include <memory>
#include <vector>
#include <unordered_map>
#include <wrl/client.h>

// The legacy engine submits projected vertices and uses DirectDraw as its image store.
class WindowRenderer
{
public:
	static std::unique_ptr<WindowRenderer> open(HWND window, const char *name);
	virtual ~WindowRenderer() = default;
	virtual const char *name() const = 0;
	virtual void clear(DWORD flags, DWORD color) = 0;
	virtual bool present() = 0;
	void renderState(D3DRENDERSTATETYPE type, DWORD value);
	void stageState(DWORD index, D3DTEXTURESTAGESTATETYPE type, DWORD value);
	void bind(DWORD index, IDirect3DTexture2 *texture);
	HRESULT draw(D3DPRIMITIVETYPE type, DWORD format, const void *data, DWORD count);
	HRESULT blit(IDirectDrawSurface4 *source, const RECT *src, const RECT &dest, bool keyed);
	void resize(int width, int height);
	void endFrame();

protected:
	void releaseImages() { textures.clear(); }
	struct Image
	{
		virtual ~Image() = default;
	};
	struct Vertex
	{
		float x, y, z, w;
		DWORD color, specular;
		float uv[8][2];
	};
	struct Layer
	{
		Image *image = nullptr;
		DWORD operation = D3DTOP_MODULATE;
		bool linear = true;
		bool clamp = false;
	};
	struct State
	{
		Layer layers[8];
		int count = 0;
		bool depth = true, write = true, blend = true;
		DWORD src = D3DBLEND_SRCALPHA, dst = D3DBLEND_INVSRCALPHA;
		DWORD cull = D3DCULL_NONE;
		float cutoff = 0;
	};
	virtual std::unique_ptr<Image> upload(int width, int height, const DWORD *rgba) = 0;
	virtual HRESULT submit(const State &state, const Vertex *vertices, UINT count, bool strip) = 0;
	virtual void onResize(int /*width*/, int /*height*/) {}
	int width = 0, height = 0;

private:
	struct Entry
	{
		Microsoft::WRL::ComPtr<IDirectDrawSurface4> surface;
		DWORD version = 0;
		bool keyed = false;
		unsigned lastFrame = 0;
		std::unique_ptr<Image> image;
	};
	struct Stage
	{
		Microsoft::WRL::ComPtr<IDirectDrawSurface4> surface;
		DWORD op = D3DTOP_DISABLE;
		DWORD coord = 0;
		bool linear = true, clamp = false;
	};
	State state;
	Stage stages[8];
	bool alphaTest = false, specular = true, factor = false;
	DWORD alphaRef = 0, textureFactor = 0xffffffff;
	unsigned frame = 0;
	std::unordered_map<IDirectDrawSurface4 *, Entry> textures;
	std::vector<Vertex> vertices;
	Image *texture(IDirectDrawSurface4 *surface, bool keyed = false);
	void project(Vertex &v, float x, float y, float z, float rhw) const;
};

std::unique_ptr<WindowRenderer> openGLRenderer(HWND window);
std::unique_ptr<WindowRenderer> openD3D11Renderer(HWND window, bool warp);
