#define   SIN_ADD_FIRE			    0x00000001	
#define   SIN_ADD_ICE			    0x00000002	
#define   SIN_ADD_LIGHTNING			0x00000004	
#define   SIN_ADD_POISON			0x00000008	
#define   SIN_ADD_BIO			    0x00000010	
#define   SIN_ADD_CRITICAL			0x00000020	
#define   SIN_ADD_ATTACK_RATE		0x00000040	
#define   SIN_ADD_DAMAGE_MIN		0x00000080	
#define   SIN_ADD_DAMAGE_MAX		0x00000100	
#define   SIN_ADD_ATTACK_SPEED		0x00000200	
#define   SIN_ADD_ABSORB			0x00000400	
#define   SIN_ADD_DEFENCE			0x00000800	
#define   SIN_ADD_BLOCK_RATE		0x00001000	
#define   SIN_ADD_MOVE_SPEED		0x00002000	
#define   SIN_ADD_LIFE			    0x00004000	
#define   SIN_ADD_MANA			    0x00008000	
#define   SIN_ADD_STAMINA			0x00010000	
#define   SIN_ADD_LIFEREGEN			0x00020000 	
#define   SIN_ADD_MANAREGEN		    0x00040000  	
#define   SIN_ADD_STAMINAREGEN		0x00080000  	
#define   SIN_ADD_NUM				1
#define   SIN_ADD_PERCENT			2

//_______________________________________ Mix ARMAS _______________________________________

//____________________________________ MIX ASHEN ARMAS ____________________________________

{ 1, {sinWA1, sinWC1, sinWH1, sinWM1, sinWP1, sinWS1, sinWS2, sinWT1}, // Compatible items for Mix
{ 0,0,0,0,0,0,0,1,2,4,5,0,0,0 }, // Sheltons utilizados
{ SIN_ADD_ATTACK_RATE,SIN_ADD_DAMAGE_MIN,SIN_ADD_DAMAGE_MAX,SIN_ADD_CRITICAL,SIN_ADD_MANA,0,0,0 }, // Define dos atributos do Mix
{ 20,12,12,4,20,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0 }, // Quantidade de atributos
"Attack Rating +20\rMin. Attack Power +12\rMax. Attack Power +12\rCritical +4%\rMP +20\r"}, // Texto do Mix finalizado

//____________________________________ MIX SAGRADO ARMAS ___________________________________

{ 2, {sinWA1, sinWC1, sinWH1, sinWM1, sinWP1, sinWS1, sinWS2, sinWT1}, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,2,4,6,0,0 }, // Sheltons utilizados
{ SIN_ADD_ATTACK_RATE,SIN_ADD_DAMAGE_MIN,SIN_ADD_DAMAGE_MAX,SIN_ADD_CRITICAL,SIN_ADD_MANA,0,0,0 }, // Define dos atributos do Mix
{ 70,16,16,6,30,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0 }, // Quantidade de atributos
"Attack Rating +70\rMin. Attack Power +16\rMax. Attack Power +16\rCritical +6%\rMP +30\r"}, // Texto do Mix finalizado

//____________________________________ MIX ETERNO ARMAS ____________________________________

{ 3, {sinWA1, sinWC1, sinWH1, sinWM1, sinWP1, sinWS1, sinWS2, sinWT1}, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,1,2,3,6,0 }, // Sheltons utilizados
{ SIN_ADD_ATTACK_RATE,SIN_ADD_DAMAGE_MIN,SIN_ADD_DAMAGE_MAX,SIN_ADD_CRITICAL,SIN_ADD_MANA,0,0,0 }, // Define dos atributos do Mix
{ 120,20,20,8,40,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0 }, // Quantidade de atributos
"Attack Rating +120\rMin. Attack Power +20\rMax. Attack Power +20\rCritical +8%\rMP +40\r"}, // Texto do Mix finalizado

//____________________________________ MIX EZYS ARMAS ______________________________________

