
#define _SINBARAM_TEST   

#include "sinLinkHeader.h"
#include "Settings\UI.h"
#include "AntiCheat\AntiCheat.h"



smCHAR_INFO *sinChar;
smCHAR_INFO sinCharDisplay;
int sinbaram_Stop = 0;


AntiCheat * pcAntiCheat = NULL;




void sinInit()
{

	InitSub();
	InitCursor();
	cItem.Init();
	cSkill.Init();
	cInvenTory.Init();
	cCharStatus.Init();
	cInterFace.Init();
	cShop.Init();
	cTrade.Init();
	cMessageBox.Init();
	cSin3D.Init();
	cSinHelp.Init();
	cSinWarpGate.Init();
	g_CreatePetSystem();
	cHelpPet.Init();
	cSinSod2.Init();


	g_PCBang_CreatePetSystem();
	cPCBANGPet.Init();



	chaSiege.init();
	chaQuest.init();
	chaPremiumitem.init();



	void web_DB_start();


	void clanMENU_INIT(int setN);
	clanMENU_INIT(1);




}

DWORD dwSinTime = 0;
void sinMain()
{

	sinMouseMain();
	sinKeyClickMain();



	if(sinGetMouseButton(0) == TRUE)
		sinProc(SINLBUTTONDOWN);
	if(sinGetMouseButton(1) == TRUE)
		sinProc(SINRBUTTONDOWN);

	if(MouseButtonUpEvent == SINLBUTTONUP)
	{
		sinProc(SINLBUTTONUP);
		MouseButtonUpEvent = 0;

	}

	if(MouseButtonUpEvent == SINRBUTTONUP)
	{
		sinProc(SINRBUTTONUP);
		MouseButtonUpEvent = 0;

	}

	sinProc(SINMOUSEMOVE);


	MainSub();
	cItem.Main();
	cInterFace.Main();
	cSkill.Main();
	cInvenTory.Main();
	cCharStatus.Main();
	cShop.Main();
	cTrade.Main();
	cMessageBox.Main();

	cSinHelp.Main();
	cSinWarpGate.Main();
	cHelpPet.Main();
	cSinSod2.Main();


	chaSiege.Main();
	chaQuest.Main();
	chaPremiumitem.Main();


	void ktj_imsi_clanMENU_Main();
	ktj_imsi_clanMENU_Main();

	ShowInterFace();


	cPCBANGPet.Main();




	if(sinbaram_Stop)
	{
		dwSinTime++;
		if(dwSinTime >= 3 * 70) sinbaram_Stop = 0;
	}
	else dwSinTime = 0;

}

