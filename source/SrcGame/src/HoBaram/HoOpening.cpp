
#include "sinbaram\\SinLinkHeader.h"
#include "..\\HoBaram\\HoLinkHeader.h"
#include "..\\smreg.h"
#include "..\\HoBaram\\HoTextFile.h"
#include "..\\HoBaram\\HoMinMax.h"
#include "..\\HoBaram\\HoNewParticle.h"
#include "..\\HoBaram\\HoNewParticleMgr.h"
#include "Language\\language.h"
#include "..\\CAutoCamera.h"

#include "Font\Font.h"
#include "Settings\Settings.h"
#include "Settings\UI.h"
#include "File\File.h"
#include "Login\Login.h"

extern int			iSettingsBg;
extern int			iSettingsButton[2];
extern int			iSettingsRelog;
extern int			iSettingsSave;
extern int			iSettingsCheckBox[2];



static CAutoCamera		s_AutoCamera;

#ifdef _LANGUAGE_BRAZIL	
char *szJoinWebUrl = "http://www.zeropt.com.br";
#endif

extern POINT3D WaveCameraPosi;
extern int	   WaveCameraFactor;
extern int	   WaveCameraTimeCount;
extern int	   WaveCameraDelay;
extern BOOL	   WaveCameraFlag;

char	UserAccount[ACCOUNT_SIZE];
char	UserPassword[PASSWORD_SIZE];

HoOpening::HoOpening()
{


	Stage = NULL;
	PatCamera = NULL;

	LogoBlendValue = 0;
	LoginBlendValue = 0;

	Load();
	StartConnectServerFlag = FALSE;
	WorkState = STATE_OPENING;

	MidY = (600 / 2);
	SetWindowText(hTextWnd, NULL);

	memset(UserAccount, 0, sizeof(UserAccount));
	memset(UserPassword, 0, sizeof(UserPassword));

	TarDist = 1600 * fONE;
	CaAngle.x = 220;
	CaAngle.y = 0;
	CaAngle.z = 0;




	MouseDownServerIndex = -1;
	CameraFrame = 0;
}

HoOpening::~HoOpening()
{
	Close();
}

int HoOpening::Init()
{
	GameErrorValue = -1;
	ConnectErrorCount = 0;
	FocusWndFlag = FALSE;
	SetWindowText(hTextWnd, "");
	SendMessage(hTextWnd, EM_SETLIMITTEXT, 31, 0);

	LoginInputState = 0;
	ConnectError = ERROR_NONE;
	ServerWaitTimeCount = 0;
	StartQuitFlag = FALSE;

	WorkState = STATE_OPENING;
	StartConnectServerFlag = FALSE;
	ConnectServerSucessFlag = FALSE;

	FadeCurrentState = FADE_OUT;
	FadeNextState = FADE_OUT;

	LogoBlendValue = 0;
	LoginBlendValue = 0;
	ServerSelectBlendValue = 0;

	MidX = WinSizeX / 2;
	MidY = WinSizeY / 2;

	SetWindowText(hTextWnd, NULL);

	memset(UserAccount, 0, sizeof(UserAccount));
	memset(UserPassword, 0, sizeof(UserPassword));

	TarDist = 400 * fONE;

	CaAngle.x = 100;
	CaAngle.y = 0;
	CaAngle.z = 0;

	SetFade();

	smInitColorZClip(0, 0, 0);

	smRender.Color_R = 40;
	smRender.Color_G = 0;
	smRender.Color_B = -30;
	smRender.Color_A = 0;
	smRender.ClearLight();

	StopBGM();
	OpenBGM("game\\GUI\\Opening\\Login\\UI\\Intro.wav");
	PlayBGM();

	SetVolumeBGM(OpeningBgmVolume);

	std::string id;

	try
	{
		File file("Settings.ini");

		id = file.readString("Game", "LastAccount");
	}
	catch(FileException &e)
	{
		char buffer[100] = { 0 };
		strcpy_s(buffer, sizeof(buffer), e.what());
		Log::getInstance()->output(LOG_GAME, buffer);
	}

	if(!id.empty())
	{
		memset(UserAccount, 0, sizeof(UserAccount));
		memcpy(UserAccount, id.c_str(), id.size());
		LoginInputState = 1;
	}

	CurrentWorkState = STATE_OPENING;
	NextWorkState = STATE_OPENING;
	MouseDownServerIndex = -1;
	MouseDownFlag = FALSE;

	CameraFrame = 160;

	g_NewParticleMgr.Init();
	InitAssaEffect();

	InitCinemaFadeEffect();



	smIdentityMatrix(m_CameraRotInvert);

	m_IsDrawOpening = TRUE;
	m_AutoCameraFrameTime = 50;
	m_ParticleSpawnTimeCount = 0;

	s_AutoCamera.m_Frame = 0;


	m_AddWidth = (Settings::getInstance()->getWidth() - 800) / 2;
	m_AddHeight = (Settings::getInstance()->getHeight() - 600) / 2;

	startLogoX = 100 + m_AddWidth;
	startLogoY = 63 + m_AddHeight;
	startLogoAddX = 32;
	startAccountAddX = 230;
	startAccountAddY = 280;

	POINT3D p;
	p.x = 50 * 256;
	p.y = 468 * 256;
	p.z = -840 * 256;

	g_NewParticleMgr.Start("Opening", p);

	return TRUE;
}


extern void ReadTexSettings();

void HoOpening::SetCameraCharPos(void)
{
	int x = 0;
	int y = 0;
	int z = (440 << FLOATNS);

	smEMATRIX eCameraRotInvert;
	smEMatrixInvert(eCameraRotInvert, s_AutoCamera.m_eCameraRotMat);

	memcpy((smEMATRIX *)&m_CameraRotInvert, &eCameraRotInvert, sizeof(smEMATRIX));
	smMatrixShift(m_CameraRotInvert, 4);

	int rx = x * m_CameraRotInvert._11 +
		y * m_CameraRotInvert._21 +
		z * m_CameraRotInvert._31;

	int ry = x * m_CameraRotInvert._12 +
		y * m_CameraRotInvert._22 +
		z * m_CameraRotInvert._32;

	int rz = x * m_CameraRotInvert._13 +
		y * m_CameraRotInvert._23 +
		z * m_CameraRotInvert._33;

	rx >>= FLOATS_EM;
	ry >>= FLOATS_EM;
	rz >>= FLOATS_EM;

	lpCurPlayer->pX = int(s_AutoCamera.m_fCameraPos_x) + rx;
	lpCurPlayer->pY = int(s_AutoCamera.m_fCameraPos_y) + ry;
	lpCurPlayer->pZ = int(s_AutoCamera.m_fCameraPos_z) + rz;
}





void HoOpening::SetParticleEffectSpawn(void)
{
	m_ParticleSpawnTimeCount++;
	if((m_ParticleSpawnTimeCount % 70) != 0)
		return;

	m_ParticleSpawnTimeCount = 0;


	POINT3D curPos;
	POINT3D desPos;
	int		rx, ry, rz;
	int		Type = (rand() % 100);
	int		rand_1 = (rand() % 1000) << 8;
	int		rand_2 = (rand() % 1000) << 8;
	int		rand_3 = (rand() % 1000) << 8;
	int		rand_4 = (rand() % 1000) << 8;


	if(Type < 10)
	{
		curPos.x = -rand_1;
		desPos.x = rand_2;
	}
	else
	{
		curPos.x = rand_1;
		desPos.x = -rand_2;
	}


	curPos.y = 200000;
	desPos.y = -200000;

	if(Type < 30)
	{
		curPos.z = rand_1;
		desPos.z = rand_2;
	}
	else
	{
		curPos.z = rand_3;
		desPos.z = rand_4;
	}


	rx = curPos.x * m_CameraRotInvert._11 +
		curPos.y * m_CameraRotInvert._21 +
		curPos.z * m_CameraRotInvert._31;

	ry = curPos.x * m_CameraRotInvert._12 +
		curPos.y * m_CameraRotInvert._22 +
		curPos.z * m_CameraRotInvert._32;

	rz = curPos.x * m_CameraRotInvert._13 +
		curPos.y * m_CameraRotInvert._23 +
		curPos.z * m_CameraRotInvert._33;

	rx >>= FLOATS_EM;
	ry >>= FLOATS_EM;
	rz >>= FLOATS_EM;

	curPos.x = lpCurPlayer->pX + rx;
	curPos.y = lpCurPlayer->pY + ry;
	curPos.z = lpCurPlayer->pZ + rz;


	rx = desPos.x * m_CameraRotInvert._11 +
		desPos.y * m_CameraRotInvert._21 +
		desPos.z * m_CameraRotInvert._31;

	ry = desPos.x * m_CameraRotInvert._12 +
		desPos.y * m_CameraRotInvert._22 +
		desPos.z * m_CameraRotInvert._32;

	rz = desPos.x * m_CameraRotInvert._13 +
		desPos.y * m_CameraRotInvert._23 +
		desPos.z * m_CameraRotInvert._33;

	rx >>= FLOATS_EM;
	ry >>= FLOATS_EM;
	rz >>= FLOATS_EM;

	desPos.x = lpCurPlayer->pX + rx;
	desPos.y = lpCurPlayer->pY + ry;
	desPos.z = lpCurPlayer->pZ + rz;


	AssaParticle_TerrainFire(&curPos, &desPos);
}






