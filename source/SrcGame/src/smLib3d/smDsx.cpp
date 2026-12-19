#include <math.h>
#include <stdio.h>

#include "WindowRenderer.h"
#include "smd3d.h"
#include "../FrameTrace.h"
#include "Settings\Settings.h"
#include "Log\Log.h"

static LPDEVICEDESC	lpDeviceDesc = NULL;


RenderDevice renderDevice;
static std::unique_ptr<WindowRenderer> windowRenderer;
const char *FrameTrace::renderer = "directdraw";


extern int ParkPlaying;
extern RECT ParkPlayRect;

extern HWND hwnd;
extern HWND hFocusWnd;

extern DWORD smBackColor;

static DWORD FlagsToBitDepth(DWORD dwFlags)
{
	if(dwFlags & DDBD_1)
		return 1L;
	else if(dwFlags & DDBD_2)
		return 2L;
	else if(dwFlags & DDBD_4)
		return 4L;
	else if(dwFlags & DDBD_8)
		return 8L;
	else if(dwFlags & DDBD_16)
		return 16L;
	else if(dwFlags & DDBD_24)
		return 24L;
	else if(dwFlags & DDBD_32)
		return 32L;
	else
		return 0L;
}


HRESULT WINAPI DeviceEnumCallback(LPGUID lpGuid, LPSTR lpDeviceDescription, LPSTR lpDeviceName, LPD3DDEVICEDESC lpD3DHWDeviceDesc, LPD3DDEVICEDESC lpD3DHELDeviceDesc, LPVOID lpUserArg)
{
	if(!lpUserArg)
		return DDENUMRET_OK;


	LPDEVICEDESC desc, *lpDesc = (LPDEVICEDESC *)lpUserArg;
	if(!*lpDesc)
		desc = *lpDesc = renderDevice.CreateDevice();
	else
		desc = renderDevice.CreateDevice(*lpDesc);


	memcpy(&desc->guid, lpGuid, sizeof(GUID));


	strcpy(desc->szName, lpDeviceName);
	strcpy(desc->szDesc, lpDeviceDescription);



	if(lpD3DHWDeviceDesc->dcmColorModel)
	{
		desc->bIsHardware = TRUE;
		memcpy(&desc->Desc, lpD3DHWDeviceDesc, sizeof(D3DDEVICEDESC));
	}
	else
	{
		desc->bIsHardware = FALSE;
		memcpy(&desc->Desc, lpD3DHELDeviceDesc, sizeof(D3DDEVICEDESC));
	}

	return DDENUMRET_OK;
}


static HRESULT WINAPI EnumZBufferCallback(DDPIXELFORMAT *DDP_Format, VOID *DDP_Desired)
{
	if(DDP_Format->dwFlags == DDPF_ZBUFFER)
	{
		memcpy(DDP_Desired, DDP_Format, sizeof(DDPIXELFORMAT));
		return D3DENUMRET_CANCEL;
	}
	return D3DENUMRET_OK;
}


RenderDevice::RenderDevice()
{
	smFlipCount = 0;

	lpD3DDeviceDesc = NULL;


	lpDD = NULL;
	lpDDSPrimary = NULL;
	lpDDSBack = NULL;
	lpDDClipper = NULL;


	lpD3D = NULL;
	lpD3DDevice = NULL;
	lpD3DViewport = NULL;
	lpDDSZBuffer = NULL;
}

RenderDevice::~RenderDevice()
{

}


LPDEVICEDESC RenderDevice::FindDevice(LPDEVICEDESC lpDesc, LPGUID lpGuid)
{
	LPDEVICEDESC desc = lpDesc;

	while(desc)
	{
		if(!memcmp(lpGuid, &desc->guid, sizeof(GUID)))
			break;

		desc = desc->lpNext;
	}

	return desc;
}

LPDEVICEDESC RenderDevice::FindBestDevice(LPDEVICEDESC lpDesc)
{
	LPDEVICEDESC desc = FindDevice(lpDesc, (LPGUID)&IID_IDirect3DHALDevice);

	if(!desc)
		desc = FindDevice(lpDesc, (LPGUID)&IID_IDirect3DMMXDevice);

	if(!desc)
		desc = FindDevice(lpDesc, (LPGUID)&IID_IDirect3DRGBDevice);

	return desc;
}

