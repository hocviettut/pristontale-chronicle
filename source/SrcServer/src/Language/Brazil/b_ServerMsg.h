
char *srMsg_001 = "Party leader %s recommended %s for the party.";
char *srMsg_002 = "Party invitation sent to %s.";
char *srMsg_003 = "%s is already in your party.";
char *srMsg_004 = "%s is in another party.";
char *srMsg_005 = "%s is in another party.";
char *srMsg_006 = "Level difference too high.";
char *srMsg_007 = "%s is online.";
char *srMsg_008 = "%s is offline or unavailable.";
char *srMsg_009 = "Created %s.";
char *srMsg_010 = "Sent %s to %s.";
char *srMsg_011 = "%s: %s";
char *srMsg_0112 = "%s: %s";
char *srMsg_0111 = "Sky> %s";

char *srMsg_012 = "Player limit set to %d.";
char *srMsg_013 = "Current player limit is %d.";
char *srMsg_014 = "Added authorization code for client %d (%d).";
char *srMsg_015 = "Cannot add code. The list is full.";
char *srMsg_016 = "Client authorization blocked.";
char *srMsg_017 = "Kicked %s.";
char *srMsg_018 = "Account %s switched to character %s.";
char *srMsg_019 = "Cannot connect to account.";
char *srMsg_020 = "My status (%d) ";
char *srMsg_021 = "Party leader (%s) ";
char *srMsg_022 = "You left the party.";
char *srMsg_023 = "Removed %s from the party.";
char *srMsg_024 = "%s is not in the party or cannot be removed.";
char *srMsg_025 = "Party disbanded.";
char *srMsg_026 = "%s is now the party leader.";
char *srMsg_027 = "Account %s Name %s IP %s Online %d min";
char *srMsg_028 = "Offline or unavailable.";
char *srMsg_029 = "Account %s Name %s IP %s Online %d min";
char *srMsg_030 = "Offline or unavailable.";
char *srMsg_031 = "%s in %s at x=%d / z=%d";
char *srMsg_032 = "Players %d / Active monsters %d";
char *srMsg_033 = "Open (%d) / Active (%d)";
char *srMsg_034 = "Cannot send whisper.";
char *srMsg_035 = "Whispers disabled.";
char *srMsg_036 = "Whispers enabled.";
char *srMsg_037 = "> %s won %s";
char *srMsg_038 = "> %s took a Mystic Mana Potion [%d left]";


char *srMsg_100 = "Event in progress. Try again tomorrow.";
char *srMsg_101 = "Tickets sold out. Try again at dawn.";
char *srMsg_102 = "Monster event tickets cost 100,000 gold.";
char *srMsg_103 = "Round %d";
char *srMsg_104 = "Event complete! You earned %d gold.";
char *srMsg_105 = "Score %d";
char *srMsg_106 = "Tickets sold out.";
char *srMsg_107 = "Train more before entering.";
char *srMsg_108 = "You cannot enter yet. Try again later.";
char *srMsg_110 = "Your team placed #%d. You earned %d gold.";
char *srMsg_111 = "You defeated %s and earned %d points.";

char *srMsg_200 = "Summon limit reached.";
char *srMsg_201 = "You can only summon one at a time.";
char *srMsg_202 = "You cannot use this crystal.";

char *srMsg_300 = "Incorrect gift passcode.";
char *srMsg_301 = "Gift pickup blocked after 5 failed attempts.";

char *srMsg_400 = "You received %d stars.";
char *srMsg_401 = "Donated %d.";

char *srItem_BB = "Saco da Sorte";
char *srItem_PZ = "Puzzle";

#define CHAT_ANGERMONSTER_MAX		5
char *szAngerMonster[CHAT_ANGERMONSTER_MAX] = {
	"I can't take this anymore!",
	"Our tribe will have its revenge!",
	"Please stop hurting us!",
	"It's unfair! I've had enough!",
	"Don't make us angry."
};

#define MORIF_CHAT_MAX		18
char *szMorifChatMsg[MORIF_CHAT_MAX] = {
	"Die for me if you must, but finish the Aging!",
	"Hit me and you might break the Aging curse...",
	"You coward! I'm tired of waiting!",
	"Hand over all your items!",

	"A few failed Agings and everyone loses their temper.",
	"Prepare your item before you try Aging it.",
	"What would you say if Aging failed?",
	"Behold my Aging curse!",
	"Give me all your Sheltoms!",
	"Don't even dream of Aging +10.",
	"Don't be afraid of Aging...",
	"Your Aging will never fail again! Just kidding!",
	"Grandma Molly scares me...",
	"You look weak. Think Aging will help?",
	"Like my armor? Someone lost it to Aging! Ha ha!",
	"Ha! You'll never get any Devines!",
	"I hate to see your Aging fail... Sniff.",
	"Hands off my Sheltoms! That's MY treasure!"
};