int HoOpening::DebugModeLoadFieldInfo(void)
{
	FILE *fp = fopen("game\\GUI\\Opening\\Login\\UI\\OpeningField.txt", "rb");
	if(fp == NULL)
		return FALSE;

	Stage = NULL;


	char *p, line[256], decode[256], strBuff[256];
	while(!feof(fp))
	{
		if(fgets(line, 255, fp) == NULL)
		{
			fclose(fp);
			break;
		}

		p = GetWord(decode, line);


		if(lstrcmp(decode, "*필드명") == 0)
		{
			p = GetWord(strBuff, p);
			Stage = smSTAGE3D_ReadASE(strBuff);
			if(Stage)
				Stage->Head = TRUE;
		}
		else if(lstrcmp(decode, "*카메라명") == 0)
		{
			p = GetWord(strBuff, p);
			s_AutoCamera.ReadASE_AutoCamera(strBuff);
		}
		else if(lstrcmp(decode, "*카메라속도") == 0)
		{
			p = GetWord(strBuff, p);
			m_AutoCameraFrameTime = atoi(strBuff);
		}
		else if(lstrcmp(decode, "*워프프레임") == 0)
		{
			p = GetWord(strBuff, p);
			int StFrame = atoi(strBuff);

			p = GetWord(strBuff, p);
			int EndFrame = atoi(strBuff);

			s_AutoCamera.SetWarpFrame(StFrame, EndFrame);
		}
		else if(lstrcmp(decode, "*지형물체") == 0)
		{
			p = GetWord(strBuff, p);
			Stage->StageObject->AddObjectFile(strBuff);
		}
		else if(lstrcmp(decode, "*지형애니") == 0)
		{
			p = GetWord(strBuff, p);
			Stage->StageObject->AddObjectFile(strBuff, strBuff);
		}
	}

	fclose(fp);

	if(Stage == NULL)
		return FALSE;

	return TRUE;
}

int GetClick(DWORD x, DWORD y, DWORD L, DWORD A)
{
	DWORD XMouse = pCursorPos.x;
	DWORD YMouse = pCursorPos.y;
	int Resultado = 0;

	extern bool clickable;

	if(clickable)
	{

		if(XMouse > x)
		{
			if(XMouse < (x + L - 1))
			{
				if(YMouse > y)
				{
					if(YMouse < (y + A - 1))
					{
						Resultado = 1;
					}
				}
			}
		}
	}
	return Resultado;
}

char ratio[4] = { 0 };

int HoOpening::Load()
{


	int IsLoad = FALSE;
	PatCamera = NULL;
	ObjCamera = NULL;

	if(smConfig.getSecurity() >= AccountTypes::SEC_MODERATOR)
		IsLoad = DebugModeLoadFieldInfo();

	if(IsLoad == FALSE)
	{
		Stage = smSTAGE3D_ReadASE("StartImage\\Opening\\Map\\stage.ASE");
		if(Stage)
		{
			Stage->Head = TRUE;
			s_AutoCamera.ReadASE_AutoCamera("StartImage\\Opening\\opening_camera.ASE");
			s_AutoCamera.SetWarpFrame(472, 473);
			Stage->StageObject->AddObjectFile("StartImage\\Opening\\Map\\st-ani02.ASE");
			Stage->StageObject->AddObjectFile("StartImage\\Opening\\Map\\st-ani03.ASE");
			Stage->StageObject->AddObjectFile("StartImage\\Opening\\babel\\st-ani04.ASE", "StartImage\\Opening\\babel\\st-ani04.ASE");
			Stage->StageObject->AddObjectFile("StartImage\\Opening\\npc\\opening_NPC_A.ASE", "StartImage\\Opening\\npc\\opening_NPC_A.ASE");
			Stage->StageObject->AddObjectFile("StartImage\\Opening\\npc\\opening_NPC_B.ASE", "StartImage\\Opening\\npc\\opening_NPC_B.ASE");
			Stage->StageObject->AddObjectFile("StartImage\\Opening\\npc\\opening_NPC_C.ASE", "StartImage\\Opening\\npc\\opening_NPC_C.ASE");
			Stage->StageObject->AddObjectFile("StartImage\\Opening\\npc\\opening_NPC_D.ASE", "StartImage\\Opening\\npc\\opening_NPC_D.ASE");
			Stage->StageObject->AddObjectFile("StartImage\\Opening\\npc\\opening_NPC_E.ASE", "StartImage\\Opening\\npc\\opening_NPC_E.ASE");
			Stage->StageObject->AddObjectFile("StartImage\\Opening\\npc\\opening_NPC_F.ASE", "StartImage\\Opening\\npc\\opening_NPC_F.ASE");
		}
		else
		{
			Stage = smSTAGE3D_ReadASE("game\\maps\\login\\login.ASE");
			if(Stage)
			{
				Stage->Head = TRUE;

				ZeroMemory(&s_AutoCamera, sizeof(CAutoCamera));

				//Camera Position
				s_AutoCamera.m_fCameraPos_x = 100.0f * 256.0f;
				s_AutoCamera.m_fCameraPos_y = 480.0f * 256.0f;
				s_AutoCamera.m_fCameraPos_z = -880.0f * 256.0f;

				//Camera Rotation
				s_AutoCamera.m_iCameraRot_x = 0;
				s_AutoCamera.m_iCameraRot_y = 0x0110;
				s_AutoCamera.m_iCameraRot_z = 0;

				s_AutoCamera.m_eCameraRotMat._11 = 0x7FC8;
				s_AutoCamera.m_eCameraRotMat._12 = 0xFFFFFFF4;
				s_AutoCamera.m_eCameraRotMat._13 = 0x07A4;
				s_AutoCamera.m_eCameraRotMat._14 = 0;
				s_AutoCamera.m_eCameraRotMat._21 = 0x03;
				s_AutoCamera.m_eCameraRotMat._22 = 0x8000;
				s_AutoCamera.m_eCameraRotMat._23 = 0;
				s_AutoCamera.m_eCameraRotMat._24 = 0;
				s_AutoCamera.m_eCameraRotMat._31 = 0x0D00;
				s_AutoCamera.m_eCameraRotMat._32 = 0;
				s_AutoCamera.m_eCameraRotMat._33 = 0x4030;
				s_AutoCamera.m_eCameraRotMat._34 = 0;
			}
		}
	}

	if(Stage == NULL)
		return FALSE;

	smGameStage[0] = Stage;
	smGameStage[1] = NULL;


	// Prefer classic six-tile BearPT login UI when staged under StartImage\Opening\.
	const bool classicOpening = GetFileAttributesA("StartImage\\Opening\\GameLogo1.tga") != INVALID_FILE_ATTRIBUTES;
	singlePanel = !classicOpening &&
		GetFileAttributesA("game\\GUI\\Opening\\Login\\UI\\GameLogo1.tga") == INVALID_FILE_ATTRIBUTES &&
		GetFileAttributesA("game\\GUI\\Opening\\Login\\UI\\window.tga") != INVALID_FILE_ATTRIBUTES;
	if (classicOpening)
	{
		GameLogo[0] = CreateTextureMaterial("StartImage\\Opening\\GameLogo1.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		GameLogo[1] = CreateTextureMaterial("StartImage\\Opening\\GameLogo2.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		GameLogo[2] = CreateTextureMaterial("StartImage\\Opening\\GameLogo3.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		GameLogo[3] = CreateTextureMaterial("StartImage\\Opening\\GameLogo4.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		GameLogo[4] = CreateTextureMaterial("StartImage\\Opening\\GameLogo5.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		GameLogo[5] = CreateTextureMaterial("StartImage\\Opening\\GameLogo6.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);

		ButtonLoginImage[0] = CreateTextureMaterial("StartImage\\Opening\\S_login_.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		ButtonLoginImage[1] = CreateTextureMaterial("StartImage\\Opening\\S_login.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);

		ButtonNewJoinImage[0] = CreateTextureMaterial("StartImage\\Opening\\S_New_.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		ButtonNewJoinImage[1] = CreateTextureMaterial("StartImage\\Opening\\S_New.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);

		ButtonQuitImage[0] = CreateTextureMaterial("StartImage\\Opening\\S_Exit_.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		ButtonQuitImage[1] = CreateTextureMaterial("StartImage\\Opening\\S_Exit.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);

		PristonLogoImage = CreateTextureMaterial("StartImage\\Opening\\priston_txt.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
	}
	else if (singlePanel)
	{
		GameLogo[0] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\window.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		GameLogo[1] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\input.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		ButtonLoginImage[0] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\btnlogin.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		ButtonLoginImage[1] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\btnlogin_.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		ButtonQuitImage[0] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\btnexit.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		ButtonQuitImage[1] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\btnexit_.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
	}
	else
	{
		GameLogo[0] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\GameLogo1.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		GameLogo[1] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\GameLogo2.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		GameLogo[2] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\GameLogo3.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		GameLogo[3] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\GameLogo4.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		GameLogo[4] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\GameLogo5.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		GameLogo[5] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\GameLogo6.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);

		ButtonLoginImage[0] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\S_login_.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		ButtonLoginImage[1] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\S_login.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);

		ButtonNewJoinImage[0] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\S_New_.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		ButtonNewJoinImage[1] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\S_New.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);

		ButtonQuitImage[0] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\S_Exit_.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
		ButtonQuitImage[1] = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\S_Exit.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);

#ifdef _LANGUAGE_JAPANESE
		PristonLogoImage = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\BlackBox.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
#else
		PristonLogoImage = CreateTextureMaterial("game\\GUI\\Opening\\Login\\UI\\priston_txt.tga", 0, 0, 0, 0, SMMAT_BLEND_ALPHA);
#endif
	}

	BlackBoxImage = CreateTextureMaterial("game\\GUI\\Opening\\Select\\UI\\BlackBox.tga", 0, TRUE, FALSE, FALSE, SMMAT_BLEND_ALPHA);
	WhiteBoxImage = CreateTextureMaterial("game\\GUI\\Opening\\Select\\UI\\WhiteBox.tga", 0, TRUE, FALSE, FALSE, SMMAT_BLEND_ALPHA);


	Message.Init();
	MessageBox.Init();

	ReadTexSettings();
	ReadTextures();

	if(Stage)
	{
		Stage->smMaterialGroup->CheckMatreialTextureSwap();
	}

	return TRUE;
}