LPDEVICEDESC RenderDevice::CreateDevice()
{
	LPDEVICEDESC desc = new DEVICEDESC;
	if(!desc)
		return NULL;

	ZeroMemory(desc, sizeof(DEVICEDESC));

	return desc;
}

LPDEVICEDESC RenderDevice::CreateDevice(LPDEVICEDESC lpDesc)
{
	if(!lpDesc)
		return CreateDevice();

	LPDEVICEDESC desc = new DEVICEDESC;
	if(!desc)
		return NULL;

	ZeroMemory(desc, sizeof(DEVICEDESC));

	LPDEVICEDESC lastDesc = lpDesc;
	while(lastDesc->lpNext)
		lastDesc = lastDesc->lpNext;

	lastDesc->lpNext = desc;

	return desc;
}


BOOL RenderDevice::CreateD3D()
{
	LPDIRECTDRAW lpdd;

	HRESULT hresult = DirectDrawCreate(NULL, &lpdd, NULL);

	if(hresult != DD_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "DirectDrawCreate");
		return FALSE;
	}


	hresult = lpdd->QueryInterface(IID_IDirectDraw4, (LPVOID*)&lpDD);
	if(hresult != DD_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "lpdd->QueryInterface");
		return FALSE;
	}


	lpdd->Release();


	hresult = lpDD->QueryInterface(IID_IDirect3D3, (LPVOID*)&lpD3D);
	if(hresult != DD_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "lpDD3->QueryInterface");
		return FALSE;
	}

	hresult = lpD3D->EnumDevices(DeviceEnumCallback, (LPVOID)&lpDeviceDesc);
	if(hresult != DD_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "lpD3D->EnumDevices");
		return FALSE;
	}

	lpD3DDeviceDesc = FindBestDevice(lpDeviceDesc);
	
	if(!lpD3DDeviceDesc)
	{
		Log::getInstance()->output(LOG_ERROR, "lpD3D->FindBestDevice");
		return FALSE;
	}

	return TRUE;
}


void RenderDevice::ReleaseD3D()
{
	windowRenderer.reset();
	FrameTrace::renderer = "directdraw";


	DestroyDevice(lpDeviceDesc);




	ReleaseNewRenderTarget();



	if(lpD3DViewport)
	{

		lpD3DDevice->DeleteViewport(lpD3DViewport);

		lpD3DViewport->Release();
		lpD3DViewport = NULL;
	}


	if(lpD3DDevice)
	{
		lpD3DDevice->Release();
		lpD3DDevice = NULL;
	}



	if(lpDDSZBuffer)
	{

		if(lpDDSBack)
			lpDDSBack->DeleteAttachedSurface(0L, lpDDSZBuffer);

		lpDDSZBuffer->Release();
		lpDDSZBuffer = NULL;
	}



	if(lpDDSBack)
	{
		lpDDSBack->Release();
		lpDDSBack = NULL;
	}



	if(lpD3D)
	{
		lpD3D->Release();
		lpD3D = NULL;
	}


	if(lpDDSPrimary)
	{
		lpDDSPrimary->Release();
		lpDDSPrimary = NULL;
	}


	if(lpDD)
	{

		lpDD->RestoreDisplayMode();

		lpDD->Release();
		lpDD = NULL;
	}
}


void RenderDevice::DestroyDevice(LPDEVICEDESC lpDesc)
{
	LPDEVICEDESC desc;

	while(lpDesc->lpNext)
	{
		desc = lpDesc->lpNext;
		lpDesc->lpNext = lpDesc->lpNext->lpNext;

		delete[] desc;
	}

	delete[] lpDesc;
}


