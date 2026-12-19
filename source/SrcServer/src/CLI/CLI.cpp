#include "CLI.h"
#include <iostream>
#include <Windows.h>
#include "smwsock.h"
#include "Server\onserver.h"
#include "smPacket.h"
#include "GameMasters\GameMasters.h"

using namespace std;


CLI commandLine;

CLI::CLI()
{
	done = nullptr;

}

CLI::~CLI()
{
}

bool CLI::run(bool *done)
{
	this->done = done;

	std::string input;

	cout << "Welcome to the Server. Commands end with ;" << endl;
	cout << "Server running on key 0xLD and port " << TCP_SERVPORT << endl;
	cout << "Version: 1001" << endl;
	cout << "Developer: Faker" << endl << endl;
	cout << "Type 'help;' for help. Type 'exit;' to shut down the server!" << endl << endl;

	while(!(*this->done))
	{
		cout << "server> ";
		cin >> input;

		if(input.back() != ';')
		{
			cout << "Commands must end with ;" << endl;
		}
		else
		{
			process(input);
		}
	}


	return true;
}

bool CLI::process(const std::string &cmd)
{
	
	if(cmd.compare("help;") == 0)
		handleHelpCommand();
	else if(cmd.compare("exit;") == 0)
		handleExitCommand();
	else if(cmd.compare("shutdown;") == 0)
		handleShutdownCommand();
	else if(cmd.compare("clear;") == 0)
		system("cls");
	else if(cmd.compare("connected;") == 0)
		handleConnectedCommand();
	else if(cmd.compare(0, 4, "kick") == 0)
		handleKickCommand(cmd);
	else if(cmd.compare("reloadGMS;") == 0)
		handleReloadGMSCommand();
	else if(cmd.compare("showGMS;") == 0)
		handlePrintGMSCommand();
	else
		cout << "Invalid command. Type help; for help!" << endl;




	return false;
}

void CLI::handleHelpCommand()
{
	cout << "Commands end with ;" << endl;
	cout << "Command: help; <Show admin help messages>" << endl;
	cout << "Command: exit; <Shut down the server>" << endl;
	cout << "Command: shutdown; <Shut down the server in 8 minutes>" << endl;
	cout << "Command: clear; <Clear the console>" << endl;
	cout << "Command: connected; <List all connected users>" << endl;
	cout << "Command: kick(player name); <Kick a player from the server>" << endl;
	cout << "Command: reloadGMS; <Reload server Game Masters>" << endl;
	cout << "Command: showGMS; <Show all enabled Game Masters>" << endl;
}

void CLI::handleExitCommand()
{
	*this->done = true;
}

void CLI::handleShutdownCommand()
{
	rsShutDown();
	cout << "Server will shut down in 8 minutes" << endl;
}

void CLI::handleConnectedCommand()
{
	int count = 0;

	for(int cnt = 0; cnt < CONNECTMAX; cnt++)
	{
		if(rsPlayInfo[cnt].lpsmSock)
		{
			rsPLAYINFO& player = rsPlayInfo[cnt];

			cout << "Id: " << player.getAccount() << " - Name: " << player.getName() << " - IP: " << player.lpsmSock->szIPAddr << " - Stage: " << player.Position.Area << endl;
			count++;
		}
	}

	cout << "Connected users: " << count << endl;
}

void CLI::handleKickCommand(const std::string & cmd)
{
	if(cmd.length() < 6)
		return;

	std::string name;
	bool flag = false;

	for(auto it = cmd.begin() + 5; it != cmd.end(); ++it)
	{
		if(*it == ')')
		{
			flag = true;
			break;
		}

		name += *it;
		
	}

	if(!flag) return;

	rsPLAYINFO* player = FindUserFromName(const_cast<char*>(name.c_str()));

	if(!player)
	{
		player = FindUserFromName2(const_cast<char*>(name.c_str()));
	}

	if(player)
	{
		DisconnectUser(player->lpsmSock);
	}
}

void CLI::handlePrintGMSCommand()
{
	GameMasters::getInstance()->print();
}

void CLI::handleReloadGMSCommand()
{
	GameMasters::getInstance()->readFromDatabase();
	cout << "GMs Reloaded" << endl;
}

CLI* CLI::getInstance()
{
	return &commandLine;
}
