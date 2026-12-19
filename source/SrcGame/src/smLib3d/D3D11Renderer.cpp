#define NOMINMAX
#include "WindowRenderer.h"
#include <d3d11.h>
#include <d3dcompiler.h>
#include <algorithm>
#include <chrono>
#include <cstddef>

#pragma comment(lib, "d3d11.lib")
#pragma comment(lib, "d3dcompiler.lib")

using Microsoft::WRL::ComPtr;

namespace
{
	const char shader[] = R"(
struct Vertex {
	float4 position : SV_POSITION;
	float4 color : COLOR0;
	float4 specular : COLOR1;
	float2 uv[8] : TEXCOORD0;
};

Vertex vs(Vertex input) {
	return input;
}

cbuffer Material {
	uint4 operations[2];
	float cutoff;
	uint layerCount;
};
Texture2D images[8];
SamplerState filters[8];

float4 ps(Vertex input) : SV_TARGET {
	float4 result = input.color;
	[unroll]
	for (uint i = 0; i < 8; i++) {
		if (i < layerCount) {
			float4 texel = images[i].Sample(filters[i], input.uv[i]);
			uint op = operations[i / 4][i % 4];
			float3 rgb = texel.rgb * result.rgb;
			if (op == 5) rgb *= 2;                          // MODULATE2X
			if (op == 6) rgb *= 4;                          // MODULATE4X
			if (op == 7) rgb = texel.rgb + result.rgb;      // ADD
			if (op == 8) rgb = texel.rgb + result.rgb - .5; // ADDSIGNED
			if (op == 9) rgb = (texel.rgb + result.rgb - .5) * 2;
			if (op == 10) rgb = texel.rgb - result.rgb;     // SUBTRACT
			result = float4(saturate(rgb), result.a * texel.a);
		}
	}
	clip(result.a - cutoff);
	result.rgb += input.specular.rgb;
	return result;
}
)";

	class D3D11Renderer final : public WindowRenderer
	{
		struct Texture final : Image
		{
			ComPtr<ID3D11ShaderResourceView> view;
		};
		struct Material
		{
			UINT operations[8];
			float cutoff;
			UINT count;
			UINT padding[2];
		};
		ComPtr<ID3D11Device> device;
		HWND hwnd = nullptr;
		UINT backW = 0, backH = 0;
		bool warp = false;
		using Clock = std::chrono::steady_clock;
		HANDLE frameTimer = nullptr;
		Clock::time_point nextFrame;
		ComPtr<ID3D11DeviceContext> context;
		ComPtr<IDXGISwapChain> swap;
		ComPtr<ID3D11RenderTargetView> target;
		ComPtr<ID3D11DepthStencilView> depth;
		ComPtr<ID3D11InputLayout> layout;
		ComPtr<ID3D11VertexShader> vertexShader;
		ComPtr<ID3D11PixelShader> pixelShader;
		ComPtr<ID3D11Buffer> buffer, constants;
		UINT capacity = 0;
		ComPtr<ID3D11SamplerState> samplers[4];
		ComPtr<ID3D11DepthStencilState> depths[4];
		ComPtr<ID3D11RasterizerState> raster[3];
		std::unordered_map<DWORD, ComPtr<ID3D11BlendState>> blends;

		bool shaders()
		{
			ComPtr<ID3DBlob> vs, ps, errors;
			auto compile = [&](const char *entry, const char *profile, ID3DBlob **code)
			{
				HRESULT hr = D3DCompile(shader, sizeof(shader) - 1, nullptr, nullptr, nullptr,
					entry, profile, 0, 0, code, errors.ReleaseAndGetAddressOf());
				if (FAILED(hr) && errors)
					OutputDebugStringA(static_cast<const char *>(errors->GetBufferPointer()));
				return SUCCEEDED(hr);
			};
			if (!compile("vs", "vs_4_0", &vs) || !compile("ps", "ps_4_0", &ps))
				return false;
			if (FAILED(device->CreateVertexShader(vs->GetBufferPointer(), vs->GetBufferSize(), nullptr, &vertexShader)) ||
				FAILED(device->CreatePixelShader(ps->GetBufferPointer(), ps->GetBufferSize(), nullptr, &pixelShader)))
				return false;

			D3D11_INPUT_ELEMENT_DESC elements[11] = {
				{"SV_POSITION", 0, DXGI_FORMAT_R32G32B32A32_FLOAT, 0, 0, D3D11_INPUT_PER_VERTEX_DATA, 0},
				{"COLOR", 0, DXGI_FORMAT_R8G8B8A8_UNORM, 0, offsetof(Vertex, color), D3D11_INPUT_PER_VERTEX_DATA, 0},
				{"COLOR", 1, DXGI_FORMAT_R8G8B8A8_UNORM, 0, offsetof(Vertex, specular), D3D11_INPUT_PER_VERTEX_DATA, 0}
			};
			for (UINT i = 0; i < 8; ++i)
				elements[i + 3] = {"TEXCOORD", i, DXGI_FORMAT_R32G32_FLOAT, 0,
					UINT(offsetof(Vertex, uv) + i * 8), D3D11_INPUT_PER_VERTEX_DATA, 0};
			return SUCCEEDED(device->CreateInputLayout(elements, 11, vs->GetBufferPointer(), vs->GetBufferSize(), &layout));
		}

		bool states()
		{
			for (int i = 0; i < 4; ++i)
			{
				D3D11_SAMPLER_DESC sampler = {};
				sampler.Filter = i & 1 ? D3D11_FILTER_MIN_MAG_LINEAR_MIP_POINT : D3D11_FILTER_MIN_MAG_MIP_POINT;
				sampler.AddressU = sampler.AddressV = sampler.AddressW =
					i & 2 ? D3D11_TEXTURE_ADDRESS_CLAMP : D3D11_TEXTURE_ADDRESS_WRAP;
				sampler.ComparisonFunc = D3D11_COMPARISON_NEVER;
				sampler.MaxAnisotropy = 1;
				D3D11_DEPTH_STENCIL_DESC z = {};
				z.DepthEnable = i & 1;
				z.DepthWriteMask = i & 2 ? D3D11_DEPTH_WRITE_MASK_ALL : D3D11_DEPTH_WRITE_MASK_ZERO;
				z.DepthFunc = D3D11_COMPARISON_LESS_EQUAL;
				if (FAILED(device->CreateSamplerState(&sampler, &samplers[i])) ||
					FAILED(device->CreateDepthStencilState(&z, &depths[i])))
					return false;
			}
			for (int i = 0; i < 3; ++i)
			{
				D3D11_RASTERIZER_DESC desc = {};
				desc.FillMode = D3D11_FILL_SOLID;
				desc.CullMode = static_cast<D3D11_CULL_MODE>(i + 1);
				desc.DepthClipEnable = TRUE;
				if (FAILED(device->CreateRasterizerState(&desc, &raster[i])))
					return false;
			}
			return true;
		}

		HRESULT setBlend(const State &s)
		{
			if (!s.blend)
			{
				context->OMSetBlendState(nullptr, nullptr, ~0u);
				return S_OK;
			}
			auto &blend = blends[s.src | (s.dst << 8)];
			if (!blend)
			{
				D3D11_BLEND_DESC desc = {};
				auto &rt = desc.RenderTarget[0];
				rt.BlendEnable = TRUE;
				// D3D3 and D3D11 share the values ZERO through INVSRCALPHA.
				rt.SrcBlend = static_cast<D3D11_BLEND>(s.src);
				rt.DestBlend = static_cast<D3D11_BLEND>(s.dst);
				rt.SrcBlendAlpha = D3D11_BLEND_ONE;
				rt.DestBlendAlpha = D3D11_BLEND_ZERO;
				rt.BlendOp = rt.BlendOpAlpha = D3D11_BLEND_OP_ADD;
				rt.RenderTargetWriteMask = D3D11_COLOR_WRITE_ENABLE_ALL;
				HRESULT result = device->CreateBlendState(&desc, &blend);
				if (FAILED(result))
					return result;
			}
			context->OMSetBlendState(blend.Get(), nullptr, ~0u);
			return S_OK;
		}

	public:
		const char *name() const override { return warp ? "d3d11-warp" : "d3d11"; }

		~D3D11Renderer() override
		{
			if (frameTimer)
				CloseHandle(frameTimer);
		}

		bool createTargets()
		{
			ComPtr<ID3D11Texture2D> back, z;
			if (FAILED(swap->GetBuffer(0, IID_PPV_ARGS(&back))) ||
				FAILED(device->CreateRenderTargetView(back.Get(), nullptr, &target)))
				return false;
			D3D11_TEXTURE2D_DESC surface;
			back->GetDesc(&surface);
			surface.Format = DXGI_FORMAT_D24_UNORM_S8_UINT;
			surface.BindFlags = D3D11_BIND_DEPTH_STENCIL;
			surface.MiscFlags = 0;
			if (FAILED(device->CreateTexture2D(&surface, nullptr, &z)) ||
				FAILED(device->CreateDepthStencilView(z.Get(), nullptr, &depth)))
				return false;
			backW = surface.Width;
			backH = surface.Height;
			D3D11_VIEWPORT viewport = {0, 0, float(surface.Width), float(surface.Height), 0, 1};
			context->RSSetViewports(1, &viewport);
			context->OMSetRenderTargets(1, target.GetAddressOf(), depth.Get());
			return true;
		}

		void resizeBackBuffer(UINT w, UINT h)
		{
			if (!swap || w == 0 || h == 0 || (w == backW && h == backH))
				return;
			context->OMSetRenderTargets(0, nullptr, nullptr);
			target.Reset();
			depth.Reset();
			if (SUCCEEDED(swap->ResizeBuffers(0, w, h, DXGI_FORMAT_UNKNOWN, 0)))
				createTargets();
		}

		void onResize(int w, int h) override
		{
			if (w > 0 && h > 0)
				resizeBackBuffer(UINT(w), UINT(h));
		}

		bool start(HWND window, bool useWarp)
		{
			hwnd = window;
			DXGI_SWAP_CHAIN_DESC desc = {};
			desc.BufferCount = 2;
			desc.BufferDesc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
			desc.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT;
			desc.OutputWindow = window;
			desc.SampleDesc.Count = 1;
			desc.Windowed = TRUE;
			D3D_FEATURE_LEVEL levels[] = { D3D_FEATURE_LEVEL_11_0, D3D_FEATURE_LEVEL_10_1, D3D_FEATURE_LEVEL_10_0 };
			warp = useWarp;
			auto driver = warp ? D3D_DRIVER_TYPE_WARP : D3D_DRIVER_TYPE_HARDWARE;
			if (FAILED(D3D11CreateDeviceAndSwapChain(nullptr, driver, nullptr, 0, levels,
				_countof(levels), D3D11_SDK_VERSION, &desc, &swap, &device, nullptr, &context)))
				return false;
			if (!shaders() || !states())
				return false;
			ComPtr<IDXGIFactory> factory;
			if (SUCCEEDED(swap->GetParent(IID_PPV_ARGS(&factory))))
				factory->MakeWindowAssociation(window, DXGI_MWA_NO_ALT_ENTER);
			if (!createTargets())
				return false;
			context->IASetInputLayout(layout.Get());
			context->VSSetShader(vertexShader.Get(), nullptr, 0);
			context->PSSetShader(pixelShader.Get(), nullptr, 0);
			D3D11_BUFFER_DESC cb = {};
			cb.ByteWidth = sizeof(Material);
			cb.BindFlags = D3D11_BIND_CONSTANT_BUFFER;
			if (FAILED(device->CreateBuffer(&cb, nullptr, &constants)))
				return false;
			context->PSSetConstantBuffers(0, 1, constants.GetAddressOf());
			// RDP can synchronize Present(1) to a ~32 Hz virtual display.
			if (GetSystemMetrics(SM_REMOTESESSION))
				frameTimer = CreateWaitableTimerExW(nullptr, nullptr, CREATE_WAITABLE_TIMER_HIGH_RESOLUTION,
					TIMER_MODIFY_STATE | SYNCHRONIZE);
			return true;
		}

		void clear(DWORD flags, DWORD color) override
		{
			if (hwnd && IsIconic(hwnd))
				return;
			if (hwnd)
			{
				RECT rc = {};
				if (GetClientRect(hwnd, &rc) && rc.right > 0 && rc.bottom > 0)
					resizeBackBuffer(UINT(rc.right), UINT(rc.bottom));
			}
			if (!target || !depth)
				return;
			const float rgba[] = { ((color >> 16) & 255) / 255.f, ((color >> 8) & 255) / 255.f,
				(color & 255) / 255.f, 1 };
			if (flags & D3DCLEAR_TARGET)
				context->ClearRenderTargetView(target.Get(), rgba);
			if (flags & D3DCLEAR_ZBUFFER)
				context->ClearDepthStencilView(depth.Get(), D3D11_CLEAR_DEPTH, 1, 0);
		}

		bool present() override
		{
			if (hwnd && IsIconic(hwnd))
			{
				Sleep(30);
				return true;
			}
			if (!frameTimer)
			{
				HRESULT hr = swap->Present(1, 0);
				if (hr == DXGI_STATUS_OCCLUDED)
				{
					Sleep(16);
					return true;
				}
				return SUCCEEDED(hr);
			}

			// Keep a steady deadline across small scheduling delays. Drop missed
			// frames after loading or losing focus instead of issuing a burst.
			const auto period = std::chrono::nanoseconds(1000000000 / 60);
			auto now = Clock::now();
			if (now >= nextFrame)
				nextFrame = now;
			else
			{
				LARGE_INTEGER due;
				due.QuadPart = -std::chrono::duration_cast<std::chrono::nanoseconds>(nextFrame - now).count() / 100;
				if (!SetWaitableTimer(frameTimer, &due, 0, nullptr, nullptr, FALSE) ||
					WaitForSingleObject(frameTimer, 50) != WAIT_OBJECT_0)
				{
					HRESULT hr = swap->Present(1, 0);
					if (hr == DXGI_STATUS_OCCLUDED)
					{
						Sleep(16);
						return true;
					}
					return SUCCEEDED(hr);
				}
			}
			nextFrame += period;
			HRESULT hr = swap->Present(0, 0);
			if (hr == DXGI_STATUS_OCCLUDED)
			{
				Sleep(16);
				return true;
			}
			return SUCCEEDED(hr);
		}

		std::unique_ptr<Image> upload(int w, int h, const DWORD *pixels) override
		{
			D3D11_TEXTURE2D_DESC desc = {};
			desc.Width = w;
			desc.Height = h;
			desc.MipLevels = desc.ArraySize = desc.SampleDesc.Count = 1;
			desc.Format = DXGI_FORMAT_R8G8B8A8_UNORM;
			desc.Usage = D3D11_USAGE_IMMUTABLE;
			desc.BindFlags = D3D11_BIND_SHADER_RESOURCE;
			D3D11_SUBRESOURCE_DATA data = {pixels, UINT(w * 4), 0};
			ComPtr<ID3D11Texture2D> texture;
			auto image = std::make_unique<Texture>();
			if (FAILED(device->CreateTexture2D(&desc, &data, &texture)) ||
				FAILED(device->CreateShaderResourceView(texture.Get(), nullptr, &image->view)))
				return nullptr;
			return image;
		}

		HRESULT submit(const State &s, const Vertex *v, UINT count, bool strip) override
		{
			if (count > capacity)
			{
				D3D11_BUFFER_DESC desc = {};
				desc.ByteWidth = std::max(4096u, count) * sizeof(Vertex);
				desc.BindFlags = D3D11_BIND_VERTEX_BUFFER;
				desc.Usage = D3D11_USAGE_DYNAMIC;
				desc.CPUAccessFlags = D3D11_CPU_ACCESS_WRITE;
				ComPtr<ID3D11Buffer> larger;
				if (FAILED(device->CreateBuffer(&desc, nullptr, &larger)))
					return E_OUTOFMEMORY;
				buffer = larger;
				capacity = desc.ByteWidth / sizeof(Vertex);
			}
			D3D11_MAPPED_SUBRESOURCE mapped;
			HRESULT hr = context->Map(buffer.Get(), 0, D3D11_MAP_WRITE_DISCARD, 0, &mapped);
			if (FAILED(hr))
				return hr;
			memcpy(mapped.pData, v, count * sizeof(Vertex));
			context->Unmap(buffer.Get(), 0);
			UINT stride = sizeof(Vertex), offset = 0;
			context->IASetVertexBuffers(0, 1, buffer.GetAddressOf(), &stride, &offset);
			context->IASetPrimitiveTopology(strip ? D3D11_PRIMITIVE_TOPOLOGY_TRIANGLESTRIP : D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
			context->RSSetState(raster[s.cull == D3DCULL_CW ? 1 : s.cull == D3DCULL_CCW ? 2 : 0].Get());
			context->OMSetDepthStencilState(depths[int(s.depth) + 2 * int(s.write)].Get(), 0);
			hr = setBlend(s);
			if (FAILED(hr))
				return hr;

			Material material = {};
			material.count = s.count;
			material.cutoff = s.cutoff;
			ID3D11ShaderResourceView *views[8] = {};
			ID3D11SamplerState *filters[8] = {};
			for (int i = 0; i < s.count; ++i)
			{
				const Layer &layer = s.layers[i];
				material.operations[i] = layer.operation;
				views[i] = static_cast<Texture *>(layer.image)->view.Get();
				filters[i] = samplers[int(layer.linear) + 2 * int(layer.clamp)].Get();
			}
			context->UpdateSubresource(constants.Get(), 0, nullptr, &material, 0, 0);
			context->PSSetShaderResources(0, 8, views);
			context->PSSetSamplers(0, 8, filters);
			context->Draw(count, 0);
			return S_OK;
		}
	};
}

std::unique_ptr<WindowRenderer> openD3D11Renderer(HWND window, bool warp)
{
	auto renderer = std::make_unique<D3D11Renderer>();
	if (!renderer->start(window, warp))
		return nullptr;
	return renderer;
}