BOOL RenderDevice::SetDisplayMode(HWND hWnd, DWORD Width, DWORD Height, DWORD BPP)
{
	//Log::getInstance()->output(LOG_DEBUG, "D3DX SetDisplayMode()  Width(%d)  Height(%d)  Color(%d)", Width, Height, BPP);


	if(Settings::getInstance()->getWindowMode())
	{
		return SetDisplayModeWin(hWnd, Width, Height, BPP);
	}

	HRESULT hresult = lpDD->SetCooperativeLevel(hWnd, DDSCL_EXCLUSIVE | DDSCL_FULLSCREEN | DDSCL_ALLOWMODEX);
	if(hresult != DD_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "lpDD->SetCooperativeLevel");
		return FALSE;
	}


	hresult = lpDD->SetDisplayMode(Width, Height, BPP, 0, 0);
	if(hresult != DD_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "lpDD3->SetDisplayMode");
		return FALSE;
	}


	DDSURFACEDESC2 ddsd;
	ZeroMemory(&ddsd, sizeof(ddsd));

	ddsd.dwSize = sizeof(ddsd);
	ddsd.dwBackBufferCount = 1;
	ddsd.dwFlags = DDSD_CAPS | DDSD_BACKBUFFERCOUNT;
	ddsd.ddsCaps.dwCaps = DDSCAPS_PRIMARYSURFACE | DDSCAPS_FLIP | DDSCAPS_COMPLEX | DDSCAPS_VIDEOMEMORY | DDSCAPS_3DDEVICE;


	hresult = CreateSurface(&ddsd, &lpDDSPrimary, NULL);
	if(hresult != DD_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "CreateSurface(lpDDSPrimary)");
		return FALSE;
	}


	DDSCAPS2 ddscaps;
	ddscaps.dwCaps = DDSCAPS_BACKBUFFER;
	hresult = lpDDSPrimary->GetAttachedSurface(&ddscaps, &lpDDSBack);
	
	if(hresult != DD_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "lpDDSPrimary->GetAttachedSurface");
		return FALSE;
	}


	lpDD->CreateClipper(0, &lpDDClipper, NULL);
	lpDDClipper->SetHWnd(0, hWnd);
	lpDDSPrimary->SetClipper(lpDDClipper);
	lpDDClipper->Release();


	ZeroMemory(&ddsd, sizeof(ddsd));
	ddsd.dwSize = sizeof(ddsd);
	ddsd.dwFlags = DDSD_CAPS | DDSD_WIDTH | DDSD_HEIGHT | DDSD_PIXELFORMAT;
	ddsd.dwWidth = Width;
	ddsd.dwHeight = Height;

	lpD3D->EnumZBufferFormats(IID_IDirect3DHALDevice, EnumZBufferCallback, (VOID *)&ddsd.ddpfPixelFormat);



	::CopyMemory(&g_ddpfPixelFormatZ, &ddsd.ddpfPixelFormat, sizeof(g_ddpfPixelFormatZ));



	if(lpD3DDeviceDesc->bIsHardware)
		ddsd.ddsCaps.dwCaps = DDSCAPS_ZBUFFER | DDSCAPS_VIDEOMEMORY;
	else
		ddsd.ddsCaps.dwCaps = DDSCAPS_ZBUFFER | DDSCAPS_SYSTEMMEMORY;

	hresult = CreateSurface(&ddsd, &lpDDSZBuffer, NULL);
	if(hresult != DD_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "CreateSurface(lpDDSZBuffer)");
		return FALSE;
	}


	hresult = lpDDSBack->AddAttachedSurface(lpDDSZBuffer);
	if(hresult != DD_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "lpDDSBack->AddAttachedSurface");
		return FALSE;
	}


	hresult = lpD3D->CreateDevice(lpD3DDeviceDesc->guid, lpDDSBack, &lpD3DDevice, NULL);

	if(hresult != D3D_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "lpD3D->CreateDevice %d", hresult);
		return FALSE;
	}


	D3DRect.x1 = 0;
	D3DRect.y1 = 0;
	D3DRect.x2 = Width;
	D3DRect.y2 = Height;

	return CreateViewport();
}