BOOL bIsWidescreen = FALSE;

void HoOpening::resize()
{
	MidX = Settings::getInstance()->getWidth() / 2;
	MidY = Settings::getInstance()->getHeight() / 2;

	m_AddWidth = (Settings::getInstance()->getWidth() - 800) / 2;
	m_AddHeight = (Settings::getInstance()->getHeight() - 600) / 2;

	startLogoX = 100 + m_AddWidth;
	startLogoY = 63 + m_AddHeight;
}

void HoOpening::DrawCheckBox(HDC hdc, int x, int y, char * text, bool b)
{
	if(b)
		dsDrawTexImage(iSettingsCheckBox[1], x, y, 15, 15, 255);
	else
		dsDrawTexImage(iSettingsCheckBox[0], x, y, 15, 15, 255);

	HDC opHdc = NULL;

	SetBkMode(opHdc, TRANSPARENT);
	SetTextColor(opHdc, RGB(255, 255, 255));

	if(hFont != NULL)
	{
		HFONT oldFont = NULL;
		oldFont = (HFONT)SelectObject(opHdc, hFont);
		dsTextLineOut(opHdc, x + 20, y, text, strlen(text));

		if(oldFont)
			SelectObject(opHdc, oldFont);
	}
}



int		CaretCount = 0;
DWORD	End = 0;
extern int Client_Version;

#define	DISP_LOGIN_LEN		15


BOOL bDone = FALSE;
int iSave = 0;

extern BOOL bAdjustWindow;

void SaveConfig()
{
	Settings::getInstance()->save();
}

extern int QuitGame();

BOOL bs = FALSE;
int iTime = 0;
extern bool bCaptureOpening;
extern DWORD dwTickCap;

void Relog()
{
	if(bs == FALSE)
	{
		STARTUPINFOA si;
		PROCESS_INFORMATION pi;

		ZeroMemory(&si, sizeof(si));
		si.cb = sizeof(si);
		ZeroMemory(&pi, sizeof(pi));

		CreateProcessA(NULL, "Game.exe", NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi);

		bs = TRUE;
	}

	if(iTime >= 3)
		QuitGame();
	else
		iTime++;
}

bool clickable = true;

bool HoOpening::OverButton(bool exitButton) const
{
	if (singlePanel)
	{
		int left = startLogoX + (exitButton ? 267 : 138) + 31;
		return pCursorPos.x >= left && pCursorPos.x < left + 121 &&
			pCursorPos.y >= startLogoY + 400 && pCursorPos.y < startLogoY + 441;
	}
	int left = startLogoX + 230 + (exitButton ? 100 : -30);
	int top = startLogoY + 320 + 93;
	return pCursorPos.x >= left && pCursorPos.x < left + 64 &&
		pCursorPos.y >= top && pCursorPos.y < top + 32;
}

