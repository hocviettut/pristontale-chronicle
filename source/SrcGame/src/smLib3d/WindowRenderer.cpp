#define NOMINMAX
#include "WindowRenderer.h"
#include <algorithm>
#include <cmath>

std::unique_ptr<WindowRenderer> WindowRenderer::open(HWND window, const char *name)
{
	if (!_stricmp(name, "gl"))
		return openGLRenderer(window);
	if (*name && _stricmp(name, "d3d11"))
		return nullptr;

	auto hardware = openD3D11Renderer(window, false);
	if (hardware)
		return hardware;
	if (!*name)
	{
		auto gl = openGLRenderer(window);
		if (gl)
			return gl;
	}
	return openD3D11Renderer(window, true);
}

void WindowRenderer::resize(int w, int h)
{
	width = std::max(1, w);
	height = std::max(1, h);
	onResize(width, height);
}

void WindowRenderer::endFrame()
{
	// Keep frequently used surfaces alive across draws, release old map textures.
	if (++frame % 60 == 0)
	{
		for (auto it = textures.begin(); it != textures.end(); )
		{
			if (frame - it->second.lastFrame >= 120)
				it = textures.erase(it);
			else
				++it;
		}
	}
}

void WindowRenderer::renderState(D3DRENDERSTATETYPE type, DWORD value)
{
	switch (type)
	{
	case D3DRENDERSTATE_ZENABLE: state.depth = value != 0; break;
	case D3DRENDERSTATE_ZWRITEENABLE: state.write = value != 0; break;
	case D3DRENDERSTATE_ALPHABLENDENABLE: state.blend = value != 0; break;
	case D3DRENDERSTATE_SRCBLEND: state.src = value; break;
	case D3DRENDERSTATE_DESTBLEND: state.dst = value; break;
	case D3DRENDERSTATE_ALPHATESTENABLE: alphaTest = value != 0; break;
	case D3DRENDERSTATE_ALPHAREF: alphaRef = value; break;
	case D3DRENDERSTATE_CULLMODE: state.cull = value; break;
	case D3DRENDERSTATE_TEXTUREFACTOR: textureFactor = value; break;
	case D3DRENDERSTATE_SPECULARENABLE: specular = value != 0; break;
	case D3DRENDERSTATE_TEXTUREADDRESS: stages[0].clamp = value == D3DTADDRESS_CLAMP; break;
	case D3DRENDERSTATE_TEXTUREMAPBLEND:
		stages[0].op = D3DTOP_MODULATE;
		factor = false;
		break;
	}
}

void WindowRenderer::stageState(DWORD index, D3DTEXTURESTAGESTATETYPE type, DWORD value)
{
	if (index >= 8)
		return;
	Stage &stage = stages[index];
	switch (type)
	{
	case D3DTSS_COLOROP: stage.op = value; break;
	case D3DTSS_COLORARG1:
		if (!index)
			factor = value == D3DTA_TFACTOR;
		break;
	case D3DTSS_TEXCOORDINDEX: stage.coord = value; break;
	case D3DTSS_MAGFILTER: stage.linear = value != D3DTFG_POINT; break;
	case D3DTSS_ADDRESS: stage.clamp = value == D3DTADDRESS_CLAMP; break;
	}
}

void WindowRenderer::bind(DWORD index, IDirect3DTexture2 *tex)
{
	if (index >= 8)
		return;
	auto &surface = stages[index].surface;
	surface.Reset();
	if (tex)
		tex->QueryInterface(IID_IDirectDrawSurface4, reinterpret_cast<void **>(surface.GetAddressOf()));
}

namespace
{
	DWORD rgba(DWORD argb)
	{
		return (argb & 0xff00ff00) | ((argb & 255) << 16) | ((argb >> 16) & 255);
	}

	struct Channel
	{
		DWORD mask;
		unsigned shift = 0;
		DWORD range;
		explicit Channel(DWORD bits) : mask(bits), range(bits)
		{
			while (range && !(range & 1))
			{
				++shift;
				range >>= 1;
			}
		}
		DWORD get(DWORD pixel) const
		{
			return range ? ((pixel & mask) >> shift) * 255 / range : 255;
		}
	};
}

WindowRenderer::Image *WindowRenderer::texture(IDirectDrawSurface4 *surface, bool keyed)
{
	Entry &entry = textures[surface];
	entry.surface = surface;
	entry.lastFrame = frame;
	DWORD version = 0;
	surface->GetUniquenessValue(&version);
	if (entry.image && entry.version == version && entry.keyed == keyed)
		return entry.image.get();

	DDCOLORKEY key = {};
	bool useKey = keyed && SUCCEEDED(surface->GetColorKey(DDCKEY_SRCBLT, &key));
	DDSURFACEDESC2 desc = {};
	desc.dwSize = sizeof(desc);
	if (FAILED(surface->Lock(nullptr, &desc, DDLOCK_WAIT | DDLOCK_READONLY, nullptr)))
		return nullptr;
	const auto &format = desc.ddpfPixelFormat;
	const unsigned bytes = format.dwRGBBitCount / 8;
	if (bytes < 2 || bytes > 4 || !(format.dwFlags & DDPF_RGB))
	{
		surface->Unlock(nullptr);
		return nullptr;
	}
	Channel red(format.dwRBitMask), green(format.dwGBitMask), blue(format.dwBBitMask);
	Channel alpha(format.dwFlags & DDPF_ALPHAPIXELS ? format.dwRGBAlphaBitMask : 0);
	std::vector<DWORD> pixels(desc.dwWidth * desc.dwHeight);
	for (DWORD y = 0; y < desc.dwHeight; ++y)
	{
		const BYTE *row = static_cast<BYTE *>(desc.lpSurface) + y * desc.lPitch;
		for (DWORD x = 0; x < desc.dwWidth; ++x)
		{
			DWORD raw = 0;
			memcpy(&raw, row + x * bytes, bytes);
			bool transparent = useKey && raw >= key.dwColorSpaceLowValue && raw <= key.dwColorSpaceHighValue;
			DWORD opacity = transparent ? 0 : alpha.get(raw);
			pixels[y * desc.dwWidth + x] = red.get(raw) | green.get(raw) << 8 |
				blue.get(raw) << 16 | opacity << 24;
		}
	}
	surface->Unlock(nullptr);
	entry.image = upload(desc.dwWidth, desc.dwHeight, pixels.data());
	entry.version = version;
	entry.keyed = keyed;
	return entry.image.get();
}