{ 4, {sinWA1, sinWC1, sinWH1, sinWM1, sinWP1, sinWS1, sinWS2, sinWT1}, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,0,2,2,5,3 }, // Sheltons utilizados
{ SIN_ADD_ATTACK_SPEED,SIN_ADD_ATTACK_RATE,SIN_ADD_CRITICAL,SIN_ADD_MANA,SIN_ADD_LIFE,SIN_ADD_STAMINA,0,0 }, // Define dos atributos do Mix
{ 1,170,8,50,50,50,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0 }, // Quantidade de atributos
"+1 Attack Speed\rAttack Rating +170\rCritical +10%\rMP +50\rHP +50\rStamina +50\r"}, // Texto do Mix finalizado

//__________________________________________________________________________________________

//_________________________________ MIX ARMADURAS E ROBES __________________________________

//______________________________ MIX ASHEN ARMADURAS E ROBES _______________________________

{ 1, { sinDA1,sinDA2,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,1,2,4,5,0,0,0 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE,SIN_ADD_ABSORB,SIN_ADD_LIFE,0,0,0,0,0 }, // Define dos atributos do Mix
{ 150,6.0f,25,0,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0,0 }, // Quantidade de atributos
"Defense +150\rAbsorption +6.0\rHP +25\r" }, // Texto dos Mix finalizado

//______________________________ MIX SAGRADO ARMADURAS E ROBES _____________________________

{ 2, { sinDA1,sinDA2,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,2,4,6,0,0 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE,SIN_ADD_ABSORB,SIN_ADD_LIFE,0,0,0,0,0 }, // Define dos atributos do Mix
{ 250,8.0f,50,0,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0,0 }, // Quantidade de atributos
"Defense +250\rAbsorption +8.0\rHP +50\r" }, // Texto dos Mix finalizado

//______________________________ MIX ETERNO ARMADURAS E ROBES ______________________________

{ 3, { sinDA1,sinDA2,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,1,2,3,6,0 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE,SIN_ADD_ABSORB,SIN_ADD_LIFE,0,0,0,0,0 }, // Define dos atributos do Mix
{ 350,10.0f,75,0,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0,0 }, // Quantidade de atributos
"Defense +350\rAbsorption +10.0\rHP +75\r" }, // Texto dos Mix finalizado

//______________________________ MIX EZYS ARMADURAS E ROBES ________________________________

{ 4, { sinDA1,sinDA2,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,0,2,2,5,3 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE,SIN_ADD_ABSORB,SIN_ADD_LIFE,0,0,0,0,0 }, // Define dos atributos do Mix
{ 450,12.0f,100,0,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0,0 }, // Quantidade de atributos
"Defense +450\rAbsorption +12.0\rHP +100\r" }, // Texto dos Mix finalizado

//__________________________________________________________________________________________

//____________________________________ MIX ESCUDOS _________________________________________

//_________________________________ MIX ASHEN ESCUDOS ______________________________________

{ 1, { sinDS1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,1,2,4,5,0,0,0 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE, SIN_ADD_BLOCK_RATE, SIN_ADD_LIFE, SIN_ADD_ABSORB, 0, 0, 0, 0 }, // Define dos atributos do Mix
{ 80,5,20,5.0f,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0 }, // Quantidade de atributos
"Defense +80\rBlock +5%\rHP +20\rAbsorption 5.0\r" }, // Texto dos Mix finalizado

//_________________________________ MIX SAGRADO ESCUDOS ____________________________________

{ 2, { sinDS1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,2,4,6,0,0 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE, SIN_ADD_BLOCK_RATE, SIN_ADD_LIFE, SIN_ADD_ABSORB, 0, 0, 0, 0 }, // Define dos atributos do Mix
{ 130,6,40,6.0f,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0 }, // Quantidade de atributos
"Defense +130\rBlock +6%\rHP +40\rAbsorption 6.0\r" }, // Texto dos Mix finalizado

//_________________________________ MIX ETERNO ESCUDOS _____________________________________