void sinDraw()
{

	renderDevice.SetRenderState(D3DRENDERSTATE_ALPHABLENDENABLE, TRUE);
	renderDevice.SetRenderState(D3DRENDERSTATE_DESTBLEND, D3DBLEND_INVSRCALPHA);
	renderDevice.SetRenderState(D3DRENDERSTATE_SRCBLEND, D3DBLEND_SRCALPHA);

	renderDevice.BeginScene();
	DrawSub();
	renderDevice.EndScene();

	dsDrawOffsetArray = dsARRAY_BOTTOM;


	renderDevice.BeginScene();
	cCharStatus.Draw();
	renderDevice.EndScene();
	cCharStatus.DrawCharText();


	dsDrawOffsetArray = dsARRAY_TOP;

	renderDevice.BeginScene();
	chaPremiumitem.DrawUp();
	renderDevice.EndScene();


	dsDrawOffsetArray = dsARRAY_BOTTOM;


	renderDevice.BeginScene();
	cSkill.Draw();
	renderDevice.EndScene();

	dsDrawOffsetArray = dsARRAY_TOP;
	renderDevice.BeginScene();
	cSkill.DrawUp();
	renderDevice.EndScene();


	dsDrawOffsetArray = dsARRAY_BOTTOM;

	renderDevice.BeginScene();
	cInvenTory.Draw();
	renderDevice.EndScene();
	cInvenTory.DrawInvenText();

	dsDrawOffsetArray = dsARRAY_TOP;



	renderDevice.BeginScene();
	cShop.Draw();
	renderDevice.EndScene();
	cShop.DrawShopText();



	renderDevice.BeginScene();
	cTrade.Draw();
	renderDevice.EndScene();
	cTrade.DrawTradeText();


	dsDrawOffsetArray = dsARRAY_BOTTOM;

	renderDevice.BeginScene();
	cInterFace.Draw();
	renderDevice.EndScene();
	cInterFace.DrawInterText();


	renderDevice.BeginScene();
	cItem.Draw();
	renderDevice.EndScene();
	cItem.DrawItemText();


	dsDrawOffsetArray = dsARRAY_TOP;

	renderDevice.BeginScene();
	cSinHelp.Draw();
	renderDevice.EndScene();
	cSinHelp.DrawText();


	renderDevice.BeginScene();
	cSinWarpGate.Draw();
	renderDevice.EndScene();
	cSinWarpGate.DrawText();


	sinDrawInterEffect();


	dsDrawOffsetArray = dsARRAY_TOP;
	void ktj_imsi_clanMENU_Draw();
	ktj_imsi_clanMENU_Draw();






	dsDrawOffsetArray = dsARRAY_BOTTOM;



	sinDrawText();
	cInvenTory.DrawHoverTooltips();
	cCharStatus.DrawHoverTooltips();

	dsDrawOffsetArray = dsARRAY_TOP;

	renderDevice.BeginScene();
	cHelpPet.Draw();
	renderDevice.EndScene();
	cHelpPet.DrawText();



	renderDevice.BeginScene();
	cSinSod2.Draw();
	renderDevice.EndScene();
	cSinSod2.DrawText();


	renderDevice.BeginScene();
	chaSiege.Draw();
	renderDevice.EndScene();
	chaSiege.DrawText();

	if(lpCurPlayer)
	{
		lpCurPlayer->score.draw();
	}

	renderDevice.BeginScene();
	chaQuest.Draw();
	renderDevice.EndScene();


	renderDevice.BeginScene();
	chaPremiumitem.Draw();
	renderDevice.EndScene();
	chaPremiumitem.DrawText();



	renderDevice.BeginScene();
	cMessageBox.Draw();
	renderDevice.EndScene();
	cMessageBox.DrawMessageText();

	dsDrawOffsetArray = dsARRAY_TOP;

	if(renderDevice.IsDevice())
	{
		renderDevice.BeginScene();
		DrawCursor();
		renderDevice.EndScene();
	}	

}


void sinDrawText()
{

	cSkill.DrawSkillText();
	sinTestDrawText();
	EffectTestDrawText();
	EffectTestDrawText2();


}

