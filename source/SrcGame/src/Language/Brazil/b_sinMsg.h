

#include "sinLinkHeader.h"

sMESSAGEBOX	sMessageBox[100] = {
	{"Not enough space."},
	{"Weight limit exceeded."},
	{"You cannot use this item."},
	{"Not enough gold."},
	{"This item cannot be mixed."},
	{"Item limit reached."},
	{"Trade canceled."},
	{"Potions cannot be stored."},
	{"Item mixing failed."},
	{"Thank you for your donation."},
	{"Warehouse full."},
	{"This item cannot be aged."},
	{"Trade changed. Check the offer."},
	{"Gold limit exceeded."},
	{"Aging failed."},
	{"Stats reset."},
	{"Item image unavailable."},
	{"You can only reset once."},
	{"Clan members only."},
	{"Clan members only."},
	{"Level too low."},
	{"Aging level dropped by 1."},
	{"Aging level dropped by 2."},
	{"Aging level increased by 1."},
	{"Aging level increased by 2."},
	{"Item attack speed reduced."},
	{"Mature the quest item."},
	{"HP +15"},
	{"Puzzle complete."},
	{"Puzzle incomplete."},
	{"No items for sale."},
	{"Item already sold."},
	{"Private shop closed."},
	{"Seller not found."},
	{"Invalid item quantity."},
	{"Male characters cannot use this."},
	{"Female characters cannot use this."},
	{"Female characters cannot pick this up."},
	{"Male characters cannot pick this up."},
	{"Item price changed."},
	{"No clan reward."},
	{"Level requirement not met."},
	{"Force Orb already in use."},
	{"Attack power test in progress."},
	{"Force Orb fully matured."},
	{"+5 stat points"},
	{"+1 skill point"},
	{"+1 skill point, +5 stat points"},
	{"+2 skill points, +5 stat points"},
	{"Death penalty reduced by 1%."},
	{"Vitality +40" },
	{"Quest already in progress." },
	{"Gain 7 points per level after 80." },
	{"Gain 10 points per level after 90." },
	{"Stats reset." },
	{"Quest time expired." },
	{"Too many mercenaries."},
	{"Skill already in use."},
	{"Cannot teleport. Contact a GM."},
	{"This item cannot be sold."},
	{"Insufficient tax revenue."},
	{"Survey already completed."},
	{"Thank you for your feedback."},
	{"Item level mismatch."},
	{"Item reconstructed."},
	{"You defeated Fury."},
	{"You lost to Fury."},
	{" received as a reward."},
	{"Allied items cannot be combined."},
	{"Try again later."},
	{"Cannot cancel while using sheltoms."},
	{"Cannot equip while using sheltoms."},
	{"Duplicate potion type."},
};


sMESSAGEBOX2 sMessageBox2[20] = {
	{"How many items","do you want to buy?"},
	{"How many items","do you want to sell?"},
	{"How many items","do you want to drop?"},
	{"How much gold","do you want to drop?"},
	{"",""},
	{"How much gold","do you want to trade?"},
	{"How much gold","do you want to transfer?"},
	{"How much gold","do you want to withdraw?"},
	{"How many stars","do you want to buy?"},
	{"How much gold","do you want to donate?"},
	{"Set a price","for this item?"},
	{"How many items","do you want to buy?"},
	{"How much gold","do you want to withdraw?"},
	{"Buy this","item?"},
	{"Buy this","item?"},
	{"How much gold","do you want to invest?"},
	{"How many mercenaries","do you want to hire?"}

};