{ 3, { sinDS1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,1,2,3,6,0 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE, SIN_ADD_BLOCK_RATE, SIN_ADD_LIFE, SIN_ADD_ABSORB, 0, 0, 0, 0 }, // Define dos atributos do Mix
{ 180,7,60,7.0f,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0 }, // Quantidade de atributos
"Defense +180\rBlock +7%\rHP +60\rAbsorption 7.0\r" }, // Texto dos Mix finalizado

//_________________________________ MIX EZYS ESCUDOS _______________________________________

{ 4, { sinDS1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,0,2,2,5,3 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE, SIN_ADD_BLOCK_RATE, SIN_ADD_LIFE, SIN_ADD_ABSORB, 0, 0, 0, 0 }, // Define dos atributos do Mix
{ 220,8,80,8.0f,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0 }, // Quantidade de atributos
"Defense +220\rBlock +8%\rHP +80\rAbsorption 8.0\r" }, // Texto dos Mix finalizado

//__________________________________________________________________________________________

//___________________________________ MIX ORBITAIS _________________________________________

//________________________________ MIX ASHEN ORBITAIS ______________________________________

{ 1, { sinOM1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,1,2,4,5,0,0,0 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE, SIN_ADD_BLOCK_RATE, SIN_ADD_LIFE, SIN_ADD_ABSORB, 0, 0, 0, 0 }, // Define dos atributos do Mix
{ 170,4,30,6.0f,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0 }, // Quantidade de atributos
"Defense +170\rBlock +4%\rHP +30\rAbsorption 6.0\r" }, // Texto dos Mix finalizado

//________________________________ MIX SAGRADO ORBITAIS ____________________________________

{ 2, { sinOM1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,2,4,6,0,0 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE, SIN_ADD_BLOCK_RATE, SIN_ADD_LIFE, SIN_ADD_ABSORB, 0, 0, 0, 0 }, // Define dos atributos do Mix
{ 220,6,60,7.0f,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0 }, // Quantidade de atributos
"Defense +220\rBlock +6%\rHP +60\rAbsorption 7.0\r" }, // Texto dos Mix finalizado

//________________________________ MIX ETERNO ORBITAIS _____________________________________

{ 3, { sinOM1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,1,2,3,6,0 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE, SIN_ADD_BLOCK_RATE, SIN_ADD_LIFE, SIN_ADD_ABSORB, 0, 0, 0, 0 }, // Define dos atributos do Mix
{ 270,8,90,8.0f,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0 }, // Quantidade de atributos
"Defense +270\rBlock +8%\rHP +90\rAbsorption 8.0\r" }, // Texto dos Mix finalizado

//________________________________ MIX EZYS ORBITAIS _______________________________________

{ 4, { sinOM1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,0,2,2,5,3 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE, SIN_ADD_BLOCK_RATE, SIN_ADD_LIFE, SIN_ADD_ABSORB, 0, 0, 0, 0 }, // Define dos atributos do Mix
{ 320,10,120,9.0f,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0 }, // Quantidade de atributos
"Defense +320\rBlock +10%\rHP +120\rAbsorption 9.0\r" }, // Texto dos Mix finalizado

//__________________________________________________________________________________________

//___________________________________ MIX BOTAS ____________________________________________

//________________________________ MIX ASHEN BOTAS _________________________________________

{ 1, { sinDB1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,1,2,4,5,0,0,0 }, // Sheltons utilizados
{ SIN_ADD_MANA, SIN_ADD_LIFE, SIN_ADD_ABSORB, SIN_ADD_MOVE_SPEED, 0, 0, 0, 0 }, // Define dos atributos do Mix
{ 40,20,3.0f,3.0f,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0 }, // Quantidade de atributos
"MP +40\rHP +20\rAbsorption +3.0\rSpeed +3.0\r" }, // Texto dos Mix finalizado

//_______________________________ MIX SAGRADO BOTAS ________________________________________