int HoOpening::Draw()
{
	FastFade();


	int x, y, z;
	int anx, any;



	if(GetFilterEffect() == FILTER_EFFECT_SET_BRIGHT_CONTRAST)
	{
		renderDevice.ClearViewport(D3DCLEAR_ZBUFFER | D3DCLEAR_TARGET);
		ChangeRenderTarget(NEW_TARGET_BACK);
	}


	renderDevice.ClearViewport(D3DCLEAR_ZBUFFER | D3DCLEAR_TARGET);



	int anz;

	x = int(s_AutoCamera.m_fCameraPos_x);
	y = int(s_AutoCamera.m_fCameraPos_y);
	z = int(s_AutoCamera.m_fCameraPos_z) + (WaveCameraFactor * 8);

	anx = s_AutoCamera.m_iCameraRot_x;
	any = s_AutoCamera.m_iCameraRot_y;
	anz = s_AutoCamera.m_iCameraRot_z;

	smRender.OpenCameraPosi(x, y, z, &s_AutoCamera.m_eCameraRotMat);
	DrawOpeningSky(x, y, z, anx, any, anz);
	if(CinemaFadeState != STATE_FADE_OUT)
		Stage->DrawOpeningStage(x, y, z, anx, any, anz, s_AutoCamera.m_Frame);

	DrawCinemaFadeEffect();

	renderDevice.BeginScene();
	g_NewParticleMgr.Draw(x, y, z, anx, any, anz);
	renderDevice.EndScene();

	smRender.CloseCameraPosi();

	if(GetFilterEffect() == FILTER_EFFECT_SET_BRIGHT_CONTRAST && GetRenderTarget() == NEW_TARGET_BACK)
	{
		SetNewTargetTextureState();

		renderDevice.BeginScene();
		RenderFilterEffect();
		renderDevice.EndScene();

		DefaultsNewTargetTextureState();
	}


	IncTextureFrame();

	const bool serverList = NextWorkState == STATE_SERVER_SELECT || NextWorkState == STATE_END ||
		(CurrentWorkState == STATE_SERVER_SELECT && NextWorkState == STATE_LOGIN_INPUT);
	if (singlePanel && (NextWorkState == STATE_LOGIN_INPUT || serverList || CurrentWorkState == STATE_LOGIN_INPUT))
	{
		renderDevice.BeginScene();
		dsDrawTexImage(GameLogo[0], startLogoX - 22, startLogoY - 45, 633, 581, LogoBlendValue);
		if (!serverList)
		{
			dsDrawTexImage(GameLogo[1], startLogoX + 223, startLogoY + 280, 143, 93, LogoBlendValue);
			dsDrawTexImage(ButtonLoginImage[OverButton(false)], startLogoX + 138, startLogoY + 400, 177, 41, LogoBlendValue);
		}
		dsDrawTexImage(ButtonQuitImage[OverButton(true)], startLogoX + 267, startLogoY + 400, 177, 41, LogoBlendValue);
		renderDevice.EndScene();
	}

	if(!singlePanel && (NextWorkState == STATE_LOGIN_INPUT || NextWorkState == STATE_SERVER_SELECT || NextWorkState == STATE_END))
	{
		renderDevice.BeginScene();

		dsDrawTexImage(GameLogo[0], startLogoX, startLogoY, 256, 256, LogoBlendValue);
		dsDrawTexImage(GameLogo[1], startLogoX + 256, startLogoY, 256, 256, LogoBlendValue);
		dsDrawTexImage(GameLogo[2], startLogoX + 256 * 2, startLogoY, 64, 256, LogoBlendValue);
		dsDrawTexImage(PristonLogoImage, 423 + startLogoX, 114 + startLogoY, 128, 32, LogoBlendValue);

		renderDevice.EndScene();
	}

	if(!singlePanel && (NextWorkState == STATE_LOGIN_INPUT || CurrentWorkState == STATE_LOGIN_INPUT ||
		(NextWorkState == STATE_SERVER_SELECT && CurrentWorkState != STATE_SERVER_SELECT)))
	{
		renderDevice.BeginScene();
		dsDrawTexImage(GameLogo[3], startLogoX + startLogoAddX, startLogoY + 256, 256, 256, LogoBlendValue);
		dsDrawTexImage(GameLogo[4], startLogoX + startLogoAddX + 256, startLogoY + 256, 256, 256, LogoBlendValue);
		HoDrawTexImage(GameLogo[5], float(startLogoX + startAccountAddX), float(startLogoY + startAccountAddY), 128.f, 100.f, 0, 0, 128.f, 100.f, LogoBlendValue);

		// LOGIN (classic 64x32 horizontal row: Login - Register - Exit)
		dsDrawTexImage(ButtonLoginImage[OverButton(false) ? 1 : 0], startLogoX + 230 - 30,
			startLogoY + 320 + 93, 64, 32, LogoBlendValue);

		// REGISTER / SITE
		bool overRegister = pCursorPos.x >= (startLogoX + 230 + 32) &&
			pCursorPos.y >= (startLogoY + 320 + 93) &&
			pCursorPos.x < (startLogoX + 230 + 32 + 64) &&
			pCursorPos.y < (startLogoY + 320 + 93 + 32);
		dsDrawTexImage(ButtonNewJoinImage[overRegister ? 1 : 0], startLogoX + 230 + 32,
			startLogoY + 320 + 93, 64, 32, LogoBlendValue);

		// EXIT
		dsDrawTexImage(ButtonQuitImage[OverButton(true) ? 1 : 0], startLogoX + 230 + 100,
			startLogoY + 320 + 93, 64, 32, LogoBlendValue);

		if(dsIsUiDebugEnabled())
		{
			dsDrawDebugRect(startLogoX + 230 - 30, startLogoY + 320 + 93, 64, 32, RGBA_MAKE(0, 255, 0, 220));
			dsDrawDebugRect(startLogoX + 230 + 32, startLogoY + 320 + 93, 64, 32, RGBA_MAKE(0, 255, 0, 220));
			dsDrawDebugRect(startLogoX + 230 + 100, startLogoY + 320 + 93, 64, 32, RGBA_MAKE(0, 255, 0, 220));
			dsDrawDebugRect(startLogoX + startAccountAddX + 10, startLogoY + startAccountAddY + 20, 95, 17, RGBA_MAKE(0, 200, 255, 220));
			dsDrawDebugRect(startLogoX + startAccountAddX + 10, startLogoY + startAccountAddY + 70, 95, 17, RGBA_MAKE(0, 200, 255, 220));
		}

		renderDevice.EndScene();
	}



	if(serverList)
	{
		if (!singlePanel)
		{
			renderDevice.BeginScene();
			dsDrawTexImage(GameLogo[3], startLogoX + startLogoAddX, startLogoY + 256, 256, 256, LogoBlendValue);
			dsDrawTexImage(GameLogo[4], startLogoX + startLogoAddX + 256, startLogoY + 256, 256, 256, LogoBlendValue);

			HoDrawTexImage(GameLogo[5], float(startLogoX + startAccountAddX),
				float(startLogoY + startAccountAddY), 128.f, 28.f, 0, 100.f, 128.f, 28.f, LogoBlendValue);



			bool overServerQuit = pCursorPos.x >= (startLogoX + 230 + 35) &&
				pCursorPos.x < (startLogoX + 230 + 35 + 64) &&
				pCursorPos.y >= (startLogoY + 320 + 93) &&
				pCursorPos.y < (startLogoY + 320 + 93 + 32);
			dsDrawTexImage(ButtonQuitImage[overServerQuit ? 1 : 0], startLogoX + 230 + 35,
				startLogoY + 320 + 93, 64, 32, LogoBlendValue);
			if(dsIsUiDebugEnabled())
				dsDrawDebugRect(startLogoX + 230 + 35, startLogoY + 320 + 93, 64, 32, RGBA_MAKE(0, 255, 0, 220));
			renderDevice.EndScene();
		}



		char buffer[256];
		memset(buffer, 0, sizeof(buffer));
		HDC opHdc = NULL;

		SetBkMode(opHdc, TRANSPARENT);

		HFONT oldFont = NULL;

		if(hFont != NULL)
			oldFont = (HFONT)SelectObject(opHdc, hFont);

		int selectHeight = 0;
		int selectStartPosX;
		int selectStartPosY;

		if(UserServerListInfoCount != 0)
			selectHeight = 90 / UserServerListInfoCount;
		selectStartPosX = 230 + startLogoX;
		selectStartPosY = 290 + startLogoY + (selectHeight - 12) / 2;

		for(int index = 0; index < UserServerListInfoCount; index++)
		{
			sprintf(buffer, "%s", UserServerListInfo[index].szServerName);
			POINT startServerText;

			if(MouseDownServerIndex != index)
			{
				startServerText.x = selectStartPosX + 65 - (strlen(buffer) * 6 / 2);
				startServerText.y = selectStartPosY + index*selectHeight;
			}
			else
			{
				startServerText.x = selectStartPosX + 65 - (strlen(buffer) * 6 / 2);
				startServerText.y = selectStartPosY + index*selectHeight;
			}


			SetTextColor(opHdc, RGB(0, 0, 0));
			dsTextLineOut(opHdc, startServerText.x + 1, startServerText.y + 1, buffer, strlen(buffer));

			if(MouseDownServerIndex == -1)
			{
				if(pCursorPos.x > selectStartPosX && (pCursorPos.y > selectStartPosY + index*selectHeight) &&
					pCursorPos.x < (selectStartPosX + 140) && (pCursorPos.y < (selectStartPosY + index*selectHeight + 12)) &&
					ConnectError == ERROR_NONE && !StartConnectServerFlag)
					SetTextColor(opHdc, RGB(250, 200, 0));
				else
					SetTextColor(opHdc, RGB(190, 190, 190));
			}
			else
			{
				if(MouseDownServerIndex == index)
					SetTextColor(opHdc, RGB(250, 200, 0));
				else
					SetTextColor(opHdc, RGB(190, 190, 190));
			}
			dsTextLineOut(opHdc, startServerText.x, startServerText.y, buffer, strlen(buffer));
		}
		if(oldFont)
			SelectObject(opHdc, oldFont);
	}

	renderDevice.BeginScene();
	DrawFade();




	renderDevice.EndScene();


	const int setBtnX = (Settings::getInstance()->getWidth() - 220) / 2;
	if(GetClick(setBtnX, 10, 220, 23))
	{
		dsDrawTexImage(iSettingsButton[1], setBtnX, 10, 220, 23, 255);

		if(MouseButton[0])
		{
			SettingsUI::getInstance()->open();
		}
	}
	else
		dsDrawTexImage(iSettingsButton[0], setBtnX, 10, 220, 23, 255);
	if(dsIsUiDebugEnabled())
		dsDrawDebugRect(setBtnX, 10, 220, 23, RGBA_MAKE(0, 255, 0, 220));


	char buffer[256];
	memset(buffer, 0, sizeof(buffer));
	HDC opHdc = NULL;

	SetBkMode(opHdc, TRANSPARENT);
	SetTextColor(opHdc, RGB(255, 255, 255));
	if(hFont != NULL)
	{
		HFONT oldFont;
		oldFont = (HFONT)SelectObject(opHdc, hFont);

		if(bCaptureOpening)
		{
			time_t t = time(0);
			struct tm * now = localtime(&t);

			char localtime[128] = { 0 };
			strftime(localtime, sizeof(localtime), "Local time: %d-%m-%Y %X", now);

			dsTextLineOut(opHdc, (Settings::getInstance()->getWidth() / 2) - 90, 20, localtime, strlen(localtime));

			if(GetTickCount() - dwTickCap >= 170)
			{
				dwTickCap = 0;
				bCaptureOpening = false;
			}
		}

		
		// Game Version
		//wsprintf(buffer, "Game Version: %d", Client_Version);
		//dsTextLineOut(opHdc, 8, Settings::getInstance()->getHeight() - 25, buffer, strlen(buffer));

		if(oldFont)
			SelectObject(opHdc, oldFont);
	}

	if(CurrentWorkState == STATE_LOGIN_INPUT && NextWorkState == STATE_LOGIN_INPUT && ScreenBlendValue <= 100)
	{

		if(LoginBlendValue >= 255)
		{
			if(FocusWndFlag == FALSE)
			{
				FocusWndFlag = TRUE;
				hFocusWnd = hTextWnd;
			}

			if(StartConnectServerFlag == FALSE && ConnectError == ERROR_NONE)
			{
				if(pCursorPos.x > (startLogoX + startAccountAddX + 10) &&
					pCursorPos.x < (startLogoX + startAccountAddX + 10 + 95) &&
					pCursorPos.y >(startLogoY + startAccountAddY + 20) &&
					pCursorPos.y < (startLogoY + startAccountAddY + 23 + 14) &&
					MouseButton[0])
				{
					if(LoginInputState == 1)
					{
						LoginInputState = 0;
						SetWindowText(hFocusWnd, UserAccount);
						SendMessage(hTextWnd, EM_SETSEL, lstrlen(UserAccount), lstrlen(UserAccount) + 1);
					}
				}

				if(pCursorPos.x > (startLogoX + startAccountAddX + 10) &&
					pCursorPos.x < (startLogoX + startAccountAddX + 10 + 95) &&
					pCursorPos.y >(startLogoY + startAccountAddY + 70) &&
					pCursorPos.y < (startLogoY + startAccountAddY + 73 + 14) &&
					MouseButton[0])
				{
					if(LoginInputState == 0)
					{
						SetIME_Mode(0);
						LoginInputState = 1;
						SetWindowText(hFocusWnd, UserPassword);
						SendMessage(hTextWnd, EM_SETSEL, lstrlen(UserPassword), lstrlen(UserPassword) + 1);
					}
				}
			}



			if(hFocusWnd && ConnectError == ERROR_NONE && StartConnectServerFlag == FALSE)
			{
				if(LoginInputState == 0)
				{
					GetWindowText(hFocusWnd, UserAccount, sizeof(UserAccount));
					KeyFilter(UserAccount);

				}
				else if(LoginInputState == 1)
				{
					GetWindowText(hFocusWnd, UserPassword, sizeof(UserPassword));
					KeyFilter(UserPassword);
				}
			}

			if(hFocusWnd)
				SendMessage(hFocusWnd, EM_GETSEL, NULL, (LPARAM)&End);

			HDC opHdc = NULL;
			HFONT oldFont = NULL;

			//renderDevice.lpDDSBack->GetDC(&opHdc);

			SetBkMode(opHdc, TRANSPARENT);
			SetTextColor(opHdc, RGB(255, 255, 255));
			if(hFont != NULL)
				oldFont = (HFONT)SelectObject(opHdc, hFont);

			if(hFocusWnd)
			{
				if(CaretCount < 16)
				{
					if(End > DISP_LOGIN_LEN) End = DISP_LOGIN_LEN;

					if(LoginInputState == 0)
						dsTextLineOut(opHdc, startLogoX + startAccountAddX + 12 + End * 6 + 1, startLogoY + startAccountAddY + 20, "|", 1);
					else if(LoginInputState == 1)
						dsTextLineOut(opHdc, startLogoX + startAccountAddX + 12 + End * 6 + 1, startLogoY + startAccountAddY + 70, "|", 1);
				}

				CaretCount++;
				if(CaretCount > 32)
					CaretCount = 0;
			}

			int sp, len;

			sp = 0;
			len = lstrlen(UserAccount);
			if(len > DISP_LOGIN_LEN)
			{
				sp = len - DISP_LOGIN_LEN;
				len -= sp;
			}
			dsTextLineOut(opHdc, startLogoX + startAccountAddX + 13, startLogoY + startAccountAddY + 20, UserAccount + sp, len);
			len = lstrlen(UserPassword);
			if(len > DISP_LOGIN_LEN) len = DISP_LOGIN_LEN;

			for(int count = 0; count < len; count++)
				dsTextLineOut(opHdc, startLogoX + startAccountAddX + 13 + count * 6, startLogoY + startAccountAddY + 73, "*", 1);

			if(oldFont)
				SelectObject(opHdc, oldFont);

			//renderDevice.lpDDSBack->ReleaseDC(opHdc);
		}
	}

	if(StartConnectServerFlag && ConnectError == ERROR_NONE)
		DrawMessage(295 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[0]);

	if(ConnectError == ERROR_CONNECT)
	{
		StartConnectServerFlag = FALSE;
		DrawMessage(295 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[1]);
	}
	else if(ConnectError == ERROR_NO_ACCOUNT)
		DrawMessage(295 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[2]);
	else if(ConnectError == ERROR_NO_PASSWORD)
		DrawMessage(295 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[3]);
	else if(ConnectError == ERROR_NO_BETA_TESTER)
		DrawMessage(205 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[4]);
	else if(ConnectError == ERROR_NO_ACCOUNT_IN)
		DrawMessage(295 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[5]);
	else if(ConnectError == ERROR_NO_VERSION)
		DrawMessage(295 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[6]);
	else if(ConnectError == ERROR_NO_LIMIT)
		DrawMessage(295 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[7]);
	else if(ConnectError == ERROR_NO_SERVER_CONNECT)
		DrawMessage(275 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[8]);
	else if(ConnectError == ERROR_NO_USE_DATE_OVER)
		DrawMessage(295 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[9]);
	else if(ConnectError == ERROR_NO_USE_TIME_OVER)
		DrawMessage(295 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[10]);
	else if(ConnectError == ERROR_DELETE_ACCOUNT_NOTIFY)
		DrawMessage(295 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[11]);
	else if(ConnectError == ERROR_SERVER_TRAFFIC_BUSY)
		DrawMessage(275 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[12]);
	else if(ConnectError == ERROR_SERVER_WAIT_MOMNENT)
		DrawMessage(295 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[13]);
	else if(ConnectError == ERROR_THIRD_CONNECT)
		DrawMessage(285 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[14], 30);
	else if(ConnectError == ERROR_HAN_PASSWORD)
		DrawMessage(285 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[15], 30);
	else if(ConnectError == ERROR_12YEARS)
		DrawMessage(285 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[16], 30);
	else if(ConnectError == ERROR_HOMEAGREE)
		DrawMessage(285 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[17], 30);
	else if(ConnectError == ERROR_UNTIL_LOGINDENIED)
		DrawMessage(295 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[18], 30);
	else if(ConnectError == ERROR_LOGIN_DENIED)
		DrawMessage(295 + m_AddWidth, 300 + m_AddHeight, HoTextLoginMessage[19], 30);

	if(SettingsUI::getInstance()->getStatus())
	{
		dsDrawTexImage(iSettingsBg, (Settings::getInstance()->getWidth() >> 1) - 279, (Settings::getInstance()->getHeight() >> 1) - 218, 559, 438, 255);

		dsDrawTexImage(iSettingsSave, ((Settings::getInstance()->getWidth() >> 1) + 185), ((Settings::getInstance()->getHeight() >> 1) - 218) + 405, 81, 22, 255);

		if(GetClick(((Settings::getInstance()->getWidth() >> 1) + 185), ((Settings::getInstance()->getHeight() >> 1) - 218) + 405, 80, 21))
		{
			dsDrawTexImage(iSettingsSave, ((Settings::getInstance()->getWidth() >> 1) + 185), ((Settings::getInstance()->getHeight() >> 1) - 218) + 405, 81, 22, 255);
			
			Settings::getInstance(this)->save();
			SettingsUI::getInstance()->close();
		}


		
		HDC opHdc2 = NULL;

		SetBkMode(opHdc2, TRANSPARENT);
		SetTextColor(opHdc2, RGB(255, 255, 255));

		dsTextLineOut(opHdc2, ((Settings::getInstance()->getWidth() >> 1) + 129), ((Settings::getInstance()->getHeight() >> 1) - 110) - 42, "www.zeropt.com.br", strlen("www.zeropt.com.br"));
		dsTextLineOut(opHdc2, ((Settings::getInstance()->getWidth() >> 1) - 240), ((Settings::getInstance()->getHeight() >> 1) - 71) + 231, "ZeroPT, by players for players!", strlen("ZeroPT, by players for players!"));


		HDC opHdc = NULL;

		SetBkMode(opHdc, TRANSPARENT);
		SetTextColor(opHdc, RGB(226, 226, 0));


		if(hFont != NULL)
		{
			HFONT oldFont = NULL;
			oldFont = (HFONT)SelectObject(opHdc, hFont);
			dsTextLineOut(opHdc, ((Settings::getInstance()->getWidth() >> 1) + 165), ((Settings::getInstance()->getHeight() >> 1) - 110) - 60, "ZeroPT", strlen("ZeroPT"));			

			HFONT Janela = NULL;
			oldFont = (HFONT)SelectObject(opHdc, hFont);
			dsTextLineOut(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 252), ((Settings::getInstance()->getHeight() >> 1) - 119) - 51, "Window settings", strlen("Window settings"));

			HFONT LembrarID = NULL;
			oldFont = (HFONT)SelectObject(opHdc, hFont);
			dsTextLineOut(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 70), ((Settings::getInstance()->getHeight() >> 1) - 119) - 51, "Remember your ID?", strlen("Remember your ID?"));

			HFONT Resolucao = NULL;
			oldFont = (HFONT)SelectObject(opHdc, hFont);
			dsTextLineOut(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 248), ((Settings::getInstance()->getHeight() >> 1) - 71) - 51, "Resolution", strlen("Resolution"));

			HFONT visao = NULL;
			oldFont = (HFONT)SelectObject(opHdc, hFont);
			dsTextLineOut(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 50), ((Settings::getInstance()->getHeight() >> 1) - 71) - 51, "View distance", strlen("View distance"));

			HFONT inverter = NULL;
			oldFont = (HFONT)SelectObject(opHdc, hFont);
			dsTextLineOut(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 50), ((Settings::getInstance()->getHeight() >> 1) - 80) + 20, "Invert camera", strlen("Invert camera"));

			HFONT bitdeph = NULL;
			oldFont = (HFONT)SelectObject(opHdc, hFont);
			dsTextLineOut(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 248), ((Settings::getInstance()->getHeight() >> 1) - 71) + 53, "Color depth", strlen("Color depth"));

			HFONT clima = NULL;
			oldFont = (HFONT)SelectObject(opHdc, hFont);
			dsTextLineOut(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 50), ((Settings::getInstance()->getHeight() >> 1) - 71) + 62, "Weather effects", strlen("Weather effects"));

			HFONT grafico = NULL;
			oldFont = (HFONT)SelectObject(opHdc, hFont);
			dsTextLineOut(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 248), ((Settings::getInstance()->getHeight() >> 1) - 71) + 113, "Sky quality", strlen("Sky quality"));

			HFONT som = NULL;
			oldFont = (HFONT)SelectObject(opHdc, hFont);
			dsTextLineOut(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 50), ((Settings::getInstance()->getHeight() >> 1) - 71) + 108, "Sound effects", strlen("Sound effects"));

			


			if(oldFont)
				SelectObject(opHdc, oldFont);
		}		

		
		if(Settings::getInstance(true)->getWindowMode())
		{			
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 250) + 81 + 20, "Windowed mode", TRUE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 250) + 81 + 20, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWindowMode(false);
			}
		}
		else
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 250) + 81 + 20, "Windowed mode", FALSE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 250) + 81 + 20, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWindowMode(true);
			}
		}

		if(Settings::getInstance(true)->getRememberID())
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 250) + 81 + 20, "Remember ID", TRUE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 250) + 81 + 20, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setRememberID(false);
			}
		}
		else
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 250) + 81 + 20, "Remember ID", FALSE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 250) + 81 + 20, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setRememberID(true);
			}
		}

		if(Settings::getInstance(true)->getBitDepth() == 32)
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 184 + 35, "32 bits", TRUE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 201 + 35, "16 bits", FALSE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 201 + 35, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setBitDepth(16);
			}
		}
		else
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 184 + 35, "32 bits", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 201 + 35, "16 bits", TRUE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 184 + 35, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setBitDepth(32);
			}
		}

		if(Settings::getInstance(true)->getTextureQuality() == 0)
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 239 + 40, "High quality", TRUE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 256 + 40, "Low quality", FALSE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 256 + 40, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setTextureQuality(3);
			}
		}
		else
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 239 + 40, "High quality", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 256 + 40, "Low quality", TRUE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 239 + 40, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setTextureQuality(0);
			}
		}

		if(!Settings::getInstance(true)->getSight())
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, "Near", TRUE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, "Far", FALSE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setSight(true);
			}
		}
		else
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, "Near", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, "Far", TRUE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setSight(false);
			}
		}

		if(Settings::getInstance(true)->getWidth() == 800)
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, "800x600", TRUE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, "1024x768", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, "1280x960", FALSE);

			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, "1366x768", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, "1600x900", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, "1920x1080", FALSE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(800);
				Settings::getInstance(true)->setHeight(600);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1024);
				Settings::getInstance(true)->setHeight(768);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1280);
				Settings::getInstance(true)->setHeight(960);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 132 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1400);
				Settings::getInstance(true)->setHeight(1050);
			}

			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1366);
				Settings::getInstance(true)->setHeight(768);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1600);
				Settings::getInstance(true)->setHeight(900);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1920);
				Settings::getInstance(true)->setHeight(1080);
			}
		}

		else if(Settings::getInstance(true)->getWidth() == 1024)
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, "800x600", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, "1024x768", TRUE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, "1280x960", FALSE);

			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, "1366x768", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, "1600x900", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, "1920x1080", FALSE);
			
			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(800);
				Settings::getInstance(true)->setHeight(600);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1024);
				Settings::getInstance(true)->setHeight(768);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1280);
				Settings::getInstance(true)->setHeight(960);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 132 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1400);
				Settings::getInstance(true)->setHeight(1050);
			}

			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1366);
				Settings::getInstance(true)->setHeight(768);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1600);
				Settings::getInstance(true)->setHeight(900);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1920);
				Settings::getInstance(true)->setHeight(1080);
			}
		}

		else if(Settings::getInstance(true)->getWidth() == 1280)
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, "800x600", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, "1024x768", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, "1280x960", TRUE);

			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, "1366x768", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, "1600x900", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, "1920x1080", FALSE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(800);
				Settings::getInstance(true)->setHeight(600);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1024);
				Settings::getInstance(true)->setHeight(768);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1280);
				Settings::getInstance(true)->setHeight(960);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 132 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1400);
				Settings::getInstance(true)->setHeight(1050);
			}

			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1366);
				Settings::getInstance(true)->setHeight(768);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1600);
				Settings::getInstance(true)->setHeight(900);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1920);
				Settings::getInstance(true)->setHeight(1080);
			}
		}

		else if(Settings::getInstance(true)->getWidth() == 1366)
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, "800x600", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, "1024x768", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, "1280x960", FALSE);

			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, "1366x768", TRUE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, "1600x900", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, "1920x1080", FALSE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(800);
				Settings::getInstance(true)->setHeight(600);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1024);
				Settings::getInstance(true)->setHeight(768);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1280);
				Settings::getInstance(true)->setHeight(960);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 132 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1400);
				Settings::getInstance(true)->setHeight(1050);
			}

			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1366);
				Settings::getInstance(true)->setHeight(768);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1600);
				Settings::getInstance(true)->setHeight(900);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1920);
				Settings::getInstance(true)->setHeight(1080);
			}
		}

		else if(Settings::getInstance(true)->getWidth() == 1600)
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, "800x600", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, "1024x768", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, "1280x960", FALSE);

			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, "1366x768", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, "1600x900", TRUE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, "1920x1080", FALSE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(800);
				Settings::getInstance(true)->setHeight(600);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1024);
				Settings::getInstance(true)->setHeight(768);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1280);
				Settings::getInstance(true)->setHeight(960);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 132 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1400);
				Settings::getInstance(true)->setHeight(1050);
			}

			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1366);
				Settings::getInstance(true)->setHeight(768);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1600);
				Settings::getInstance(true)->setHeight(900);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1920);
				Settings::getInstance(true)->setHeight(1080);
			}
		}

		else if(Settings::getInstance(true)->getWidth() == 1920)
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, "800x600", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, "1024x768", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, "1280x960", FALSE);

			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, "1366x768", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, "1600x900", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, "1920x1080", TRUE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(800);
				Settings::getInstance(true)->setHeight(600);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1024);
				Settings::getInstance(true)->setHeight(768);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1280);
				Settings::getInstance(true)->setHeight(960);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 132 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1400);
				Settings::getInstance(true)->setHeight(1050);
			}

			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1366);
				Settings::getInstance(true)->setHeight(768);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1600);
				Settings::getInstance(true)->setHeight(900);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1920);
				Settings::getInstance(true)->setHeight(1080);
			}
		}
		else
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, "800x600", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, "1024x768", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, "1280x960", FALSE);

			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, "1366x768", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, "1600x900", FALSE);
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, "1920x1080", FALSE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1024);
				Settings::getInstance(true)->setHeight(768);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1280);
				Settings::getInstance(true)->setHeight(960);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 30, ((Settings::getInstance()->getHeight() >> 1) - 218) + 132 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1400);
				Settings::getInstance(true)->setHeight(1050);
			}

			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 81 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1366);
				Settings::getInstance(true)->setHeight(768);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 98 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1600);
				Settings::getInstance(true)->setHeight(900);
			}
			else if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 120, ((Settings::getInstance()->getHeight() >> 1) - 218) + 115 + 20 + 15, 15, 15) && MouseButton[0])
			{
				Settings::getInstance(true)->setWidth(1920);
				Settings::getInstance(true)->setHeight(1080);
			}
		}

		if(Settings::getInstance(true)->getCamInv())
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 186 + 10 - 20,
				"Invert camera", TRUE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 186 + 10 - 20, 15, 15)
				&& MouseButton[0])
			{
				Settings::getInstance(true)->setCamInv(false);
			}
		}
		else
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 186 + 10 - 20,
				"Invert camera", FALSE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 186 + 10 - 20, 15, 15)
				&& MouseButton[0])
			{
				Settings::getInstance(true)->setCamInv(true);
			}
		}

		if(Settings::getInstance(true)->getWeather())
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 203 + 10 + 15,
				"Weather on", TRUE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 203 + 10 + 15, 15, 15)
				&& MouseButton[0])
			{
				Settings::getInstance(true)->setWheater(false);
			}
		}
		else
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 203 + 10 + 15,
				"Weather off", FALSE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 203 + 10 + 15, 15, 15)
				&& MouseButton[0])
			{
				Settings::getInstance(true)->setWheater(true);
			}
		}

		if(Settings::getInstance(true)->hasSound())
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 203 + 10 + 60,
				"Sound on", TRUE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 203 + 10 + 60, 15, 15)
				&& MouseButton[0])
			{
				Settings::getInstance(true)->setSound(false);
			}
		}
		else
		{
			DrawCheckBox(opHdc, ((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 203 + 10 + 60,
				"Sound off", FALSE);

			if(GetClick(((Settings::getInstance()->getWidth() >> 1) - 279) + 228, ((Settings::getInstance()->getHeight() >> 1) - 218) + 203 + 10 + 60, 15, 15)
				&& MouseButton[0])
			{
				Settings::getInstance(true)->setSound(true);
			}
		}

		clickable = false;

		//Settings::getInstance(true)->save();
	}


	return TRUE;
}