sMESSAGEBOX3 sMessageBox3[MESSAGE3_MAX] = {
	{"Learn this","skill?"},
	{"Complete the", "class quest?"},
	{"Accept this", "quest?"},
	{"Reset your","skill points?"},
	{"Event","cost:"},
	{"Reset your","stats?"},
	{"Accept this", "quest?"},
	{"Accept this", "item?"},
	{"Name the", "Union Core?"},
	{"Accept this", "item?"},
	{"Travel to the", "marked location?"},
	{"","Enter a number."},
	{"Buy these","stars?"},
	{"Sell this", "item?"},
	{"Accept this", "quest?"},
	{"Confirm this", "donation?"},
	{"Private shop", "fffffffffff"},
	{"Trade these", "items?"},
	{"Buy this", "item?"},
	{"Remove this", "listing?"},
	{"Trade this", "item?"},
	{"Trade this", "item?"},
	{"Accept this", "quest?"},
	{"Accept this", "quest?"},
	{"Accept this", "quest?"},
	{"Accept this", "quest?"},
	{"Accept this", "quest?"},
	{"Accept this", "quest?"},
	{"Accept this", "quest?"},
	{"Where do you", "want to go?"},
	{"Accept this", "quest?"},
	{"Accept this", "quest?"},
	{"Accept this", "quest?"},
	{"Accept this", "class quest?"},
	{"Trade this", "item?"},
	{"Choose a", "destination?"},
	{"Buy a","Crystal Tower?"},
	{"Accept this", "quest?"},
	{"Accept this", "quest?"},
	{"Accept this", "quest?"},
	{"Accept this", "quest?"},
	{"Accept this", "quest?"},
	{"Accept this", "quest?"},
	{"Accept this", "quest?"},
	{"Use this", "item?"},
	{"Accept this", "quest?"},
	{"Receive this", "item?"},
	{"Go to the","battlefield?"},
	{"Teleport", "now?"},
};


char *SkillMaster[4] = {
	"Learn a skill",
	"Change class",
	"Exit game"

};
char *SkillMaster2[4] = {
	"",
	"",
	""

};

char *ReStartMsg[4] = {
	"Restart in the field",
	"Restart in town",
	"Exit game",
	"Not enough EXP"

};
char *ReStartMsg2[4] = {
	"Lose 1% of gold and EXP",
	"",
	"",
	" to restart in the field.",

};

char *SkillUseInfoText[10]= { "Skill training","Select a skill","to learn or improve it.",
				"Not enough","skill points." };
char *sinMsgSkillPoint = "Skill points: %d";
char *sinMsgEliteSkillPoint = "Elite skill points: %d" ;
char *sinStateName[5]={"H P : %d/%d  ","M P : %d/%d  ","R E S : %d/%d  ","E X P : %d/%d  ","E X P : %dM/%dM  "};


char *TownName[3] = {"Return to Ricarten\r","Return to Navisko\r","Return to Pillai\r"};

char *sinAbilityName[50] = {
	"Attack power: \r",
	"Weapon speed: \r",
	"Range: \r",
	"Critical chance: \r",
	"Defense: \r",
	"Attack rating: \r",
	"Absorption: \r",
	"Block: \r",
	"Speed: \r",
	"Durability: \r",
	"MP recovery: \r",
	"HP recovery: \r",
	"Stamina recovery: \r",
	"Organic resist: \r",
	"Nature resist: \r",
	"Fire resist: \r",
	"Ice resist: \r",
	"Lightning resist: \r",
	"Poison resist: \r",
	"Water resist: \r",
	"Wind resist: \r",
	"HP regen: \r",
	"MP regen: \r",
	"Stamina regen: \r",
	"Extra HP: \r",
	"Extra MP: \r",
	"Extra stamina: \r",
	"Potion capacity: \r",
	"Required level: \r",
	"Required strength: \r",
	"Required spirit: \r",
	"Required talent: \r",
	"Required agility: \r",
	"Required health: \r" };


char *sinSpecialName[50] = { "Spec. attack speed: \r", "Extra critical: \r", "Extra defense: \r", "Extra absorption: \r",
"Extra block: \r", "Magic mastery: \r", "Extra speed: \r", "Extra organic resist: \r", "Extra nature resist: \r",
"Extra fire resist: \r", "Extra ice resist: \r", "Extra lightning resist: \r", "Extra poison resist: \r", "Extra water resist: \r", "Extra wind resist: \r",
"Extra attack power: \r", "Extra attack rating: \r", "Extra range: \r", "Organic attack: \r", "Nature attack: \r", "Fire attack: \r", "Ice attack: \r",
"Lightning attack: \r", "Poison attack: \r", "Water attack: \r", "Wind attack: \r", "Max HP bonus: \r", "Max MP bonus: \r",
"HP regen: \r", "MP regen: \r", "Stamina regen: \r", "Sell price: \r", "Price: \r" };


char *SpecialName3 = "%s +\r";
char *MixResultTitle = "Mixing result";
char *NowLevelText = "Current level\r";
char *NextLevelText = "Next level\r";

char *NormalAttckName ="Basic Attack";
char *RequirLevel = "%s (Lv. %d)\r";
char *UseItemGroupName = "(Compatible items)\r";