{ 2, { sinDB1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,2,4,6,0,0 }, // Sheltons utilizados
{ SIN_ADD_MANA, SIN_ADD_LIFE, SIN_ADD_ABSORB, SIN_ADD_MOVE_SPEED, 0, 0, 0, 0 }, // Define dos atributos do Mix
{ 60,30,4.0f,4.0f,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0 }, // Quantidade de atributos
"MP +60\rHP +30\rAbsorption +4.0\rSpeed +4.0\r" }, // Texto dos Mix finalizado

//_______________________________ MIX ETERNO BOTAS _________________________________________

{ 3, { sinDB1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,1,2,3,6,0 }, // Sheltons utilizados
{ SIN_ADD_MANA, SIN_ADD_LIFE, SIN_ADD_ABSORB, SIN_ADD_MOVE_SPEED, 0, 0, 0, 0 }, // Define dos atributos do Mix
{ 80,40,5.0f,5.0f,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0 }, // Quantidade de atributos
"MP +80\rHP +40\rAbsorption +5.0\rSpeed +5.0\r" }, // Texto dos Mix finalizado

//________________________________ MIX EZYS BOTAS __________________________________________

{ 4, { sinDB1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,0,2,2,5,3 }, // Sheltons utilizados
{ SIN_ADD_MANA, SIN_ADD_LIFE, SIN_ADD_ABSORB, SIN_ADD_MOVE_SPEED, 0, 0, 0, 0 }, // Define dos atributos do Mix
{ 100,50,6.0f,6.0f,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0 }, // Quantidade de atributos
"MP +100\rHP +50\rAbsorption +6.0\rSpeed +6.0\r" }, // Texto dos Mix finalizado

//__________________________________________________________________________________________

//___________________________________ MIX LUVAS ____________________________________________

//________________________________ MIX ASHEN LUVAS _________________________________________

{ 1, { sinDG1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,1,2,4,5,0,0,0 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE, SIN_ADD_ABSORB, SIN_ADD_LIFE, SIN_ADD_MANA, SIN_ADD_STAMINA, 0, 0, 0 }, // Define dos atributos do Mix
{ 140,5.0f,20,60,80,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0 }, // Quantidade de atributos
"Defense +140\rAbsorption +5.0\rHP +20\rMP +60\rStamina +80\r" }, // Texto dos Mix finalizado

//_______________________________ MIX SAGRADO LUVAS ________________________________________

{ 2, { sinDG1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,2,4,6,0,0 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE, SIN_ADD_ABSORB, SIN_ADD_LIFE, SIN_ADD_MANA, SIN_ADD_STAMINA, 0, 0, 0 }, // Define dos atributos do Mix
{ 160,6.0f,30,70,100,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0 }, // Quantidade de atributos
"Defense +160\rAbsorption +6.0\rHP +30\rMP +70\rStamina +100\r" }, // Texto dos Mix finalizado

//________________________________ MIX ETERNO LUVAS ________________________________________

{ 3, { sinDG1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,1,2,3,6,0 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE, SIN_ADD_ABSORB, SIN_ADD_LIFE, SIN_ADD_MANA, SIN_ADD_STAMINA, 0, 0, 0 }, // Define dos atributos do Mix
{ 180,7.0f,40,80,120,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0 }, // Quantidade de atributos
"Defense +180\rAbsorption +7.0\rHP +40\rMP +80\rStamina +120\r" }, // Texto dos Mix finalizado

//________________________________ MIX EZYS LUVAS __________________________________________

{ 4, { sinDG1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,0,2,2,5,3 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE, SIN_ADD_ABSORB, SIN_ADD_LIFE, SIN_ADD_MANA, SIN_ADD_STAMINA, 0, 0, 0 }, // Define dos atributos do Mix
{ 200,8.0f,50,90,140,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0 }, // Quantidade de atributos
"Defense +200\rAbsorption +8.0\rHP +50\rMP +90\rStamina +140\r" }, // Texto dos Mix finalizado

//__________________________________________________________________________________________

//_________________________________ MIX BRACELETES _________________________________________

//______________________________ MIX ASHEN BRACELETES ______________________________________