BOOL RenderDevice::SetDisplayModeWin(HWND hWnd, DWORD Width, DWORD Height, DWORD BPP)
{
	Log::getInstance()->output(LOG_DEBUG, "D3DX SetDisplayModeWin()  Width(%d)  Height(%d)  Color(%d)", Width, Height, BPP);

	if(!lpDD) return FALSE;

	HRESULT hresult = lpDD->SetCooperativeLevel(hWnd, DDSCL_NORMAL);

	if(hresult != DD_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "lpDD->SetCooperativeLevel");
		return FALSE;
	}

	DDSURFACEDESC2 ddsd;
	ZeroMemory(&ddsd, sizeof(ddsd));

	ddsd.dwSize = sizeof(ddsd);
	ddsd.ddsCaps.dwCaps = DDSCAPS_PRIMARYSURFACE | DDSCAPS_3DDEVICE;

	hresult = CreateSurface(&ddsd, &lpDDSPrimary, NULL);
	if(hresult != DD_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "CreateSurface(lpDDSPrimary)");
		return FALSE;
	}

	RECT lpRect;
	GetWindowRect(GetDesktopWindow(), &lpRect);
	int w = lpRect.right - lpRect.left;
	int h = lpRect.bottom - lpRect.top;


	ZeroMemory(&ddsd, sizeof(ddsd));
	ddsd.dwSize = sizeof(ddsd);
	ddsd.dwFlags = DDSD_CAPS | DDSD_HEIGHT | DDSD_WIDTH;
	ddsd.ddsCaps.dwCaps = DDSCAPS_OFFSCREENPLAIN | DDSCAPS_3DDEVICE;
	// The RGB device exposed by Remote Desktop cannot allocate video memory.
	ddsd.ddsCaps.dwCaps |= lpD3DDeviceDesc->bIsHardware ? DDSCAPS_VIDEOMEMORY : DDSCAPS_SYSTEMMEMORY;
	ddsd.dwWidth = w;
	ddsd.dwHeight = h;

	hresult = CreateSurface(&ddsd, &lpDDSBack, NULL);

	if(hresult != DD_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "CreateSurface(back) HRESULT=0x%08lX", hresult);
		return FALSE;
	}

	lpDD->CreateClipper(0, &lpDDClipper, NULL);
	lpDDClipper->SetHWnd(0, hWnd);
	lpDDSPrimary->SetClipper(lpDDClipper);
	lpDDClipper->Release();


	DDPIXELFORMAT	ddpx;

	ZeroMemory(&ddsd, sizeof(ddsd));
	ddsd.dwSize = sizeof(ddsd);
	ddsd.dwFlags = DDSD_CAPS |
		DDSD_WIDTH |
		DDSD_HEIGHT |
		DDSD_PIXELFORMAT;

	ddsd.dwWidth = w;
	ddsd.dwHeight = h;

	lpD3D->EnumZBufferFormats(lpD3DDeviceDesc->guid, EnumZBufferCallback, (VOID *)&ddpx);

	memcpy(&ddsd.ddpfPixelFormat, &ddpx, sizeof(DDPIXELFORMAT));



	::CopyMemory(&g_ddpfPixelFormatZ, &ddsd.ddpfPixelFormat, sizeof(g_ddpfPixelFormatZ));



	if(lpD3DDeviceDesc->bIsHardware)
		ddsd.ddsCaps.dwCaps = DDSCAPS_ZBUFFER | DDSCAPS_VIDEOMEMORY;
	else
		ddsd.ddsCaps.dwCaps = DDSCAPS_ZBUFFER | DDSCAPS_SYSTEMMEMORY;


	hresult = CreateSurface(&ddsd, &lpDDSZBuffer, NULL);
	if(hresult != DD_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "CreateSurface(lpDDSZBuffer)");
		return FALSE;
	}


	hresult = lpDDSBack->AddAttachedSurface(lpDDSZBuffer);
	if(hresult != DD_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "lpDDSBack->AddAttachedSurface");
		return FALSE;
	}


	hresult = lpD3D->CreateDevice(lpD3DDeviceDesc->guid,
		lpDDSBack,
		&lpD3DDevice,
		NULL);

	if(hresult != D3D_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "lpD3D->CreateDevice HRESULT=0x%08lX", hresult);
		return FALSE;
	}


	D3DRect.x1 = 0;
	D3DRect.y1 = 0;
	D3DRect.x2 = w;
	D3DRect.y2 = h;

	char requested[32] = {};
	DWORD size = GetEnvironmentVariableA("ZEROPT_RENDERER", requested, sizeof(requested));
	if (size >= sizeof(requested))
		return FALSE;
	windowRenderer = WindowRenderer::open(hWnd, requested);
	if (windowRenderer)
	{
		windowRenderer->resize(Width, Height);
		FrameTrace::renderer = windowRenderer->name();
	}
	else
	{
		FrameTrace::renderer = lpD3DDeviceDesc->bIsHardware ? "directdraw-hal" : "directdraw-software";
		if (size && _stricmp(requested, "legacy"))
			Log::getInstance()->output(LOG_ERROR, "Renderer unavailable, using %s", FrameTrace::renderer);
	}
	return CreateViewport();
}