char *PoisonName = "Poison resist:\r";
char *FireName = "Fire element:\r";
char *AttackAreaName = "Area:\r";
char *Attack_RateName = "Attack rating:\r";
char *Max_DamageIncre = "Max damage bonus:\r";
char *DamageAddName = "Damage bonus:\r";
char *Attack_SpeedAdd = "Attack speed bonus:\r";
char *IncreBlock = "Block bonus:\r";
char *CountinueTime = "Duration:\r";
char *UseManaName = "MP cost:\r";
char *DamageName = "Attack power:\r";
char *ShootingRangeName = "Range:\r";
char *IncreAsorb = "Absorption bonus:\r";
char *SecName = "sec.";
char *PlusDamageName = "Extra damage:\r";
char *HitNumName = "Hits:\r";
char *DecreLifeName = "HP loss:\r";
char *Attck_RateAdd = "Attack rating bonus:\r";
char *Add_CriticalName = "Critical bonus:\r";
char *Push_AreaName = "Push distance:\r";
char *FireAttackDamageAdd ="Fire attack:\r";
char *IceName = "Ice element:\r";
char *IceAttackDamageAdd = "Ice attack:\r";
char *StuneRate = "Stun chance:\r";
char *DefenseRateIncre = "Defense bonus:\r";
char *WeaponSizeName ="Weapon size:\r";
char *HwakRotationNum = "Rotations:\r";
char *WeaponSpeedAddName  = "Attack speed bonus:\r";
char *IncreAttack_RateName = "Attack rating bonus:\r";
char *ShootingNumName = "Shots:\r";
char *SeriesShootingCount = "Arrows per volley:\r";
char *UseStaminaName = "Stamina cost:\r";
char *MasterSkillMoneyName = "Skill cost:\r";

char *ItemAgingResult;		

char *sinGold ="%d gold";
char *sinGiveItem5 = "Reward\r";
char *sinCopyItem5 = "Duplicate item\r";
char *sinNum7 = "RND";
char *sinSkillPointName = "Skill point";
char *sinG_Pike_Time3 = "Effect duration:\r";
char *sinItemLimitTimeOverMsg = "Time's up!\r";
char *sinDeadSongPyeunEat = "Yuck! This tastes awful!";
char *SmeltingResultTitle = "Smelting result";
char *ManufactureResultTitle = "Crafting result";
char *ManufacturingTitle = "Random";


char *sinMaxDamageAdd = "Max damage bonus\r";
char *sinDamagePiercing = "(Piercing attack)\r";
char *sinAddStamina = "Extra stamina:\r";
char *sinAddLife = "HP regeneration:\r";

char *sinDamageUndead50 = "+50% damage vs. undead:\r";
char *sinNumCount2 = "Count:\r";
char *sinNumCount3 = "Quantity\r";
char *sinDecreDamage = "Damage penalty:\r";
char *sinConvert4 = "Conversion rate:\r";
char *sinIncreElement = "Elemental resist bonus:\r";
char *sinPartyIncreElement = "Party elemental resist +50%\r";
char *sinFireBallDamage2 = "(100% damage to target)\r";
char *sinFireBallDamage3 = "(1/3 damage within 60)\r";
char *sinAddDamage7 = "Extra damage:\r";
char *PlusDamageWeapon = "weapon";
char *SparkDamage = "Damage per spark:\r";
char *SparkNum7 = "Max sparks:\r";
char *StunRage = "Stun range:\r";
char *RecvPotion7 = "Potion";


char *PartyArea7 ="Party range:\r";
char *Area17 ="Area:\r";
char *AddAttack_Rate9 ="Attack rating:\r";
char *PiercingRange ="Piercing range:\r";
char *IncreDefense = "Defense bonus:\r";
char *AddShootingRange = "Range bonus:\r";
char *LifeAbsorb = "HP drain:\r";
char *FireDamage = "Fire damage:\r";
char *IceDamage = "Ice damage:\r";
char *LightningDamage = "Lightning damage:\r";
char *AddManaRegen = "MP regen bonus:\r";
char *LightNum = "Lightning bolts:\r";
char *ReturnDamage = "Reflected damage:\r";
char *Area18 = "Range:\r";
char *IncreMana5 = "MP bonus:\r";
char *Area19 = "Range:\r";
char *HelpTitle8 = " H E L P ";
char *QuestTitle8 = " C H A L L E N G E ";
char *ResearchTitle8 = "S E A R C H";
char *TeleportTitle8 = "TELEPORT";