{ 1, { sinOA2,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,1,2,4,5,0,0,0 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE, SIN_ADD_ATTACK_RATE, SIN_ADD_LIFE, SIN_ADD_MANA, SIN_ADD_STAMINA, 0, 0, 0 }, // Define dos atributos do Mix
{ 80,120,20,60,80,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0 }, // Quantidade de atributos
"Defense +80\rAttack Rating +120\rHP +20\rMP +60\rStamina +80\r" }, // Texto dos Mix finalizado

//_____________________________ MIX SAGRADO BRACELETES _____________________________________

{ 2, { sinOA2,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,2,4,6,0,0 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE, SIN_ADD_ATTACK_RATE, SIN_ADD_LIFE, SIN_ADD_MANA, SIN_ADD_STAMINA, 0, 0, 0 }, // Define dos atributos do Mix
{ 100,140,30,70,100,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0 }, // Quantidade de atributos
"Defense +100\rAttack Rating +140\rHP +30\rMP +70\rStamina +100\r" }, // Texto dos Mix finalizado

//_____________________________ MIX ETERNO BRACELETES ______________________________________

{ 3, { sinOA2,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,1,2,3,6,0 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE, SIN_ADD_ATTACK_RATE, SIN_ADD_LIFE, SIN_ADD_MANA, SIN_ADD_STAMINA, 0, 0, 0 }, // Define dos atributos do Mix
{ 120,160,40,80,120,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0 }, // Quantidade de atributos
"Defense +120\rAttack Rating +160\rHP +40\rMP +80\rStamina +120\r" }, // Texto dos Mix finalizado

//______________________________ MIX EZYS BRACELETES _______________________________________

{ 4, { sinOA2,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,0,2,2,5,3 }, // Sheltons utilizados
{ SIN_ADD_DEFENCE, SIN_ADD_ATTACK_RATE, SIN_ADD_LIFE, SIN_ADD_MANA, SIN_ADD_STAMINA, 0, 0, 0 }, // Define dos atributos do Mix
{ 140,180,50,90,140,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0 }, // Quantidade de atributos
"Defense +140\rAttack Rating +180\rHP +50\rMP +90\rStamina +140\r" }, // Texto dos Mix finalizado

//__________________________________________________________________________________________

//_________________________________ MIX AMULETOS ___________________________________________

//______________________________ MIX ASHEN AMULETOS ________________________________________

{ 1, { sinOA1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,1,2,4,5,0,0,0 }, // Sheltons utilizados
{ SIN_ADD_LIFEREGEN, SIN_ADD_MANAREGEN, SIN_ADD_MANA, SIN_ADD_DEFENCE, 0, 0, 0, 0 }, // Define dos atributos do Mix
{ 3.0f,2.0f,10,50,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0 }, // Quantidade de atributos
"HP Regen +3.0\rMP Regen 2.0\rMP +10\rDefense +50\r" }, // Texto dos Mix finalizado

//______________________________ MIX SAGRADO AMULETOS ______________________________________

{ 2, { sinOA1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,2,4,6,0,0 }, // Sheltons utilizados
{ SIN_ADD_LIFEREGEN, SIN_ADD_MANAREGEN, SIN_ADD_MANA, SIN_ADD_DEFENCE, 0, 0, 0, 0 }, // Define dos atributos do Mix
{ 4.0f,3.0f,20,60,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0 }, // Quantidade de atributos
"HP Regen +4.0\rMP Regen +3.0\rMP +20\rDefense +60\r" }, // Texto dos Mix finalizado

//______________________________ MIX ETERNO AMULETOS ________________________________________

{ 3, { sinOA1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,1,2,3,6,0 }, // Sheltons utilizados
{ SIN_ADD_LIFEREGEN, SIN_ADD_MANAREGEN, SIN_ADD_MANA, SIN_ADD_DEFENCE, 0, 0, 0, 0 }, // Define dos atributos do Mix
{ 5.0f,4.0f,30,80,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0 }, // Quantidade de atributos
"HP Regen +5.0\rMP Regen +4.0\rMP +30\rDefense +80\r" }, // Texto dos Mix finalizado