HANDLE	hHoLoginThread = 0;

DWORD WINAPI HoLoginThreadProc(void *pInfo)
{
	HoOpening *lpHoOpening = (HoOpening *)pInfo;

	if(!smWsockDataServer)
	{
		ConnectServer_InfoMain();

		if(smWsockDataServer)
		{
			ServerUserCharacterInfo = NULL;
			DownServerListInfo = NULL;
			ServerLoginError = NULL;
			lpHoOpening->ServerWaitTimeCount = 0;

			if(HoCommandLineFlag)
			{
				memset(UserAccount, 0, sizeof(UserAccount));
				memset(UserPassword, 0, sizeof(UserPassword));

				memcpy(UserAccount, HoCommandInfo.Id, strlen(HoCommandInfo.Id));
				memcpy(UserPassword, HoCommandInfo.Pass, strlen(HoCommandInfo.Pass));
			}

			LoginResult result = requestLogin(UserAccount, UserPassword);

			if(result != LoginResult::OK)
			{
				DisconnectServerFull();
				lpHoOpening->ConnectError = ERROR_NO_VERSION;
				lpHoOpening->StartConnectServerFlag = FALSE;
				GameErrorValue = -1;
			}
		}
		else
		{
			lpHoOpening->ConnectError = ERROR_CONNECT;
			lpHoOpening->StartConnectServerFlag = FALSE;
		}
	}

	hHoLoginThread = 0;

	ExitThread(TRUE);
	return TRUE;
}