char *IncreWeaponAttack_RateName = "Attack rating bonus:\r";
char *AddMaxDamage = "Max damage bonus:\r";
char *LinkCoreName = "Warp to a clan member\r";
char *DesLinkCore = "Name:";
char *Itemul = "item";
char *ItemRecvOk = "Accept this item?";
char *Money5 = "gold";
char *Exp5 = "EXP.";
char *WingItemName[] = {"Metal Wing","Silver Wing","Gold Wing","Diamond Wing", "Chaos Wing", "Extreme Wing"};
char *WarpGateName[] = {"Warp Gate","Ricarten","Pillai","Land of Dusk","Bamboo Forest","Ruinen Village","Navisko Town","Forbidden Land", "Eura Village", "Lost Island"};
char *sinWarningName5 = "N O T I C E";
char *ClanCristalName = "Clan members only\r";
char *NowMyShopSell = "For sale\r";
char *SecretNumName = "Authentication number";
char *MyShopExpDoc7 = "Shop details";
char *NotAgingItem2 = "Cannot apply aging";
char *ExpPercent2 = "EXP : %d.%d%s";
char *ExpPercent3 = "EXP : %d.0%d%s";
char *Mutant7   =   "Mutant";
char *Mechanic7 = "Mechanical";
char *Demon7    = "Demon";
char *Nomal7    = "Normal";
char *Undead7    = "Undead";
char *MonsterAddDamage2 = "extra damage)\r";
char *MonsterAddDamageFire = "extra fire damage)\r";
char *HaWarpGateName[] = {"Bless Castle",};
char *FallGameName = "Twisted Forest";
char *EndlessGameName = "Endless Tower";
char *LookHelp = ">>more...";


char *HoldStarNumDoc = "Your star count";
char *StarItemBuy7   = "Buy stars";
char *ChangeMoney7   = "(Price per star: 100000)";




char *LightningDamage2 = "Lightning damage:\r";
char *SheildDefense = "Defense bonus:\r";

char *DemonDamage4  = "Bonus vs. demons:\r";
char *PoisonDamage3  = "Poison damage bonus:\r";
char *PikeNum4       = "Pikes:\r";
char *poisoningTime  = "Poison duration:\r";
char *PlusCriticalName = "Critical bonus:\r";
char *SpiritFalconDamage2 = "Extra damage:\r";
char *LifeGegenPlus = "HP bonus:\r";
char *PlusDamage4 = "Damage bonus:\r";
char *PiercingPercent = "Piercing chance:\r";
char *DamageToLife = "Damage converted:\r";
char *MyMonster7 = "Control:\r";
char *LifeIncre4 = "HP bonus:\r";
char *UndeadDamage3 = "Bonus vs. undead:\r";

char *AttackNum3     = "Attacks:\r";
char *AttackRateMinus = "Attack rating penalty:\r";
char *MaxDamagePlus2 = "Max damage bonus:\r";
char *LightningAddDamage3 = "Lightning bonus:\r";
char *ReLifePercent4    = "HP recovery:\r";
char *GetExp3    = "EXP gained:\r";
char *ResurrectionChar4    = "Revival chance";
char *ExtinctionPercent2    = "Extinction %:\r";
char *ExtinctionAmount2    = "Extinction rate:\r";
char *IncreLifePercent2   = "HP bonus %:\r";

char *ReduceDamage3 = "Damage reduction:\r";
char *IncreMagicDamage = "Magic damage bonus:\r";
char *AttackDelay3   = "Attack delay:\r";

char *FireDamage2 = "Fire damage:\r";
char *IceDamage2 = "Ice damage:\r";
char *AddDefense8 = "Defense bonus:\r";
char *SkillDamage5 = "Skill damage:\r";

char *FireDamage3 = "Fire damage:\r";
char *AddSpeed7 = "Speed bonus:\r";
char *AfterDamage7 = "Follow-up damage:\r";
char *MonsterSight7 = "Enemy sight:\r";



char *LinghtingAddDamage4="Lightning bonus:\r";
char *MaxBoltNum4="Max bolts:\r";
char *AddAbsorb4="Absorption bonus:\r";
char *IncreArea4="Range bonus:\r";
char *IncreAttack4="Attack power bonus:\r";
char *GolemLife4="Golem HP:\r";


char *SubAbsorb4="Absorption penalty:\r";
char *AreaDamage4="Attack range:\r";
char *MaxAttackNum4="Max hits:\r";
char *LifeUp4="HP bonus:\r";