BOOL RenderDevice::CreateViewport()
{

	HRESULT hresult = lpD3D->CreateViewport(&lpD3DViewport, NULL);
	if(hresult != D3D_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "Failed to set CreateViewport()");
		return FALSE;
	}


	hresult = lpD3DDevice->AddViewport(lpD3DViewport);
	if(hresult != D3D_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "Failed to set AddViewport()");
		return FALSE;
	}

	D3DVIEWPORT2 Viewdata;
	ZeroMemory(&Viewdata, sizeof(D3DVIEWPORT2));

	Viewdata.dwSize = sizeof(Viewdata);
	Viewdata.dwX = D3DRect.x1;
	Viewdata.dwY = D3DRect.y1;

	Viewdata.dwWidth = D3DRect.x2;
	Viewdata.dwHeight = D3DRect.y2;
	Viewdata.dvClipWidth = 2.0f;
	Viewdata.dvClipHeight = (float)(D3DRect.y2 * 2.0 / D3DRect.x2);
	Viewdata.dvClipX = -1.0f;
	Viewdata.dvClipY = Viewdata.dvClipHeight / 2.0f;
	Viewdata.dvMinZ = 0.0f;
	Viewdata.dvMaxZ = 1.0f;





	hresult = lpD3DViewport->SetViewport2(&Viewdata);
	if(hresult != D3D_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "Failed to set SetViewport2()");
		return FALSE;
	}


	hresult = lpD3DDevice->SetCurrentViewport(lpD3DViewport);
	if(hresult != D3D_OK)
	{
		Log::getInstance()->output(LOG_ERROR, "Failed to set SetCurrentViewport()");
		return FALSE;
	}


	if(!windowRenderer && Settings::getInstance()->isMotionBlur())
	{
		CreateNewRenderTarget();
	}

	return TRUE;
}


void RenderDevice::InitRender()
{

	SetRenderState(D3DRENDERSTATE_ZENABLE, TRUE);
	SetRenderState(D3DRENDERSTATE_ZWRITEENABLE, TRUE);
	SetRenderState(D3DRENDERSTATE_ZFUNC, D3DCMP_LESSEQUAL);




	SetRenderState(D3DRENDERSTATE_TEXTUREHANDLE, 0);


	SetRenderState(D3DRENDERSTATE_DITHERENABLE, TRUE);

	SetRenderState(D3DRENDERSTATE_TEXTUREADDRESS, D3DTADDRESS_WRAP);
	SetRenderState(D3DRENDERSTATE_TEXTUREPERSPECTIVE, TRUE);


	SetRenderState(D3DRENDERSTATE_TEXTUREMAG, D3DFILTER_LINEAR);
	SetRenderState(D3DRENDERSTATE_TEXTUREMIN, D3DFILTER_LINEAR);

	SetRenderState(D3DRENDERSTATE_SPECULARENABLE, TRUE);
	SetRenderState(D3DRENDERSTATE_COLORKEYENABLE, FALSE);

	SetRenderState(D3DRENDERSTATE_TEXTUREMAPBLEND, D3DTBLEND_MODULATE);

	SetRenderState(D3DRENDERSTATE_ALPHABLENDENABLE, TRUE);
	SetRenderState(D3DRENDERSTATE_DESTBLEND, D3DBLEND_INVSRCALPHA);
	SetRenderState(D3DRENDERSTATE_SRCBLEND, D3DBLEND_SRCALPHA);

	smRender.AlphaTestDepth = 60;
	smRender.dwMatDispMask = sMATS_SCRIPT_NOTVIEW;
	smRender.DeviceRendMode = TRUE;
	smRender.ZWriteAuto = FALSE;
}


