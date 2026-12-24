// A little game around the engine-free part of the Unreal plugin: it proves that part over the real protocol, without Unreal.
// Without an address it checks the JSON part and ends.
#include "PlaytesterSession.h"

#include <arpa/inet.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>

using namespace playtester;

namespace
{

int Failures = 0;

void Check(bool bGood, const char* What)
{
	if (!bGood)
	{
		std::printf("WRONG: %s\n", What);
		++Failures;
	}
}

std::string Again(const char* Text)
{
	Json Value;
	return Json::Parse(Text, Value) ? Value.Dump() : "(refused)";
}

int CheckJson()
{
	for (const char* Same : {"null", "true", "[1,-2.5,1000000]", "{\"a\":{\"b\":[]},\"c\":\"\"}", "0.1", "1234567890123"})
	{
		Check(Again(Same) == Same, Same);
	}
	Check(Again(" { \"a\" : [ 1 , 2 ] }\r") == "{\"a\":[1,2]}", "spaces");
	Check(Again("\"\\u00e9\\ud83d\\ude00\\n\"") == "\"\xC3\xA9\xF0\x9F\x98\x80\\u000a\"", "escaped letters");
	Check(Again("\"\\ud83d\"") == "\"\xEF\xBF\xBD\"", "half a letter");
	Check(Again("7.0") == "7" && Again("1e3") == "1000" && Again("25e-1") == "2.5", "numbers");
	for (const char* Bad : {"", "{", "[1,]", "{\"a\"}", "01", "1.", "nul", "\"a", "\"\\x\"", "1 2", "{1:2}", "-", "1e999", "\"\t\""})
	{
		Check(Again(Bad) == "(refused)", Bad);
	}
	Check(Again((std::string(5000, '[') + std::string(5000, ']')).c_str()) == "(refused)", "too deep");
	const auto Base64 = [](const char* Text) { return EncodeBase64(reinterpret_cast<const unsigned char*>(Text), std::strlen(Text)); };
	Check(Base64("") == "" && Base64("M") == "TQ==" && Base64("Ma") == "TWE=" && Base64("Man") == "TWFu", "base64");

	// A message that arrives byte by byte, and one that arrives while another is worked on.
	Session Talk;
	Talk.SetActions({{"go", "Go", {}}});
	Request Wanted;
	for (const char Letter : std::string("{\"id\":1,\"op\":\"act\",\"name\":\"go\"}\n{\"id\":2,\"op\":\"observe\"}\n"))
	{
		Talk.Receive(std::string_view(&Letter, 1));
	}
	Check(Talk.Next(Wanted) && Wanted.Name == "go", "first request");
	Check(!Talk.Next(Wanted), "one at a time");
	Talk.SayBusy();
	Talk.Refuse("No.");
	Check(Talk.Next(Wanted) && Wanted.What == Request::Op::Observe, "second request");
	Talk.Answer({});
	Talk.Answer({}); // one too many does nothing
	Check(Talk.TakeOutput() == "{\"id\":1,\"busy\":true}\n"
							   "{\"id\":1,\"ok\":false,\"status\":\"playing\",\"error\":\"No.\"}\n"
							   "{\"id\":2,\"ok\":true,\"status\":\"playing\",\"actions\":[{\"name\":\"go\",\"description\":\"Go\"}]}\n",
		"answers");
	std::printf("%s\n", Failures ? "failed" : "ok");
	return Failures ? 1 : 0;
}

// The smallest PNG that is a picture: 1 x 1.
const unsigned char Png[] = {0x89, 'P', 'N', 'G', 13, 10, 26, 10, 0, 0, 0, 13, 'I', 'H', 'D', 'R', 0, 0, 0, 1, 0, 0, 0, 1, 8, 0, 0, 0, 0,
	0x3A, 0x7E, 0x9B, 0x55, 0, 0, 0, 10, 'I', 'D', 'A', 'T', 0x78, 0x9C, 0x63, 0x60, 0, 0, 0, 2, 0, 1, 0x48, 0xAF, 0xA4, 0x71, 0, 0, 0, 0,
	'I', 'E', 'N', 'D', 0xAE, 0x42, 0x60, 0x82};

} // namespace

int main()
{
	const char* Address = std::getenv("PLAYTESTER_ADDRESS");
	if (!Address)
	{
		return CheckJson();
	}
	const int Line = socket(AF_INET, SOCK_STREAM, 0);
	sockaddr_in Where{};
	Where.sin_family = AF_INET;
	Where.sin_port = htons(static_cast<uint16_t>(std::atoi(std::strrchr(Address, ':') + 1)));
	inet_pton(AF_INET, "127.0.0.1", &Where.sin_addr);
	if (connect(Line, reinterpret_cast<sockaddr*>(&Where), sizeof Where) != 0)
	{
		return 2;
	}

	int Place = 0;
	double Time = 0;
	Session Talk;
	Argument Way;
	Way.Name = "direction";
	Way.Choices = {"left", "right"};
	Argument Seconds;
	Seconds.Name = "seconds";
	Seconds.Kind = Argument::Type::Number;
	Seconds.bLimited = true;
	Seconds.Most = 10;
	Talk.SetActions({{"walk", "Walk one step. The well is five steps to the right", {Way}}, {"wait", "Do nothing", {Seconds}}});
	Hello Who;
	Who.Token = std::getenv("PLAYTESTER_TOKEN") ? std::getenv("PLAYTESTER_TOKEN") : "";
	Who.Game = "Five steps";
	Who.Engine = "no engine";
	Who.About = "Walk to the well.";
	Who.Can = {"reset", "seed", "screenshot", "state"};
	Talk.Start(Who);

	char Bytes[4096];
	for (;;)
	{
		Request Wanted;
		while (Talk.Next(Wanted))
		{
			if (Wanted.What == Request::Op::Reset)
			{
				Place = 0;
				Time = 0;
			}
			if (Wanted.What == Request::Op::Act && Wanted.Name == "walk")
			{
				const bool bRight = Wanted.Arguments.Find("direction")->AsString() == "right";
				if (!bRight && Place == 0)
				{
					Talk.Refuse("There is a wall on the left.");
					continue;
				}
				Place += bRight ? 1 : -1;
				Time += 0.5;
			}
			if (Wanted.What == Request::Op::Act && Wanted.Name == "wait")
			{
				Time += Wanted.Arguments.Find("seconds")->AsNumber();
			}
			Observation Seen;
			Seen.State = Place == 5 ? Status::Won : Status::Playing;
			Seen.Text = "You are " + std::to_string(5 - Place) + " steps from the well.";
			Seen.Details = Json::MakeObject({{"place", Place}});
			Seen.Time = Time;
			if (Wanted.bScreenshot)
			{
				Seen.Picture.assign(reinterpret_cast<const char*>(Png), sizeof Png);
			}
			Talk.Answer(Seen);
		}
		const std::string Output = Talk.TakeOutput();
		for (size_t Sent = 0; Sent < Output.size();)
		{
			const ssize_t Count = send(Line, Output.data() + Sent, Output.size() - Sent, 0);
			if (Count <= 0)
			{
				return 0;
			}
			Sent += static_cast<size_t>(Count);
		}
		if (Talk.IsFinished())
		{
			return Talk.RefusedBecause().empty() ? 0 : 3;
		}
		const ssize_t Count = recv(Line, Bytes, sizeof Bytes, 0);
		if (Count <= 0)
		{
			return 0; // The tester is gone, so the game ends too.
		}
		Talk.Receive(std::string_view(Bytes, static_cast<size_t>(Count)));
	}
}