#define MORIF_CHAT_DROP_MAX		15
char *szMorifChatDropMsg[MORIF_CHAT_DROP_MAX] = {
	"How did I get that?",
	"Hey! That's mine!",
	"I'll get you next time!",

	"How did I... Oh! My Sheltoms!",
	"No! Don't take my Sheltoms!",
	"It's not my fault when Aging fails! I swear!",
	"Think I'll let you try Aging after this?",
	"Ah, the Aging curse...",
	"All those items you lost? They're in MY warehouse!",
	"Oops! Bet I win next time!",
	"You're on my Aging blacklist now!",
	"Hmm... You could use more HP.",
	"I'll remember you. Just wait until you reach Pillai!",
	"I'll never forgive you for this!",
	"You'd better stick to Mixing from now on..."
};

char *szMiniMorif = "?????";
char *szWantedMorif = "???????";

#define MOLLYWOLF_CHAT_MAX		28
char *szMollyWolfChatMsg[MOLLYWOLF_CHAT_MAX] = {
	"Still think I'm Grandma Molly?",
	"I smell turkey! Hand it over and I'll spare you.",
	"Turkey restores HP for all your friends.",
	"How dare you challenge the turkey thief!",
	"Watch out! I'll steal your Devines too!",
	"I stole Grandma Molly's turkey. Want a bite?",
	"Grandma's clothes make me feel stronger...",
	"Royal Jelly? I'll eat the whole thing!",
	"Someday you'll understand. I just wanted the turkey!",
	"Grandma fooled you! She ate the whole turkey!",
	"I'm Grandma Molly! Want to see my hands?",
	"Admit it. These clothes look better on me!",
	"I'm Grandma's pet!",
	"Take my turkey, but marry me!",
	"I wonder what a +10 turkey tastes like.",
	"You want to challenge me? Fine...",
	"Where are the three little pigs?",
	"I'm a sheep in wolf's clothing...",
	"Did Grandma put you up to this?",
	"I'm the real Grandma! The one in town is a fake!",
	"No turkey? How about some Royal Jelly?",
	"Do I look like a turkey?",
	"The turkey's gone...",
	"That turkey is mine now!",
	"Give me a slice of turkey and I'll spare you.",
	"Happy Thanksgiving!",
	"You fool! Did you think I was human?",
	"Leave the turkey with me. I'll keep it safe!"
};


#define MOLLYWOLF_CHAT_DROP_MAX		25
char *szMollyWolfChatDropMsg[MOLLYWOLF_CHAT_DROP_MAX] = {
	"That won't agree with you. I can hear your stomach already!",
	"Still think you'll have a happy Thanksgiving?",
	"Awoooo!",
	"I only got one bite!",
	"You'll never get my turkey with Royal Jelly!",
	"I can die happy. I stole everything I wanted!",
	"I'll never forget this...",
	"I'll beat you next time. I won't give up!",
	"I'm not Morif's pet! I don't have any Sheltoms!",
	"May the turkey curse be upon you!",
	"Molly's always on my case...",
	"I just wanted a nice turkey on such a lovely day.",
	"I know stealing is wrong...",
	"Did you want these clothes too?",
	"I hate Molly...",
	"Don't hog the turkey! Share it with your party!",
	"The turkey tastes awful because Molly cooked it.",
	"You're killing me! Happy Thanksgiving anyway!",
	"You'll pay for this!",
	"Feeling clever? That turkey will give you a stomachache!",
	"Next time I'll steal YOUR clothes!",
	"Hmm... How about some turkey?",
	"You took my turkey! Give it back NOW!",
	"I gave you the turkey and you're still going to kill me?",
	"I've paid for my sins..."
};

#define SANTAGOBLIN_CHAT_MAX		18
char *szSantaGoblinChatMsg[SANTAGOBLIN_CHAT_MAX] = {
	"Don't make me angry! I get much bigger!",
	"Merry Christmas to everyone uglier than me! You too!",
	"Hit me and you get no presents!",
	"Weren't you playing alone last year too?",
	"Find a girlfriend in Priston and spend time with her!",
	"Santa's trying for Aging +8. He's bound to fail!",
	"I only come around once a year...",
	"Happy 2006!",
	"I want the presents for myself!",
	"I hunted down Rudolph and ate him!",
	"Let's help the weak! Woohoo!",
	"Merry Christmas! Celebrate with your Priston family!",
	"Could I be the real Santa Claus?",
	"No sad faces this Christmas!",
	"I think it'll rain this Christmas...",
	"Hit me and your daughter will look just like me!",
	"Why do I talk so much? It's how I make a living!",
	"Help those in need! Ho ho ho!"
};

