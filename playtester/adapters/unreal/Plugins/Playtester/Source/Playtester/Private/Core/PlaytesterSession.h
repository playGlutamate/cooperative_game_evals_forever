// The game's side of playtester/1 (PROTOCOL.md), in plain C++17 without Unreal. It knows no socket and no clock: bytes go in,
// bytes come out, and the engine asks for the next thing to do when it has time for it.
#pragma once

#include "PlaytesterJson.h"

#include <deque>
#include <string>
#include <string_view>
#include <vector>

namespace playtester
{

struct Argument
{
	enum class Type { Text, Number, Integer, Boolean, TextList, Stick }; // a stick is [x, y] from -1 to 1

	std::string Name;
	Type Kind = Type::Text;
	std::string Description;
	std::vector<std::string> Choices; // for Text and TextList: nothing else is accepted
	bool bRequired = true;
	bool bLimited = false; // whether Least and Most count
	double Least = 0;
	double Most = 0;
	std::string Format; // screen-x or screen-y for a place in the picture
};

struct Action
{
	std::string Name;
	std::string Description;
	std::vector<Argument> Arguments;
};

struct Hello
{
	std::string Token;
	std::string Game;
	std::string Version;
	std::string Engine;
	std::string About;
	std::vector<std::string> Can;
};

enum class Status { Playing, Won, Lost, Over };

struct Observation
{
	Status State = Status::Playing;
	std::string Text;
	std::vector<std::string> Events;
	std::vector<std::string> Problems;
	Json Details; // an object for the maker, or nothing
	std::string Picture; // the bytes of a PNG or a JPEG, or nothing
	double Time = -1; // seconds of game time since the reset, if known
};

struct Request
{
	enum class Op { Reset, Act, Observe };

	Op What = Op::Observe;
	std::string Name; // of the action
	Json Arguments = Json::MakeObject();
	bool bScreenshot = false;
	bool bSeeded = false;
	int Seed = 0;
};

class Session
{
public:
	// What a player can do now. Call it before Start, and whenever it changes: the next answer then tells the tester.
	void SetActions(std::vector<Action> Now);
	// Says hello.
	void Start(const Hello& Who);

	// Bytes that came from the tester.
	void Receive(std::string_view Bytes);
	// The next request that the engine must carry out. False if there is none, or if one is still being worked on. Requests
	// that make no sense are answered here, and never reach the engine.
	bool Next(Request& Out);

	// The answer to the request that Next gave: exactly one of these, once.
	void Answer(const Observation& Seen);
	void Refuse(const std::string& Why);
	// For a request that takes longer than some seconds.
	void SayBusy();

	// Bytes for the tester, which are then forgotten here.
	std::string TakeOutput();
	// Whether the game must end now. Send the last output first.
	bool IsFinished() const { return bFinished; }
	bool IsWorking() const { return bWorking; }
	// Why the tester did not want this game, or nothing.
	const std::string& RefusedBecause() const { return Refusal; }

private:
	void Handle(std::string_view Line);
	void Send(const Json& Message);
	void SendRefusal(const Json& Id, const std::string& Why);
	// Nothing, or what is wrong with the arguments, in words for the player.
	std::string CheckArguments(const Action& What, const Json& Given) const;

	std::vector<Action> Actions;
	bool bActionsChanged = false;
	std::string Input;
	size_t Searched = 0;
	std::string Output;
	std::deque<std::pair<Json, Request>> Waiting;
	Json CurrentId;
	bool bWorking = false;
	bool bFinished = false;
	Status LastStatus = Status::Playing;
	std::string Refusal;
};

} // namespace playtester