bool RenderDevice::HasWindowRenderer() const
{
	return windowRenderer != nullptr;
}

int RenderDevice::Flip()
{
	if (windowRenderer)
	{
		windowRenderer->endFrame();
		++smFlipCount;
		return windowRenderer->present();
	}

	if(ParkPlaying && (smFlipCount & 1) == 0)
	{
		updateFrameWin_Video();
		return TRUE;
	}

	if(Settings::getInstance()->getWindowMode() || (hFocusWnd && (smFlipCount & 1) == 0))
	{
		updateFrameWin();
		return TRUE;
	}


	HRESULT hresult = lpDDSPrimary->Flip(NULL, DDFLIP_WAIT);
	if(hresult == DDERR_SURFACELOST)
	{
		lpDDSPrimary->Restore();
		return FALSE;
	}
	smFlipCount++;

	return TRUE;
}

void RenderDevice::updateFrameWin_Video()
{
	RECT                rcRect;
	RECT                rcRect1;
	RECT                rcRect2;
	RECT                rcRect3;
	RECT                rcRect4;

	RECT                destRect;
	RECT                destRect1;
	RECT                destRect2;
	RECT                destRect3;
	RECT                destRect4;
	HRESULT             ddrval;
	POINT				pt;

	GetClientRect(hwnd, &destRect);

	pt.x = pt.y = 0;
	ClientToScreen(hwnd, &pt);
	OffsetRect(&destRect, pt.x, pt.y);






	rcRect.left = 0;
	rcRect.right = Settings::getInstance()->getWidth();
	rcRect.top = 0;
	rcRect.bottom = Settings::getInstance()->getHeight();

	destRect1.left = 0;
	destRect1.right = Settings::getInstance()->getWidth();
	destRect1.top = 0;
	destRect1.bottom = ParkPlayRect.top;

	destRect2.left = 0;
	destRect2.right = ParkPlayRect.left;
	destRect2.top = ParkPlayRect.top;
	destRect2.bottom = ParkPlayRect.bottom;

	destRect3.left = ParkPlayRect.right;
	destRect3.right = Settings::getInstance()->getWidth();
	destRect3.top = ParkPlayRect.top;
	destRect3.bottom = ParkPlayRect.bottom;

	destRect4.left = 0;
	destRect4.right = Settings::getInstance()->getWidth();
	destRect4.top = ParkPlayRect.bottom;
	destRect4.bottom = Settings::getInstance()->getHeight();


	rcRect1.left = 0;
	rcRect1.right = Settings::getInstance()->getWidth();
	rcRect1.top = 0;
	rcRect1.bottom = ParkPlayRect.top;


	rcRect2.left = 0;
	rcRect2.right = ParkPlayRect.left;
	rcRect2.top = ParkPlayRect.top;
	rcRect2.bottom = ParkPlayRect.bottom;


	rcRect3.left = ParkPlayRect.right;
	rcRect3.right = Settings::getInstance()->getWidth();
	rcRect3.top = ParkPlayRect.top;
	rcRect3.bottom = ParkPlayRect.bottom;

	rcRect4.left = 0;
	rcRect4.right = Settings::getInstance()->getWidth();
	rcRect4.top = ParkPlayRect.bottom;
	rcRect4.bottom = Settings::getInstance()->getHeight();


	while(1)
	{
		ddrval = Blt(lpDDSPrimary, &destRect1, lpDDSBack, &rcRect1, NULL, NULL);
		ddrval = Blt(lpDDSPrimary, &destRect2, lpDDSBack, &rcRect2, NULL, NULL);
		ddrval = Blt(lpDDSPrimary, &destRect3, lpDDSBack, &rcRect3, NULL, NULL);
		ddrval = Blt(lpDDSPrimary, &destRect4, lpDDSBack, &rcRect4, NULL, NULL);
		if(ddrval == DD_OK) break;
		if(ddrval == DDERR_SURFACELOST)
		{

			if(ddrval != DD_OK)
				return;
		}
		if(ddrval != DDERR_WASSTILLDRAWING)
			break;

	}

}