int HoOpening::LoginDataServer()
{
	DWORD dwHoLoginThreadId;

	if(!hHoLoginThread)
	{
		hHoLoginThread = CreateThread(NULL, 0, HoLoginThreadProc, this, 0, &dwHoLoginThreadId);

		PlayWav2(13 - 1);
		StartConnectServerFlag = TRUE;
		return TRUE;
	}
	return FALSE;
}

int HoOpening::LoginGameServer(int serverIndex)
{

	PlayWav2(13 - 1);
	DisconnectServer_GameMain();


	if(ConnectServer_GameMain(UserServerListInfo[serverIndex].szServerIp1,
		UserServerListInfo[serverIndex].dwServerPort1,
		UserServerListInfo[serverIndex].szServerIp2,
		UserServerListInfo[serverIndex].dwServerPort2,
		UserServerListInfo[serverIndex].szServerIp3,
		UserServerListInfo[serverIndex].dwServerPort3))
	{
		StartConnectServerFlag = TRUE;
	}
	else
		ConnectError = ERROR_CONNECT;

	return TRUE;
}


int HoOpening::KeyFilter(char *message)
{
	if(message == NULL || hFocusWnd == NULL)
		return FALSE;

	if(strlen(message) >= (ACCOUNT_SIZE - 1) && message[ACCOUNT_SIZE - 2] != '\t')
	{
		message[ACCOUNT_SIZE - 2] = 0;
		SetWindowText(hFocusWnd, 0);
		SetWindowText(hFocusWnd, message);
		SendMessage(hFocusWnd, EM_SETSEL, lstrlen(message) + 1, lstrlen(message) + 1);
	}

	for(int index = 0; index < (int)strlen(message); index++)
	{
		if(message[index] == '\t')
		{
			message[index] = 0;
			SetWindowText(hFocusWnd, 0);

			if(LoginInputState == 0)
			{
				SetIME_Mode(0);
				LoginInputState = 1;
				SetWindowText(hFocusWnd, UserPassword);
				SendMessage(hTextWnd, EM_SETSEL, lstrlen(UserPassword) + 1, lstrlen(UserPassword) + 1);
			}
			else if(LoginInputState == 1)
			{
				LoginInputState = 0;
				SetWindowText(hFocusWnd, UserAccount);
				SendMessage(hTextWnd, EM_SETSEL, lstrlen(UserAccount) + 1, lstrlen(UserAccount) + 1);
			}
		}
		else if(message[index] >= 'a' &&  message[index] <= 'z'
			|| message[index] >= 'A' &&  message[index] <= 'Z'
			|| message[index] >= '0' &&  message[index] <= '9')
		{
			continue;
		}
		else
		{
			message[index] = 0;
			SetWindowText(hFocusWnd, message);
			SendMessage(hTextWnd, EM_SETSEL, lstrlen(message) + 1, lstrlen(message) + 1);
			break;
		}


	}
	return TRUE;
};