void WindowRenderer::project(Vertex &v, float x, float y, float z, float rhw) const
{
	// Recover clip W for perspective-correct interpolation. D3D3 pixel centers are integers.
	v.w = rhw > 0 && std::isfinite(rhw) ? 1.f / rhw : 1.f;
	v.x = ((2 * x + 1) / width - 1) * v.w;
	v.y = (1 - (2 * y + 1) / height) * v.w;
	v.z = z * v.w;
}

HRESULT WindowRenderer::draw(D3DPRIMITIVETYPE type, DWORD format, const void *data, DWORD count)
{
	if (!data || (format & D3DFVF_POSITION_MASK) != D3DFVF_XYZRHW)
		return E_INVALIDARG;
	if (count < 3)
		return S_OK;
	const DWORD coords = (format & D3DFVF_TEXCOUNT_MASK) >> D3DFVF_TEXCOUNT_SHIFT;
	const bool hasSpecular = (format & D3DFVF_SPECULAR) != 0;
	const unsigned stride = 20 + (hasSpecular ? 4 : 0) + coords * 8;
	state.count = 0;
	state.cutoff = alphaTest ? alphaRef / 255.f : 0;
	for (DWORD i = 0; i < 8 && i < coords; ++i)
	{
		const Stage &stage = stages[i];
		if (!stage.surface || stage.op == D3DTOP_DISABLE)
			break;
		auto &layer = state.layers[i];
		layer.image = texture(stage.surface.Get());
		if (!layer.image)
			return E_FAIL;
		layer.operation = stage.op;
		layer.linear = stage.linear;
		layer.clamp = stage.clamp;
		++state.count;
	}

	bool fan = type == D3DPT_TRIANGLEFAN;
	const UINT total = fan ? (count - 2) * 3 : count;
	vertices.resize(total);
	for (UINT i = 0; i < total; ++i)
	{
		UINT index = fan ? (i % 3 == 0 ? 0 : i / 3 + i % 3) : i;
		const BYTE *src = static_cast<const BYTE *>(data) + index * stride;
		Vertex &v = vertices[i];
		float pos[4];
		memcpy(pos, src, sizeof(pos));
		project(v, pos[0], pos[1], pos[2], pos[3]);
		memcpy(&v.color, src + 16, 4);
		if (factor)
			v.color = textureFactor;
		v.specular = 0;
		if (hasSpecular && specular)
			memcpy(&v.specular, src + 20, 4);
		v.color = rgba(v.color);
		v.specular = rgba(v.specular);
		for (int j = 0; j < state.count; ++j)
		{
			DWORD uv = stages[j].coord < coords ? stages[j].coord : 0;
			memcpy(v.uv[j], src + stride - (coords - uv) * 8, 8);
		}
	}
	return submit(state, vertices.data(), total, type == D3DPT_TRIANGLESTRIP);
}

HRESULT WindowRenderer::blit(IDirectDrawSurface4 *source, const RECT *src, const RECT &dest, bool keyed)
{
	DDSURFACEDESC2 desc = {};
	desc.dwSize = sizeof(desc);
	if (!source || FAILED(source->GetSurfaceDesc(&desc)) || !desc.dwWidth || !desc.dwHeight)
		return E_INVALIDARG;
	RECT rect = {0, 0, LONG(desc.dwWidth), LONG(desc.dwHeight)};
	if (src)
		rect = *src;
	State sprite;
	sprite.depth = sprite.write = false;
	sprite.blend = keyed;
	sprite.count = 1;
	sprite.layers[0].image = texture(source, keyed);
	sprite.layers[0].linear = false;
	sprite.layers[0].clamp = true;
	if (!sprite.layers[0].image)
		return E_FAIL;
	Vertex quad[4] = {};
	for (int i = 0; i < 4; ++i)
	{
		project(quad[i], (i & 1 ? dest.right : dest.left) - .5f,
			(i & 2 ? dest.bottom : dest.top) - .5f, 0, 1);
		quad[i].color = 0xffffffff;
		quad[i].uv[0][0] = float(i & 1 ? rect.right : rect.left) / desc.dwWidth;
		quad[i].uv[0][1] = float(i & 2 ? rect.bottom : rect.top) / desc.dwHeight;
	}
	return submit(sprite, quad, 4, true);
}