void RenderDevice::updateFrameWin()
{
	RECT                rcRect;
	RECT                destRect;
	HRESULT             ddrval;
	POINT				pt;

	GetClientRect(hwnd, &destRect);

	pt.x = pt.y = 0;
	ClientToScreen(hwnd, &pt);
	OffsetRect(&destRect, pt.x, pt.y);




	rcRect.left = 0;
	rcRect.right = Settings::getInstance()->getWidth();
	rcRect.top = 0;
	rcRect.bottom = Settings::getInstance()->getHeight();

	while(1)
	{
		ddrval = Blt(lpDDSPrimary, &destRect, lpDDSBack, &rcRect, NULL, NULL);
		if(ddrval == DD_OK)
			break;

		if(ddrval == DDERR_SURFACELOST)
		{
			if(ddrval != DD_OK)
				return;
		}
		if(ddrval != DDERR_WASSTILLDRAWING)
			break;
		if(FrameTrace::active)
			FrameTrace::active->retries++;

	}
}

bool RenderDevice::autoAdjust(int width, int height)
{
	extern BOOL bAdjustWindow;
	extern void resizeOpening();
	extern void resizeLogin();
	extern void resizeSin();
	extern void resizePartyUI();

	if(Settings::getInstance()->getWindowMode())
	{
		if(bAdjustWindow)
		{
			Settings::getInstance()->setWidth(width);
			Settings::getInstance()->setHeight(height);
			if (windowRenderer && width > 0 && height > 0)
				windowRenderer->resize(width, height);

			//Atualiza as variáveis.
			MidX = Settings::getInstance()->getWidth() / 2;
			MidY = Settings::getInstance()->getHeight() / 2;
			//MidY -= 59;


			D3DRect.x1 = 0;
			D3DRect.y1 = 0;
			D3DRect.x2 = Settings::getInstance()->getWidth();
			D3DRect.y2 = Settings::getInstance()->getHeight();

			// Get variable addresses.
			extern float g_fWinSizeRatio_X;
			extern float g_fWinSizeRatio_Y;



			g_fWinSizeRatio_X = float(Settings::getInstance()->getWidth()) / 800.f;

			extern int WinSizeX;
			extern int WinSizeY;
			WinSizeX = Settings::getInstance()->getWidth();
			WinSizeY = Settings::getInstance()->getHeight();

			g_fWinSizeRatio_Y = float(Settings::getInstance()->getHeight()) / 600.f;

			SetDxProjection((g_PI / 4.4f), Settings::getInstance()->getWidth(), Settings::getInstance()->getHeight(), 20.f, 4000.f);

			resizeOpening();
			resizeLogin();
			resizeSin();
			resizePartyUI();

			// widescreen
			if(Settings::getInstance()->isWideScreen())
			{
				viewdistZ = (Settings::getInstance()->getHeight() * 4) / 3;
				smRender.SMMULT_PERSPECTIVE_HEIGHT = RENDCLIP_DEFAULT_MULT_PERSPECTIVE_HEIGHT;

			}
			else
			{
				viewdistZ = Settings::getInstance()->getWidth();
				smRender.SMMULT_PERSPECTIVE_HEIGHT = RENDCLIP_DEFAULT_MULT_PERSPECTIVE_HEIGHT;
			}

			if(renderDevice.IsDevice())
			{
				renderDevice.InitRender();
			}
		}
	}

	return true;
}


void RenderDevice::ClearViewport(DWORD flags)
{
	if (windowRenderer)
		return windowRenderer->clear(flags, smBackColor);
	lpD3DViewport->Clear2(1UL, &renderDevice.D3DRect, flags, smBackColor, 1, 0L);
}

BOOL RenderDevice::IsDevice()
{
	if(lpD3DDevice)
		return TRUE;

	return FALSE;
}

void RenderDevice::SetRenderState(_D3DRENDERSTATETYPE stateType, DWORD value)
{
	if(lpD3DDevice)
	{
		if (windowRenderer)
			return windowRenderer->renderState(stateType, value);
		lpD3DDevice->SetRenderState(stateType, value);
	}
}

void RenderDevice::SetTextureStageState(DWORD stage, D3DTEXTURESTAGESTATETYPE type, DWORD value)
{
	if (windowRenderer)
		return windowRenderer->stageState(stage, type, value);
	lpD3DDevice->SetTextureStageState(stage, type, value);
}