int HoOpening::MainFadeIn()
{
	if(FadeNextState == FADE_IN)
	{
		ScreenBlendValue -= 2;
		if(ScreenBlendValue < 0)
			ScreenBlendValue = 0;

		if(ScreenBlendValue <= 0)
		{
			ScreenBlendValue = 0;
			FadeCurrentState = FADE_IN;
			FadeNextState = FADE_IN;
		}
	}
	return TRUE;
}


int HoOpening::MainFadeOut()
{
	if(FadeNextState == FADE_OUT)
	{
		if(ScreenBlendValue < 255)
		{
			OpeningBgmVolume -= 2;
			if(OpeningBgmVolume < 0)
				OpeningBgmVolume = 0;
			ScreenBlendValue += 3;
		}

		if(ScreenBlendValue >= 255)
		{
			ScreenBlendValue = 255;
			LogoBlendValue = 255;
			LoginBlendValue = 255;
			FadeCurrentState = FADE_OUT;
			FadeNextState = FADE_OUT;
		}
	}
	return TRUE;
}


void HoOpening::InitCinemaFadeEffect()
{
	CinemaFadeOutFlag = FALSE;
	CinemaBlendValue = 0;
	CinemaFadeState = STATE_FADE_NONE;
}


void HoOpening::MainCinemaFadeEffect()
{
	if(CinemaFadeState == STATE_FADE_IN)
	{
		CinemaBlendValue += 5;
		if(CinemaBlendValue >= 255)
			CinemaBlendValue = 255;
	}

	if(CinemaFadeState == STATE_FADE_IN && CinemaBlendValue >= 255)
		CinemaFadeState = STATE_FADE_OUT;

	if(CinemaFadeState == STATE_FADE_OUT)
	{
		CinemaBlendValue -= 5;
		if(CinemaBlendValue <= 0)
			CinemaBlendValue = 0;
	}
}



void HoOpening::DrawCinemaFadeEffect()
{
	if(CinemaFadeState != STATE_FADE_NONE)
	{
		if(CinemaBlendValue >= 0 && CinemaBlendValue <= 255)
		{
			renderDevice.BeginScene();
			dsDrawTexImage(WhiteBoxImage, 0, 0, Settings::getInstance()->getWidth(), Settings::getInstance()->getHeight(), CinemaBlendValue);
			renderDevice.EndScene();
		}
	}
}


int HoOpening::FastFade()
{
	if((FadeNextState == FADE_IN && LoginBlendValue < 255) ||
		(FadeNextState == FADE_OUT && LoginBlendValue > 0))
	{

		static bool fastBlendFlag = false;
		for(int index = 0; index < 256; index++)
		{
			if(VRKeyBuff[index] == TRUE)
			{
				fastBlendFlag = true;
				break;
			}
		}

		if(MouseDownFlag == FALSE)
		{
			if(MouseButton[0] && fastBlendFlag == false)
			{
				fastBlendFlag = true;
				MouseDownFlag = TRUE;
			}
		}

		if(fastBlendFlag)
		{
			if(FadeNextState == FADE_IN)
			{
				if((CurrentWorkState == STATE_OPENING &&
					NextWorkState == STATE_OPENING) ||
					(CurrentWorkState == STATE_OPENING && NextWorkState == STATE_LOGIN_INPUT))
				{
					LogoBlendValue = 255;
					ScreenBlendValue = 0;
					FadeCurrentState = FADE_IN;

					if(HoCommandLineFlag == FALSE)
					{
						LoginBlendValue = 255;
						CurrentWorkState = STATE_LOGIN_INPUT;
						NextWorkState = STATE_LOGIN_INPUT;
					}

					if(HoCommandLineFlag)
						NextWorkState = STATE_LOGIN_INPUT;

				}
			}
			else if(FadeNextState == FADE_OUT)
			{

				LogoBlendValue = 0;
				LoginBlendValue = 0;
				ScreenBlendValue = 255;
				OpeningBgmVolume = 0;
				FadeCurrentState = FADE_OUT;

			}
			fastBlendFlag = false;
		}
	}
	return TRUE;
}

int HoOpening::DrawFade()
{
	if(ScreenBlendValue >= 0 && ScreenBlendValue <= 255)
		dsDrawTexImage(BlackBoxImage, 0, 0, Settings::getInstance()->getWidth(), Settings::getInstance()->getHeight(), ScreenBlendValue);

	return TRUE;
}

int HoOpening::MainFade()
{
	if((FadeNextState == FADE_IN) ||
		(FadeNextState == FADE_OUT))
	{
		if(FadeCurrentState != FadeNextState)
		{
			if(FadeNextState == FADE_IN)
				MainFadeIn();
			else
			{
				SetVolumeBGM(OpeningBgmVolume);
				MainFadeOut();
			}
		}
	}
	return TRUE;
}

void HoOpening::SetFade()
{


	if(FadeCurrentState == FADE_OUT)
	{
		FadeNextState = FADE_IN;
		ScreenBlendValue = 254;
		OpeningBgmVolume = 350;
	}
	else
	{
		FadeNextState = FADE_OUT;
		ScreenBlendValue = 1;
	}
}


void HoOpening::Close()
{
	if(Stage)
	{
		delete Stage;
		Stage = NULL;



		lpCurPlayer->pX = lpCurPlayer->pY = lpCurPlayer->pZ = 0;
		smGameStage[0] = NULL;
		smGameStage[1] = NULL;

	}

	if(PatCamera)
	{
		delete PatCamera;
		PatCamera = NULL;
	}

	BackColor_R = 0;
	BackColor_G = 0;
	BackColor_B = 0;

	BackColor_mR = 0;
	BackColor_mG = 0;
	BackColor_mB = 0;

	InitSky();








}