char *CriticalAddDamage4="Critical bonus:\r";
char *MonstervsSubCritical4="Enemy critical penalty:\r";
char *ChargingAddPercentDamage4="Charge damage bonus:\r";

char *IncreEvasionPercent4="Evasion bonus:\r";
char *AddShadowNum4="Shadows:\r";

char *WolverinLife4="HP:\r";
char *WolverinRate4="Accuracy:\r";
char *WolverinDefense4="Defense:\r";
char *AddEvasion4="Evasion bonus:\r";
char *AddDamage4="Damage bonus:\r";
char *FalconAddDamage4="Falcon damage bonus:\r";


char *IncreAttackAbsorb4="Absorption bonus:\r";

char *RectAngleArea4="Attack area:\r";

char *MonsterSubSpeed4="Attack speed penalty:\r";


char *AddLifeRegen4="HP regen bonus:\r";
char *AddManaRegen4="MP regen bonus:\r";
char *MagicArea4="Spell range:\r";
char *ChainNum4="Targets:\r";
char *ChainRange4="Chain range:\r";
char *UndeadDamageAbsorb4="Absorb vs. undead:\r";
char *UserBlockPercent4="Block bonus:\r";

char *SecondIncreMana4="MP per second:\r";
char *FireDamage4="Fire damage:\r";
char *DecreSpeed4="Speed reduction:\r";
char *DecreAttack4="Attack reduction:\r";
char *AddPercentDamage4="Damage bonus:\r";
char *Move_SpeedAdd = "Movement speed bonus:\r";
char *AddLifeRegen5 = "HP regen bonus:\r";
char *AddStmRegen5 = "Stamina regen bonus:\r";

char *ChainDamage3    = "Spark damage)\r";
char *BrandishDamage3 = "Brandish damage";
char *PhysicalAbsorb3 = "Physical absorption";
char *SparkDamage3    = "Spark damage";
char *GrandSmash3 = "Grand Smash";
char *BrutalSwingCritical3   = "Brutal Swing critical";
char *Attck_RateAdd5 = "Attack rating bonus:\r";
char *Triumph4="Triumph";
char *Use4="You ";
char *DivineShield4="Divine Shield block";


char *QuestMonsterName[] = {"Bargon","Skeleton Warrior","Head Cutter","Armored Beetle","Skeleton Ranger","Titan",
                         "Forgotten Land monsters","Oasis monsters","Ancient Prison 1F monsters"};



char *VampOption[10] ={"Aging bonus (%): \r","Vampire: \r","Reflected damage:\r","HP loss: \r","Luck: \r"};


char *Quest3ItemName[]={"Demon Hunter","Ancient Revenge","Mist","Devil Scythe","Anaconda","Platinum Sword","Ghost"};

char *Quset3ItemDoc15 = "The quest items";
char *Quset3ItemDoc16 = " are gone.";

char *SparkDamage10 = "Spark damage:\r";

char *RequirLevel3 = "(Required level: %d)\r";

char *RecvItemTT = "Item received";
char *PuzzleEvent5 = "Complete card";
char *BabelHorn = "Babel's Horn";
char *NineTailFoxItem = "Nine-Tail Amulet";
char *ChristMas = "Chiny Powder";		
char *MyShopItemSell5 = "Price: \r";
char *CristalItem     ="7 crystals";


char *sinDeadCandyEat = "Yuck! That tastes terrible!";

char *PotionCntDoc2 = "Potions";
char *ItemPrice7 = "Item price";

char *BuyMyShopItem7 = "%s bought %d x %s for %d gold.";
char *BuyMyShopItem8 = "%s bought %d x %s for %d gold.";
char *ItemName87 = "item";

char *sinEvent87 = "Collector's Challenge";
char *sinAddDamageItem = "Extra attack power: \r";
char *sinContinueTimeItem = "Duration: \r";
char *BuyPotionMoney = "Gold:";
char *BuyPotionKind = "Quantity:";
char *SheltomName2[] = {"Lucidy","Sereno","Fadeo","Sparky","Raident","Transparo","Murky","Devine","Celesto", "Mirage", "Inferna", "Enigma"};

char *AddPercentDamage3= "Extra attack power %: \r";

char *sinLuckyBox = "Lucky Bag";
char *SodMessage_Etc[]= {
			"Bellatra pays the tax to the ruling clan.",
			"Only the clan leader can collect it.",
			"Current tax: %d%s.",
			};