HRESULT RenderDevice::EnumTextureFormats(LPD3DENUMPIXELFORMATSCALLBACK Textures, LPVOID TexturePixelFormat)
{
	return lpD3DDevice->EnumTextureFormats(Textures, TexturePixelFormat);
}

HRESULT RenderDevice::SetTransform(D3DTRANSFORMSTATETYPE type, LPD3DMATRIX matrix)
{
	return lpD3DDevice->SetTransform(type, matrix);
}

HRESULT  RenderDevice::SetTexture(DWORD sampler, DRZTEXTURE2 texture)
{
	if (windowRenderer)
	{
		windowRenderer->bind(sampler, texture);
		return S_OK;
	}
	return lpD3DDevice->SetTexture(sampler, texture);
}

HRESULT RenderDevice::SetRenderTarget(DIRECTDRAWSURFACE pRenderTarget, DWORD RenderTargetIndex)
{
	return lpD3DDevice->SetRenderTarget(pRenderTarget, RenderTargetIndex);
}

HRESULT RenderDevice::GetRenderTarget(DIRECTDRAWSURFACE* renderTarget)
{
	return lpD3DDevice->GetRenderTarget(renderTarget);

}

HRESULT RenderDevice::DrawPrimitive(D3DPRIMITIVETYPE PrimitiveType, DWORD VertexTypeDesc, LPVOID Vertices, DWORD VertexCount, DWORD Flags)
{
	if (windowRenderer)
		return windowRenderer->draw(PrimitiveType, VertexTypeDesc, Vertices, VertexCount);
	return lpD3DDevice->DrawPrimitive(PrimitiveType, VertexTypeDesc, Vertices, VertexCount, Flags);
}

HRESULT RenderDevice::Blt(DIRECTDRAWSURFACE targetSurface, LPRECT lpDestRect, DIRECTDRAWSURFACE srcSurface, LPRECT srcRect, DWORD dwFlags, LPDDBLTFX  lpDDBltFx)
{
	HRESULT hr = NULL;

	if(targetSurface)
	{
		if (windowRenderer && targetSurface == lpDDSBack && lpDestRect && srcSurface)
			return windowRenderer->blit(srcSurface, srcRect, *lpDestRect, (dwFlags & (DDBLT_KEYSRC | DDBLTFAST_SRCCOLORKEY)) != 0);
		hr = targetSurface->Blt(lpDestRect, srcSurface, srcRect, dwFlags, lpDDBltFx);

		if(FAILED(hr))
		{
			//Log::getInstance()->output(LOG_ERROR, "DirectX Error - Blt() failed");
		}
	}

	return hr;
}

HRESULT RenderDevice::BltFast(DIRECTDRAWSURFACE targetSurface, DWORD dwX, DWORD dwY, DIRECTDRAWSURFACE srcSurface, LPRECT srcRect, DWORD dwFlags)
{
	if (windowRenderer && targetSurface == lpDDSBack && srcRect)
	{
		RECT dest = { LONG(dwX), LONG(dwY), LONG(dwX) + srcRect->right - srcRect->left,
			LONG(dwY) + srcRect->bottom - srcRect->top };
		return windowRenderer->blit(srcSurface, srcRect, dest, (dwFlags & DDBLTFAST_SRCCOLORKEY) != 0);
	}
	HRESULT hr = targetSurface->BltFast(dwX, dwY, srcSurface, srcRect, dwFlags);

	return hr;
}


HRESULT RenderDevice::CreateSurface(LPDDSURFACEDESC2 SurfaceDesc, DIRECTDRAWSURFACE* surface, IUnknown* UnkPointer)
{
	return lpDD->CreateSurface(SurfaceDesc, surface, UnkPointer);
}

HRESULT RenderDevice::BeginScene()
{
	if(lpD3DDevice)
	{
		if(FrameTrace::active)
			FrameTrace::active->scenes++;
		if (windowRenderer)
			return S_OK;
		return lpD3DDevice->BeginScene();
	}

	return NULL;

}

HRESULT RenderDevice::EndScene()
{
	if(lpD3DDevice)
	{
		if (windowRenderer)
			return S_OK;
		return lpD3DDevice->EndScene();
	}

	return NULL;
}