void sinProc(int Message)
{

	switch(Message)
	{
		case SINLBUTTONDOWN:
		if(sinbaram_Stop)return;
		cInvenTory.CheckMousePotionNumForm();
		cMessageBox.LButtonDown(pCursorPos.x, pCursorPos.y);
		cSinSod2.LButtonDown(pCursorPos.x, pCursorPos.y);
		if(sinMessageBoxShowFlag && !MyShopExpBox && !nName)return;
		cInterFace.LButtonDown(pCursorPos.x, pCursorPos.y);
		cCharStatus.LButtonDown(pCursorPos.x, pCursorPos.y);
		cInvenTory.LButtonDown(pCursorPos.x, pCursorPos.y);
		cSkill.LButtonDown(pCursorPos.x, pCursorPos.y);
		cTrade.LButtonDown(pCursorPos.x, pCursorPos.y);
		cItem.LButtonDown(pCursorPos.x, pCursorPos.y);
		cShop.LButtonDown(pCursorPos.x, pCursorPos.y);
		cSin3D.LButtonDown(pCursorPos.x, pCursorPos.y);
		cSinHelp.LButtonDown(pCursorPos.x, pCursorPos.y);
		cSinWarpGate.LButtonDown(pCursorPos.x, pCursorPos.y);
		cHelpPet.LButtonDown(pCursorPos.x, pCursorPos.y);
		cInvenTory.ReFormMousePotionNum();


		chaSiege.LButtonDown(pCursorPos.x, pCursorPos.y);
		chaQuest.LButtonDown(pCursorPos.x, pCursorPos.y);
		chaPremiumitem.LButtonDown(pCursorPos.x, pCursorPos.y);
		break;
		case SINLBUTTONUP:
		if(sinbaram_Stop)return;
		cMessageBox.LButtonUp(pCursorPos.x, pCursorPos.y);
		if(sinMessageBoxShowFlag)return;
		cInterFace.LButtonUp(pCursorPos.x, pCursorPos.y);
		cCharStatus.LButtonUp(pCursorPos.x, pCursorPos.y);
		cInvenTory.LButtonUp(pCursorPos.x, pCursorPos.y);
		cShop.LButtonUp(pCursorPos.x, pCursorPos.y);
		cSkill.LButtonUp(pCursorPos.x, pCursorPos.y);
		cTrade.LButtonUp(pCursorPos.x, pCursorPos.y);
		cSin3D.LButtonUp(pCursorPos.x, pCursorPos.y);
		cSinHelp.LButtonUp(pCursorPos.x, pCursorPos.y);
		cSinWarpGate.LButtonUp(pCursorPos.x, pCursorPos.y);
		cHelpPet.LButtonUp(pCursorPos.x, pCursorPos.y);
		cSinSod2.LButtonUp(pCursorPos.x, pCursorPos.y);

		chaSiege.LButtonUp(pCursorPos.x, pCursorPos.y);
		break;

		case SINRBUTTONDOWN:
		if(MyShopSendButton)return;
		if(sinbaram_Stop)return;
		cMessageBox.RButtonDown(pCursorPos.x, pCursorPos.y);
		if(sinMessageBoxShowFlag)return;
		cInterFace.RButtonDown(pCursorPos.x, pCursorPos.y);
		cCharStatus.RButtonDown(pCursorPos.x, pCursorPos.y);
		cShop.RButtonDown(pCursorPos.x, pCursorPos.y);
		cInvenTory.RButtonDown(pCursorPos.x, pCursorPos.y);
		cSkill.RButtonDown(pCursorPos.x, pCursorPos.y);
		cTrade.RButtonDown(pCursorPos.x, pCursorPos.y);
		cItem.RButtonDown(pCursorPos.x, pCursorPos.y);
		cSin3D.RButtonDown(pCursorPos.x, pCursorPos.y);
		cSinHelp.RButtonDown(pCursorPos.x, pCursorPos.y);
		cSinWarpGate.RButtonDown(pCursorPos.x, pCursorPos.y);
		cHelpPet.RButtonDown(pCursorPos.x, pCursorPos.y);
		cSinSod2.RButtonDown(pCursorPos.x, pCursorPos.y);

		break;

		case SINRBUTTONUP:
		if(sinbaram_Stop)return;
		cMessageBox.RButtonUp(pCursorPos.x, pCursorPos.y);
		if(sinMessageBoxShowFlag)return;
		cInterFace.RButtonUp(pCursorPos.x, pCursorPos.y);
		cCharStatus.RButtonUp(pCursorPos.x, pCursorPos.y);
		cInvenTory.RButtonUp(pCursorPos.x, pCursorPos.y);
		cShop.RButtonUp(pCursorPos.x, pCursorPos.y);
		cSkill.RButtonUp(pCursorPos.x, pCursorPos.y);
		cTrade.RButtonUp(pCursorPos.x, pCursorPos.y);
		cMessageBox.RButtonUp(pCursorPos.x, pCursorPos.y);
		cSin3D.RButtonUp(pCursorPos.x, pCursorPos.y);
		cSinHelp.RButtonUp(pCursorPos.x, pCursorPos.y);
		cSinWarpGate.RButtonUp(pCursorPos.x, pCursorPos.y);
		cHelpPet.RButtonUp(pCursorPos.x, pCursorPos.y);
		cSinSod2.RButtonUp(pCursorPos.x, pCursorPos.y);
		break;

		case SINMOUSEMOVE:

		break;

		case SINKEYDOWN:
		if(sinbaram_Stop)return;
		cMessageBox.KeyDown();
		if(sinMessageBoxShowFlag)return;

		cInterFace.KeyDown();
		cCharStatus.KeyDown();
		cInvenTory.KeyDown();
		cShop.KeyDown();
		cSkill.KeyDown();
		cTrade.KeyDown();
		cSin3D.KeyDown();
		cSinHelp.KeyDown();
		cSinWarpGate.KeyDown();
		cHelpPet.KeyDown();
		cSinSod2.KeyDown();
		chaSiege.KeyDown();




		if(sinGetKeyClick('X'))
		{
			cHelpPet.PetMessage("*System", 3);
			if(!ExitButtonClick)ExitButtonClick = 1;
			else ExitButtonClick = 0;
			cInterFace.CheckAllBox(SIN_SYSTEM);
		}
		if(sinGetKeyClick('R'))
		{
			cHelpPet.PetMessage("*RunAndWalk", 3);
			if(cInterFace.sInterFlags.RunFlag)cInterFace.sInterFlags.RunFlag = 0;
			else cInterFace.sInterFlags.RunFlag = 1;
		}
		if(sinGetKeyClick(VK_TAB))
		{
			cHelpPet.PetMessage("*Mini_Map", 3);
			if(cInterFace.sInterFlags.MapOnFlag)cInterFace.sInterFlags.MapOnFlag = 0;
			else cInterFace.sInterFlags.MapOnFlag = 1;
		}
		if(sinGetKeyClick('Z'))
		{
			cInterFace.sInterFlags.CameraAutoFlag++;
			if(cInterFace.sInterFlags.CameraAutoFlag > 2)cInterFace.sInterFlags.CameraAutoFlag = 0;

		}
		if(sinGetKeyClick('D'))
		{
			cHelpPet.PetMessage("*Party", 3);
			ShowParty();
		}
		if(sinGetKeyClick('Q'))
		{
			cHelpPet.PetMessage("*Quest", 3);
			ShowQuest();
		}

		if(sinGetKeyClick(VK_SPACE))
		{
			cMessageBox.CloseMessage();
			if(!cCraftItem.OpenFlag && !cAging.OpenFlag && !SmeltingItem.OpenFlag && !ManufactureItem.m_OpenFlag || !cMixtureReset.OpenFlag)
				cInterFace.CheckAllBox(SIN_ALL_CLOSE);

		}
		if(smConfig.getSecurity() >= AccountTypes::SEC_MODERATOR)
		{
			if(sinGetKeyClick('T') && sinGetKeyClick(VK_CONTROL))
			{
				if(sinTestFlag)sinTestFlag = 0;
				else sinTestFlag = 1;
			}

			if(sinGetKeyClick('F') && sinGetKeyClick(VK_CONTROL))
			{
				if(cShop.OpenFlag == SIN_CLOSE)cShop.OpenFlag = SIN_OPEN;
				else cShop.OpenFlag = SIN_CLOSE;

			}
			if(sinGetKeyClick('G') && sinGetKeyClick(VK_CONTROL))
			{
				if(cCraftItem.OpenFlag == SIN_CLOSE)cCraftItem.OpenFlag = SIN_OPEN;
				else cCraftItem.OpenFlag = SIN_CLOSE;
			}
			if(sinGetKeyClick('H') && sinGetKeyClick(VK_CONTROL))
			{
				if(cCraftItem.ForceFlag == SIN_CLOSE)cCraftItem.ForceFlag = SIN_OPEN;
				else cCraftItem.ForceFlag = SIN_CLOSE;
			}









		}
	#ifdef _SINBARAM_TEST
		sinTestKey();
	#endif


		break;

	}

}


void sinClose()
{

	void clanMENU_close();
	clanMENU_close();


	CloseSub();
	cInvenTory.Close();
	cCharStatus.Close();
	cInterFace.Close();
	cItem.Close();
	cSkill.Close();
	cShop.Close();
	cTrade.Close();
	cMessageBox.Close();
	cSin3D.Close();
	cSinHelp.Close();
	cSinWarpGate.Close();
	cHelpPet.Close();
	cSinSod2.Close();

	cPCBANGPet.Close();

	extern void ResetBeginnerGuideSession();
	ResetBeginnerGuideSession();
}