char *SodMessage_Clan[] = {
			"Total income: ",
			"Bellatra paid out yesterday.",
			};

char *SodMessage_Master[] = {
			"Total prize:",
			"Bellatra paid out yesterday.",
			"Collect the prize?",
			};

char *OtherClanMaster[] = {
			"Your clan still has unclaimed gold.",
			"Enter the amount to collect.",
			};

char *SiegeMessage_Taxrates[] = {
	"Tax changed to %d%s.",
	"Total tax collected",
	"gold.",
	"Collect the tax?",
	"Current tax: %d%s.",
};
char *SiegeMessage_MercenrayA[] = {
	"Ricarten Militia",
	"Local militia",
	"Weak but cost-effective.",
	"Mercenaries (limit 20): %d",
};
char *SiegeMessage_MercenrayB[] = {
	"Ricarten Guard",
	"Good value for their skill.",
	"Trained for combat.",
	"Mercenaries (limit 20): %d",
};
char *SiegeMessage_MercenrayC[] = {
	"Imperial Guard",
	"Specialists in large battles.",
	"The finest soldiers available.",
	"Mercenaries (limit 20): %d",
};
char *SiegeMessage_TowerIce[] = {
	"Ice Crystal Tower",
	"Ice slows movement",
	"but increases attack speed.",
	"Ice Crystal Tower placed.",
};
char *SiegeMessage_TowerFire[] = {
	"Fire Crystal Tower",
	"Fire deals heavy damage",
	"with no additional effect.",
	"Fire Crystal Tower placed.",
};
char *SiegeMessage_TowerLighting[] = {
	"Lightning Crystal Tower",
	"Lightning slows enemy attacks",
	"and movement.",
	"Lightning Crystal Tower placed.",
};
char *SiegeMessage_MerMoney   = "Cost per mercenary: ";
char *SiegeMessage_TowerMoney = "Cost per tower: ";

char *sinClanMaster7 = "Clan leader";
char *sinPrize7 = "Reward:  ";

char *sinLevelQuestMonster[]={"Bargon","Muffin","Dire Bee","Typhoon","Ratoo","Grotesque","Iron Fist"};
char *sinLevelQusetDoc="<Quest> %s defeated: %d";

char *sinTeleportDoc[] = {"Mushroom Cave Entrance","Beehive Cave Entrance","Cursed Land","Forbidden Land"};
char *sinLevelQuest90_2Mon[] = {"Omega","D-Machine","Mountain"};
char *sinLevelQusetDoc2="<Quest> Hunt %d of the following: %s";
char *sinLevelQusetDoc3="<Quest> Collect items from %s.";
char *sinLimitTiem2 = "Time: \r";
char *sinMinute2 = "min";
char *sinDay4    = "day";
char *sinHour4   = "hr";
char *sinLevelQusetDoc4="<Quest> Hunt complete (%d): %s";

sinSTRING sinTestMsg7("Ha ha ha! You fools are worthless!");

char *sinMonCodeName[]={
	0,
	"Bargon",
	"Skeleton Warrior",
	"Head Cutter",
	"Armored Beetle",
	"Skeleton Ranger",
	"Titan",
	"Muffin",
	"Dire Bee",
	"Typhoon",
	"Ratoo",                
	"Grotesque",
	"Iron Fist",
	"Omega",
	"D-Machine",
	"Mountain",
	"Skeleton Knight",
	"Solid Snail",
	"Thorn Crawler",
	"Mummy",
	"Doom Guard",
	"Figon",
	"Stone Giant",
	"Stone Golem",
	"Iron Guard",
	"Avelin",
	"Avelisk-L",
	"BeEvil",
	"Illusion Knight",
	"Nightmare",
	"Witch",
	"Heavy Goblin",
	"Dawlin",
	"Stygian",
	"Incubus",
	"Chain Golem",
	"Dark Specter",
	"Metron",
	"Avelisk Lord",
	"Dusk",
	"Sadnesst",
	0,
};

char *ChargingTime4="Speed per charge:\r";
char *AddIceDamage4="Extra ice damage:\r";
char *IceTime4="Cooldown:\r";
char *sinAttackType = "Attack type:\r";
char *sinAttackType2[2] ={"Manual\r","Automatic\r"};

char *Won="Gold";