int HoOpening::Main()
{
	if(MouseButton[0] == FALSE)
	{
		MouseDownFlag = FALSE;
	}



	float timeDelta = 1.f / 70.f;
	g_NewParticleMgr.Main(0.0f, timeDelta);

	MainSky();
	m_IsDrawOpening = s_AutoCamera.FrameMain(m_AutoCameraFrameTime);
	if(m_IsDrawOpening > 1 && CinemaFadeOutFlag == FALSE)
	{
		CinemaFadeState = STATE_FADE_IN;
		CinemaFadeOutFlag = TRUE;
	}


	SetCameraCharPos();

	MainAssaEffect();
	MainCinemaFadeEffect();

	if(ConnectError != ERROR_NONE)
	{
		if(ConnectErrorCount >= 160)
		{
			MouseDownServerIndex = -1;
			bool errorEndFlag = false;

			if(MouseButton[0] || MouseDblClick)
				errorEndFlag = true;


			for(int index = 0; index < 256; index++)
			{
				if(VRKeyBuff[index] == TRUE)
				{
					errorEndFlag = true;
					break;
				}
			}

			if(ConnectErrorCount >= 250)
				errorEndFlag = true;

			if(errorEndFlag)
			{
				ConnectError = ERROR_NONE;
				FocusWndFlag = FALSE;
				ConnectErrorCount = 0;
			}


			if(errorEndFlag && HoCommandLineFlag
				&& CurrentWorkState == STATE_LOGIN_INPUT
				&& NextWorkState == STATE_LOGIN_INPUT)
			{

				HoCommandLineFlag = FALSE;
				NextWorkState = STATE_LOGIN_INPUT;
				CurrentWorkState = STATE_OPENING;
				ConnectServerSucessFlag = FALSE;
				DisconnectServerFull();
			}
		}
		ConnectErrorCount++;
	}



	MainFade();


	if(CurrentWorkState == STATE_OPENING && NextWorkState == STATE_OPENING)
	{
		if(CinemaFadeState == STATE_FADE_OUT)
			NextWorkState = STATE_LOGIN_INPUT;


	}


	if(CurrentWorkState == STATE_OPENING && NextWorkState == STATE_LOGIN_INPUT)
	{
		if(FadeNextState == FADE_IN)
		{
			LogoBlendValue += 1;
			if(LogoBlendValue >= 255)
				LogoBlendValue = 255;

			if(LogoBlendValue >= 255)
			{

				if(HoCommandLineFlag)
				{
					CurrentWorkState = STATE_LOGIN_INPUT;
					LoginDataServer();
				}
				else
				{
					LoginBlendValue += 1;
					if(LoginBlendValue >= 255)
					{
						LoginBlendValue = 255;
						CurrentWorkState = STATE_LOGIN_INPUT;
					}
				}
			}
		}
	}









	if(CurrentWorkState == STATE_LOGIN_INPUT
		&& NextWorkState == STATE_LOGIN_INPUT
		&& (LoginBlendValue >= 255)
		&& (ScreenBlendValue <= 0)
		&& StartConnectServerFlag == FALSE
		&& ConnectError == ERROR_NONE)
	{

		if(FocusWndFlag && hFocusWnd == NULL
			&& ConnectServerSucessFlag == FALSE
			&& ConnectError == ERROR_NONE)
		{
			LoginDataServer();
		}

		int downFlag = -1;


		if(MouseDownFlag == FALSE)
		{
			if(MouseButton[0])
			{
				if(OverButton(false))
				{
					MouseDownFlag = TRUE;
					hFocusWnd = NULL;
				}
				else if(!singlePanel && pCursorPos.x >= (startLogoX + 230 + 32) &&
					pCursorPos.y >= (startLogoY + 320 + 93) &&
					pCursorPos.x < (startLogoX + 230 + 32 + 64) &&
					pCursorPos.y < (startLogoY + 320 + 93 + 32))
				{
					MouseDownFlag = TRUE;
					PlayWav2(4 - 1);
					if(HoCommunity == COMMUNITY_TRIGLOW)
						ShellExecute(NULL, NULL, szJoinWebUrl, NULL, NULL, NULL);
					else if(HoCommunity == COMMUNITY_HANGAME)
						ShellExecute(NULL, NULL, "http://www.hangame.naver.com", NULL, NULL, NULL);

					quit = 1;
				}
				else if(OverButton(true))
				{
					MouseDownFlag = TRUE;
					StartQuitFlag = TRUE;
					SetFade();
					PlayWav2(4 - 1);
				}
			}
		}
	}


	if(CurrentWorkState == STATE_SERVER_SELECT
		&& NextWorkState == STATE_SERVER_SELECT)
	{
		int selectHeight = 0;
		int selectStartPosX;
		int selectStartPosY;

		if(UserServerListInfoCount != 0)
			selectHeight = 90 / UserServerListInfoCount;
		selectStartPosX = 230 + startLogoX;
		selectStartPosY = 290 + startLogoY + (selectHeight - 12) / 2;

		for(int index = 0; index < UserServerListInfoCount; index++)
		{
			if(pCursorPos.x > (selectStartPosX) && (pCursorPos.y > selectStartPosY + index*selectHeight) &&
				pCursorPos.x < (selectStartPosX + 140) && (pCursorPos.y < (selectStartPosY + index*selectHeight + 12)) &&
				ConnectError == ERROR_NONE && !StartConnectServerFlag)
			{
				if(MouseButton[0] && MouseDownFlag == FALSE)
				{
					MouseDownFlag = TRUE;
					MouseDownServerIndex = index;
					LoginGameServer(index);
				}
			}
		}
	}

	if(CurrentWorkState == STATE_SERVER_SELECT
		&& NextWorkState == STATE_SERVER_SELECT)
	{
		BOOL flag = FALSE;
		if(ConnectError == ERROR_NONE && !StartConnectServerFlag && StartQuitFlag == FALSE)
		{
			if(MouseDownFlag == FALSE)
			{
				if(MouseButton[0])
				{
					if(singlePanel ? OverButton(true) : (pCursorPos.x >= (startLogoX + 230 + 35) && pCursorPos.x < (startLogoX + 230 + 35 + 64) && pCursorPos.y >= (startLogoY + 320 + 93) && pCursorPos.y < (startLogoY + 320 + 93 + 32)))
					{
						flag = TRUE;
						MouseDownFlag = TRUE;
					}
				}
			}
		}


		if(!smWsockDataServer && GameErrorValue == 0)
		{
			NextWorkState = STATE_LOGIN_INPUT;
			ConnectServerSucessFlag = FALSE;
			DisconnectServerFull();
			ConnectError = ERROR_NO_SERVER_CONNECT;
		}


		if(flag)
		{
			PlayWav2(4 - 1);

			if(!HoCommandLineFlag)
			{
				FocusWndFlag = FALSE;
				NextWorkState = STATE_LOGIN_INPUT;
				CurrentWorkState = STATE_LOGIN_INPUT;
				ConnectServerSucessFlag = FALSE;
				DisconnectServerFull();
			}
			else
			{
				DisconnectServerFull();
				StartQuitFlag = TRUE;
				SetFade();
				ConnectServerSucessFlag = FALSE;
				MouseDownFlag = FALSE;
			}
		}
	}


	if(StartConnectServerFlag)
	{
		if(ConnectError != ERROR_NONE)
		{
			StartConnectServerFlag = FALSE;
			ServerWaitTimeCount = 0;
		}

		if(ServerLoginError)
		{
			if(CurrentWorkState == STATE_LOGIN_INPUT
				&& NextWorkState == STATE_LOGIN_INPUT)
				DisconnectServerFull();

			if(CurrentWorkState == STATE_SERVER_SELECT
				&& NextWorkState == STATE_SERVER_SELECT)
				DisconnectServer_GameMain();

			if(ServerLoginError->WParam == 0)
				ConnectError = ERROR_CONNECT;
			else if(ServerLoginError->WParam == -1)
				ConnectError = ERROR_NO_ACCOUNT;
			else if(ServerLoginError->WParam == -2)
				ConnectError = ERROR_NO_PASSWORD;
			else if(ServerLoginError->WParam == -3)
				ConnectError = ERROR_NO_BETA_TESTER;
			else if(ServerLoginError->WParam == -4)
				ConnectError = ERROR_NO_ACCOUNT_IN;
			else if(ServerLoginError->WParam == -5)
				ConnectError = ERROR_NO_USE_DATE_OVER;
			else if(ServerLoginError->WParam == -6)
				ConnectError = ERROR_NO_USE_TIME_OVER;
			else if(ServerLoginError->WParam == -8)
				ConnectError = ERROR_DELETE_ACCOUNT_NOTIFY;
			else if(ServerLoginError->WParam == -16)
				ConnectError = ERROR_SERVER_TRAFFIC_BUSY;
			else if(ServerLoginError->WParam == -17)
				ConnectError = ERROR_SERVER_WAIT_MOMNENT;
			else if(ServerLoginError->WParam == -18)
				ConnectError = ERROR_THIRD_CONNECT;
			else if(ServerLoginError->WParam == -19)
				ConnectError = ERROR_HAN_PASSWORD;
			else if(ServerLoginError->WParam == -12)
				ConnectError = ERROR_12YEARS;
			else if(ServerLoginError->WParam == -13)
				ConnectError = ERROR_HOMEAGREE;
			else if(ServerLoginError->WParam == -23)
				ConnectError = ERROR_UNTIL_LOGINDENIED;
			else if(ServerLoginError->WParam == -24)
				ConnectError = ERROR_LOGIN_DENIED;



			StartConnectServerFlag = FALSE;
			ServerWaitTimeCount = 0;
			ServerLoginError = NULL;
		}

		ServerWaitTimeCount++;
		if(ServerWaitTimeCount >= 3000)
		{
			ServerWaitTimeCount = 0;
			ConnectError = ERROR_CONNECT;
			StartConnectServerFlag = FALSE;
			ConnectServerSucessFlag = FALSE;
		}


		if(CurrentWorkState == STATE_LOGIN_INPUT &&
			NextWorkState == STATE_LOGIN_INPUT)
		{
			if(ServerUserCharacterInfo
				&& DownServerListInfo
				&& ConnectError == ERROR_NONE
				&& GameErrorValue == 0)
			{

				StartConnectServerFlag = FALSE;
				ConnectServerSucessFlag = TRUE;
				CurrentWorkState = STATE_SERVER_SELECT;
				NextWorkState = STATE_SERVER_SELECT;
				GameErrorValue = -1;
			}
		}


		if(CurrentWorkState == STATE_SERVER_SELECT
			&& NextWorkState == STATE_SERVER_SELECT)
		{

			if(ConnectError == ERROR_NONE && GameErrorValue == 0)
			{
				StartConnectServerFlag = FALSE;
				SetFade();
				NextWorkState = STATE_END;
				GameErrorValue = -1;
			}
		}

		if(GameErrorValue != 0)
		{

			if(GameErrorValue == 1)
			{
				DisconnectServerFull();
				ConnectError = ERROR_NO_VERSION;
				StartConnectServerFlag = FALSE;
				GameErrorValue = -1;
			}


			if(GameErrorValue == 2)
			{
				if(CurrentWorkState == STATE_LOGIN_INPUT
					&&NextWorkState == STATE_LOGIN_INPUT)
					DisconnectServerFull();

				if(CurrentWorkState == STATE_SERVER_SELECT
					&&NextWorkState == STATE_SERVER_SELECT)
					DisconnectServer_GameMain();

				ConnectError = ERROR_NO_LIMIT;
				StartConnectServerFlag = FALSE;
				GameErrorValue = -1;
			}
		}
	}

	if(ConnectServerSucessFlag)
	{
		if(FadeCurrentState == FADE_OUT && FadeNextState == FADE_OUT)
		{
			try
			{
				File file("Settings.ini");

				if(file.readInt("Game", "RememberID"))
				{
					file.write("Game", "LastAccount", UserAccount);
				}
			}
			catch(FileException &e)
			{
				char buffer[100] = { 0 };
				strcpy_s(buffer, sizeof(buffer), e.what());
				Log::getInstance()->output(LOG_GAME, buffer);
			}

			SetWindowText(hTextWnd, NULL);
			SendMessage(hTextWnd, EM_SETLIMITTEXT, 80, 0);

			StopBGM();
			return 2;
		}
	}

	if(StartQuitFlag)
	{
		if(FadeCurrentState == FADE_OUT && FadeNextState == FADE_OUT)
			quit = 1;
	}

	return 1;
}