#define SKILLMASTER_CHAT_MAX		16
char *szSkillMasterChatMsg[SKILLMASTER_CHAT_MAX] = {
	"No rest for you! Give it your best!",
	"I told you to put more strength into it!",
        "You're still too weak. Try harder!",
	"Hit me with everything you've got!",
	"Attack is the best defense. Give it your all!",
	"Remember the strength of the Tempskrons! Finish me!",
	"You wouldn't stand a chance against Fury!",
	"Imagine I'm Egolanos and fight to the death!",
	"Already trying to escape with a Core?",
	"Crystals won't work here. Don't even try!",
	"If you visit Pillai, say hello to Raymon for me.",
	"Don't rely on your gear. Build up your strength.",
	"Good hit! Keep trying!",
	"You've come a long way since facing the Wolverines.",
        "All that fine gear and that's your best attack?",
	"That tickles..."
};

#define MAGICMASTER_CHAT_MAX		16
char *szMagicMasterChatMsg[MAGICMASTER_CHAT_MAX] = {
	"Focus all your energy. You can do it!",
	"Think you've earned special points like that?",
        "Use your skills! Concentrate!",
	"Is that all I taught you?",
	"Well done! Keep it up!",
        "Morions draw strength from faith and purity. Channel it!",
	"You couldn't scratch Hellion like that!",
	"Already trying to escape with a Core?",
	"Crystals won't work here. Don't even try!",
        "If you visit Ricarten, say hello to Verkan for me.",
	"Even the strongest foe has a weakness. Focus!",
	"Training so many people wears me out...",
	"Beat me and the skills you earn won't need training.",
	"You've come a long way since your first trial.",
	"I can barely stay awake!",
	"If you still respect your master, stand still! Ha ha!"
};


char *szMonsterFlagMsg = "Danger! Monsters nearby.";

#define		SERVER_DOWN_MSG_COUNT	5
char *szServerDownMsg[SERVER_DOWN_MSG_COUNT] = {
	"Maintenance> Attention, players!",
	"Maintenance> Server maintenance is starting.",
	"Maintenance> The server will shut down in 8 minutes.",
	"Maintenance> Visit our website for details.",
	"Maintenance> www.zeropt.com.br"
};


#define PAPACHICHEN_CHAT_MAX		7
char *szPaPaChichenChatMsg[PAPACHICHEN_CHAT_MAX] = {
	"It's getting chilly. I'd better eat up!",
	"Did you hit my little chick?",
	"I'll peck you with my sharp beak!",
	"Every time it gets cold, more of my friends disappear...",
	"Flap, flap! Try this kick!",
	"Fried chicken or seasoned chicken?",
	"It's the perfect season for chicken stew!"
};


#define PAPACHICHEN_CHAT_DROP_MAX	5

char *szPaPaChichenChatDropMsg[PAPACHICHEN_CHAT_DROP_MAX] = {
	"I can't believe you beat me...",
	"Doesn't it hurt your heart to hit me?",
	"Cock-a-doodle-doo!",
	"Unbelievable! I'll remember your name.",
	"You won't beat me next time. I promise!"
};

char *szSeverDownCountMsg = "Server shutdown in %d min %d sec.";

char *srBlessCastle_LeagueMsg_01 = "The battle for Bless Castle starts soon!";
char *srBlessCastle_LeagueMsg_02 = "The battle for Bless Castle starts now. Good luck!";
char *srBlessCastle_LeagueMsg_03 = "The battle for Bless Castle is over. Thanks for playing!";
char *srBlessCastle_LeagueMsg_04 = "Bless Castle opens in 30 minutes.";
char *srBlessCastle_LeagueMsg_05 = "Bless Castle opens in 1 hour.";

char *srMsg_StartUser_PresentItem = "Your reward is %s.";


char *szNotLinkCore = "Cannot use the Union Core.";
char *szNotLinkCore2 = "Wrong clan.";
char *szNotLinkCore3 = "Level too low to enter.";


char	*srMsg_Bl_01	= "%d minutes left.";
char	*srMsg_Bl_02	= "[Internet Cafe] ";
char	*srMsg_BI_03	= " Reserved [%dY %dM %dD]";
char	*srMsg_BI_04	= " Reserved [%d hours]";

char	*srMsg_Bl_100	= "%sPlay until %d:%d GMT on %d/%d/%d.%s";
char	*srMsg_Bl_1001	= "%sPlay until %d:0%d GMT on %d/%d/%d.%s";
char	*srMsg_Bl_101	= "%sPlay time left is %d hr %d min.%s";
char	*srMsg_Bl_102	= "%s%d minutes left.%s";




char *szMon_FireCrystal = "?????????";
char *szMon_LightningCrystal = "???????????";
char *szMon_IceCrystal = "????????";
char *szMon_TowerCrystal = "????????";
char *szMon_Castledoor = "??";

char *szMon_Curse_Soldier_A = "??????";
char *szMon_Curse_Soldier_B = "???????";
char *szMon_Curse_Soldier_C = "???????";
char *szMon_Castledoor_Soldier = "?????";

char *szEvent_HopeMsg_StateInit = "???????????????????";
char *StateInitEvent1 = "????????????????????????????";
char *StateInitEvent2 = "??????????????????????????????????????";
char *StateInitEvent3 = "???????";
char *StateInitEvent4 = "????????????????????????????????????????";