char *CastlItemInfo[] ={
	{"Temporary invincibility\r"},
	{"Critical chance\r"},
	{"Extra evasion\r"},
	{"Restores stamina, HP and MP\r"},
	{"Revive at Bless Castle\r"},
	{"Crystal Tower attack\r"},
	{"20% attack bonus\r"},
	0,
};
char *CastlItemInfo2[] ={
	{"Halves attack power\r"},
	{"Increases by 5%\r"},
	{"Increases by 5%\r"},
	{"for party members\r"},
	{"\r"},
	{"Reduced by 50%\r"},
	{"against the target\r"},
	0,
};


char *CharClassTarget[8]={
	"Target (Fighter)\r",
	"Target (Mechanician)\r",
	"Target (Pikeman)\r",
	"Target (Archer)\r",
	"Target (Knight)\r",
	"Target (Atalanta)\r",
	"Target (Magician)\r",
	"Target (Priestess)\r",
};
char *AttributeTower[4]={
	"Element (Fire)\r",
	"Element (Ice)\r",
	"Element (Lightning)\r",
	"Duration: %d seconds\r",
};

char *SiegeMessage_MerComplete ="Mercenaries deployed.";


char *haQuestMonsterName[]={
	"Hopy",
	"Rabie",
	"Hobgoblin",
	"North Goblin",
	"Skeleton",
	"Corrupt",
	"Cyclops",
	"Bargon",
	0,
};
char *ha100LVQuestItemName[]={
	"Minotaur Axe",
	"Extreme Talon",
	"Dragon Bone Hammer",
	"Hellfire Scythe",
	"Revenge Bow",
	"Immortal Sword",
	"Salamander Javelin",
	"Gothic Staff",
	0,
};

char *ha100LVQuestMonterName[]={
	"Perum monsters",
	"Gallubia monsters",
	0,
};
char *ha100LVQuestName = "Fury's Phantom";


char *PremiumItemDoc[][2]={
	{"Resets\r"     ,"stat points\r"},
	{"Resets\r"     ,"skill points\r"},
	{"Resets\r","stat and skill points\r"},
	{"Revives\r"    ,"fallen characters\r"},
	{"Temporary invincibility\r","reduces attack by 50%\r"},

	{"Increases critical\r"    ,"chance by 5%\r"},
	{"Increases evasion\r"         ,"by 5%\r"},
};

char *UpKeepItemDoc[] = {
	"Time left: %d minutes",
	"Drop rate +%d%s",
	"EXP +%d%s",
	"Attack +%d%s",
	"Converts some damage to HP",
	"Converts some damage to MP",
	"Carrying capacity +%d",
	"MP cost reduced by %d%s",
	"^_^",
	"^_^",
	"^_^",
	"^_^",
	"Converts some damage to HP",
	"Stamina cost reduced by %d%s",
};
char *UpKeepItemName[] = {
	"Third Eye",
	"EXP Potion",
	"Vampiric Cuspid",
	"Mana Recharge Potion",
	"Might of Awell",
	"Mana Reduction Potion",
	"Phoenix",
	"Terry",
	"Nepsys",
	"Eor",
	"Mute",
	"Vampiric Cuspid EX",
	"Stamina Reduction Potion",
	"Big Head Potion",
	"Potion 2",
	"Potion 3",
	"Potion 4",
};


char *BoosterItemInfo[] = {
	{ "Temporarily increases HP\r" },
	{ "Temporarily increases MP\r" },
	{ "Temporarily increases stamina\r" },
	0,
};
char *BoosterItemInfo2[] = {
	{ "by 15%.\r" },
	{ "by 15%.\r" },
	{ "by 15%.\r" },
	0,
};

char *BillingMagicForceName = "Magic Force";

char *CandydaysItem = "7 candies";

char *ExpireItem = "Expired";

char *FindinvestigatorItem = "Nine Amulet";
char *FindinvestigatorNineItem = "Nine Amulet";
char *FindinvestigatorTaleItem = "Tail Amulet";



char *InventoryFull = "Inventory full";
char *InvenSpaceSecure = "Free up inventory space.";

char *MagicalGreenEmeraldItem = "7 emeralds";

char *MagicalGreenJadeItem = "7 jade stones";

char *TearOfKaraItem = "7 Tears of Kara";

char *MagicForceName = "";

char *StarItem = "7 star fragments";
								   
char *ValentineItem = "7 chocolates";
										
char *PristonAlphabetItem = "7 letters";