//_______________________________ MIX EZYS AMULETOS _________________________________________

{ 4, { sinOA1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,0,2,2,5,3 }, // Sheltons utilizados
{ SIN_ADD_LIFEREGEN, SIN_ADD_MANAREGEN, SIN_ADD_MANA, SIN_ADD_DEFENCE, 0, 0, 0, 0 }, // Define dos atributos do Mix
{ 6.0f,5.0f,40,100,0,0,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0,0,0 }, // Quantidade de atributos
"HP Regen +6.0\rMP Regen +5.0\rMP +40\rDefense +100\r" }, // Texto dos Mix finalizado

//__________________________________________________________________________________________

//___________________________________ MIX ANEIS ____________________________________________

//________________________________ MIX ASHEN ANEIS _________________________________________

{ 1, { sinOR1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,1,2,4,5,0,0,0 }, // Sheltons utilizados
{ SIN_ADD_LIFE, SIN_ADD_MANA, SIN_ADD_STAMINA, SIN_ADD_STAMINAREGEN, SIN_ADD_DAMAGE_MIN, SIN_ADD_DAMAGE_MAX, 0, 0 }, // Define dos atributos do Mix
{ 10,10,20,3.0f,1,1,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0 }, // Quantidade de atributos
"HP +10\rMP +10\rStamina +20\rStamina Regen +3.0\rMin. Attack Power +1\rMax. Attack Power +1\r" }, // Texto dos Mix finalizado

//_______________________________ MIX SAGRADO ANEIS ________________________________________

{ 2, { sinOR1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,2,4,6,0,0 }, // Sheltons utilizados
{ SIN_ADD_LIFE, SIN_ADD_MANA, SIN_ADD_STAMINA, SIN_ADD_STAMINAREGEN, SIN_ADD_DAMAGE_MIN, SIN_ADD_DAMAGE_MAX, 0, 0 }, // Define dos atributos do Mix
{ 20,20,30,4.0f,2,2,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0 }, // Quantidade de atributos
"HP +20\rMP +20\rStamina +30\rStamina Regen +4.0\rMin. Attack Power +2\rMax. Attack Power +2\r" }, // Texto dos Mix finalizado

//_______________________________ MIX ETERNO ANEIS _________________________________________

{ 3, { sinOR1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,1,2,3,6,0 }, // Sheltons utilizados
{ SIN_ADD_LIFE, SIN_ADD_MANA, SIN_ADD_STAMINA, SIN_ADD_STAMINAREGEN, SIN_ADD_DAMAGE_MIN, SIN_ADD_DAMAGE_MAX, 0, 0 }, // Define dos atributos do Mix
{ 30,30,40,5.0f,3,3,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0 }, // Quantidade de atributos
"HP +30\rMP +30\rStamina +40\rStamina Regen +5.0\rMin. Attack Power +3\rMax. Attack Power +3\r" }, // Texto dos Mix finalizado

//________________________________ MIX EZYS ANEIS __________________________________________

{ 4, { sinOR1,0,0,0,0,0,0,0 }, // Compatible items for Mix
{ 0,0,0,0,0,0,0,0,0,0,2,2,5,3 }, // Sheltons utilizados
{ SIN_ADD_LIFE, SIN_ADD_MANA, SIN_ADD_STAMINA, SIN_ADD_STAMINAREGEN, SIN_ADD_DAMAGE_MIN, SIN_ADD_DAMAGE_MAX, 0, 0 }, // Define dos atributos do Mix
{ 40,40,50,6.0f,4,4,0,0 }, // Números dos atributos do Mix
{ SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,SIN_ADD_NUM,0,0 }, // Quantidade de atributos
"HP +40\rMP +40\rStamina +50\rStamina Regen +6.0\rMin. Attack Power +4\rMax. Attack Power +4\r" }, // Texto dos Mix finalizado
