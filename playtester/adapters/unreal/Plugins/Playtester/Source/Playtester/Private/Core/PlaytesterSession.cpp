#include "PlaytesterSession.h"

#include <algorithm>
#include <cmath>

namespace playtester
{

namespace
{

constexpr size_t LongestMessage = size_t(64) << 20;
constexpr double LargestSeed = 2147483647;

const char* NameOf(Status State)
{
	switch (State)
	{
	case Status::Won: return "won";
	case Status::Lost: return "lost";
	case Status::Over: return "over";
	default: return "playing";
	}
}

Json TextList(const std::vector<std::string>& Texts)
{
	Json List = Json::MakeArray();
	for (const std::string& Text : Texts)
	{
		List.Add(Text);
	}
	return List;
}

Json SchemaOf(const Argument& What)
{
	Json Schema = Json::MakeObject();
	Json Text = Json::MakeObject({{"type", "string"}});
	if (!What.Choices.empty())
	{
		Text.Set("enum", TextList(What.Choices));
	}
	switch (What.Kind)
	{
	case Argument::Type::Text: Schema = Text; break;
	case Argument::Type::Number: Schema.Set("type", "number"); break;
	case Argument::Type::Integer: Schema.Set("type", "integer"); break;
	case Argument::Type::Boolean: Schema.Set("type", "boolean"); break;
	case Argument::Type::TextList:
		Schema.Set("type", "array");
		Schema.Set("items", Text);
		Schema.Set("minItems", 1);
		break;
	case Argument::Type::Stick:
		Schema.Set("type", "array");
		Schema.Set("items", Json::MakeObject({{"type", "number"}, {"minimum", -1}, {"maximum", 1}}));
		Schema.Set("minItems", 2);
		Schema.Set("maxItems", 2);
		break;
	}
	if (What.bLimited)
	{
		Schema.Set("minimum", What.Least);
		Schema.Set("maximum", What.Most);
	}
	if (!What.Description.empty())
	{
		Schema.Set("description", What.Description);
	}
	if (!What.Format.empty())
	{
		Schema.Set("format", What.Format);
	}
	return Schema;
}

Json DescriptionOf(const Action& What)
{
	Json Description = Json::MakeObject({{"name", What.Name}, {"description", What.Description}});
	if (!What.Arguments.empty())
	{
		Json Properties = Json::MakeObject();
		Json Required = Json::MakeArray();
		for (const Argument& One : What.Arguments)
		{
			Properties.Set(One.Name, SchemaOf(One));
			if (One.bRequired)
			{
				Required.Add(One.Name);
			}
		}
		Description.Set("arguments", Json::MakeObject({{"type", "object"}, {"properties", Properties}, {"required", Required}}));
	}
	return Description;
}

Json DescriptionsOf(const std::vector<Action>& Actions)
{
	Json List = Json::MakeArray();
	for (const Action& One : Actions)
	{
		List.Add(DescriptionOf(One));
	}
	return List;
}

std::string Listed(const std::vector<std::string>& Names)
{
	std::string Text;
	for (const std::string& Name : Names)
	{
		Text += (Text.empty() ? "" : ", ") + Name;
	}
	return Text;
}

std::string CheckText(const Argument& What, const Json& Value)
{
	if (!Value.Is(Json::Kind::String))
	{
		return "must be a text";
	}
	if (!What.Choices.empty() && std::find(What.Choices.begin(), What.Choices.end(), Value.AsString()) == What.Choices.end())
	{
		return "must be one of " + Listed(What.Choices);
	}
	return "";
}

std::string CheckValue(const Argument& What, const Json& Value)
{
	switch (What.Kind)
	{
	case Argument::Type::Text: return CheckText(What, Value);
	case Argument::Type::Boolean: return Value.Is(Json::Kind::Bool) ? "" : "must be true or false";
	case Argument::Type::TextList:
		if (!Value.Is(Json::Kind::Array) || Value.Items().empty())
		{
			return "must be a list with at least one text";
		}
		for (const Json& Item : Value.Items())
		{
			const std::string Wrong = CheckText(What, Item);
			if (!Wrong.empty())
			{
				return Wrong;
			}
		}
		return "";
	case Argument::Type::Stick:
		if (!Value.Is(Json::Kind::Array) || Value.Items().size() != 2)
		{
			return "must be a list of two numbers";
		}
		for (const Json& Item : Value.Items())
		{
			if (!Item.Is(Json::Kind::Number) || std::fabs(Item.AsNumber()) > 1)
			{
				return "must hold numbers from -1 to 1";
			}
		}
		return "";
	default: break;
	}
	const double Number = Value.AsNumber();
	if (!Value.Is(Json::Kind::Number))
	{
		return "must be a number";
	}
	if (What.Kind == Argument::Type::Integer && Number != std::floor(Number))
	{
		return "must be a whole number";
	}
	if (What.bLimited && (Number < What.Least || Number > What.Most))
	{
		return "must be from " + Json(What.Least).Dump() + " to " + Json(What.Most).Dump();
	}
	return "";
}

} // namespace

void Session::SetActions(std::vector<Action> Now)
{
	Actions = std::move(Now);
	bActionsChanged = true;
}

void Session::Start(const Hello& Who)
{
	Json Message = Json::MakeObject({{"op", "hello"}, {"protocol", "playtester/1"}, {"token", Who.Token}, {"game", Who.Game}});
	Message.Set("version", Who.Version);
	Message.Set("engine", Who.Engine);
	Message.Set("about", Who.About);
	Message.Set("actions", DescriptionsOf(Actions));
	Message.Set("can", TextList(Who.Can));
	Send(Message);
	bActionsChanged = false;
}

void Session::Receive(std::string_view Bytes)
{
	Input.append(Bytes);
	size_t Begin = 0;
	for (size_t End = Input.find('\n', Searched); End != std::string::npos; End = Input.find('\n', Begin))
	{
		Handle(std::string_view(Input).substr(Begin, End - Begin));
		Begin = End + 1;
	}
	Input.erase(0, Begin);
	Searched = Input.size();
	if (Input.size() > LongestMessage)
	{
		bFinished = true;
	}
}

void Session::Handle(std::string_view Line)
{
	Json Message;
	if (Line.find_first_not_of(" \t\r") == std::string_view::npos)
	{
		return;
	}
	if (!Json::Parse(Line, Message) || !Message.Is(Json::Kind::Object))
	{
		SendRefusal(Json(), "This message is not a JSON object.");
		return;
	}
	const Json* Id = Message.Find("id");
	const Json* Op = Message.Find("op");
	const std::string Name = Op ? Op->AsString() : "";
	const Json Known = Id ? *Id : Json();
	Request Wanted;
	if (Name == "refused")
	{
		const Json* Why = Message.Find("error");
		Refusal = Why && !Why->AsString().empty() ? Why->AsString() : "no reason was given";
		bFinished = true;
		return;
	}
	if (Name == "quit")
	{
		Send(Json::MakeObject({{"id", Known}, {"ok", true}}));
		bFinished = true;
		return;
	}
	if (Name == "reset")
	{
		Wanted.What = Request::Op::Reset;
		const Json* Seed = Message.Find("seed");
		if (Seed && Seed->Is(Json::Kind::Number))
		{
			const double Number = Seed->AsNumber();
			if (Number < 0 || Number > LargestSeed || Number != std::floor(Number))
			{
				SendRefusal(Known, "`seed` must be a whole number from 0 to 2147483647.");
				return;
			}
			Wanted.bSeeded = true;
			Wanted.Seed = static_cast<int>(Number);
		}
	}
	else if (Name == "act")
	{
		Wanted.What = Request::Op::Act;
		const Json* Which = Message.Find("name");
		const Json* Given = Message.Find("arguments");
		Wanted.Name = Which ? Which->AsString() : "";
		if (Given && !Given->Is(Json::Kind::Null))
		{
			Wanted.Arguments = *Given;
		}
	}
	else if (Name != "observe")
	{
		SendRefusal(Known, "Unknown op `" + Name + "`.");
		return;
	}
	const Json* Screenshot = Message.Find("screenshot");
	Wanted.bScreenshot = Screenshot && Screenshot->AsBool();
	Waiting.emplace_back(Known, std::move(Wanted));
}

bool Session::Next(Request& Out)
{
	while (!bWorking && !bFinished && !Waiting.empty())
	{
		const Json Id = Waiting.front().first;
		Request Wanted = std::move(Waiting.front().second);
		Waiting.pop_front();
		if (Wanted.What == Request::Op::Act)
		{
			// Checked only now, since the request before this one may have changed what a player can do.
			const auto Found = std::find_if(Actions.begin(), Actions.end(), [&Wanted](const Action& One) { return One.Name == Wanted.Name; });
			std::string Wrong;
			if (LastStatus != Status::Playing)
			{
				Wrong = "The game has ended. Start a new one.";
			}
			else if (Found == Actions.end())
			{
				Wrong = "There is no action `" + Wanted.Name + "` now.";
			}
			else
			{
				Wrong = CheckArguments(*Found, Wanted.Arguments);
			}
			if (!Wrong.empty())
			{
				SendRefusal(Id, Wrong);
				continue;
			}
		}
		CurrentId = Id;
		bWorking = true;
		Out = std::move(Wanted);
		return true;
	}
	return false;
}

std::string Session::CheckArguments(const Action& What, const Json& Given) const
{
	if (!Given.Is(Json::Kind::Object))
	{
		return "The arguments must be an object.";
	}
	for (const Argument& One : What.Arguments)
	{
		const Json* Value = Given.Find(One.Name);
		if (!Value)
		{
			if (One.bRequired)
			{
				return "`" + What.Name + "` needs `" + One.Name + "`.";
			}
			continue;
		}
		const std::string Wrong = CheckValue(One, *Value);
		if (!Wrong.empty())
		{
			return "`" + One.Name + "` " + Wrong + ".";
		}
	}
	return "";
}

void Session::Answer(const Observation& Seen)
{
	if (!bWorking)
	{
		return;
	}
	bWorking = false;
	LastStatus = Seen.State;
	Json Message = Json::MakeObject({{"id", CurrentId}, {"ok", true}, {"status", NameOf(Seen.State)}});
	if (!Seen.Text.empty())
	{
		Message.Set("text", Seen.Text);
	}
	if (!Seen.Events.empty())
	{
		Message.Set("events", TextList(Seen.Events));
	}
	if (!Seen.Problems.empty())
	{
		Message.Set("problems", TextList(Seen.Problems));
	}
	if (Seen.Details.Is(Json::Kind::Object))
	{
		Message.Set("state", Seen.Details);
	}
	if (Seen.Time >= 0)
	{
		Message.Set("time", Seen.Time);
	}
	if (bActionsChanged)
	{
		Message.Set("actions", DescriptionsOf(Actions));
		bActionsChanged = false;
	}
	if (!Seen.Picture.empty())
	{
		Message.Set("screenshot", EncodeBase64(reinterpret_cast<const unsigned char*>(Seen.Picture.data()), Seen.Picture.size()));
	}
	Send(Message);
}

void Session::Refuse(const std::string& Why)
{
	if (bWorking)
	{
		bWorking = false;
		SendRefusal(CurrentId, Why);
	}
}

void Session::SayBusy()
{
	if (bWorking)
	{
		Send(Json::MakeObject({{"id", CurrentId}, {"busy", true}}));
	}
}

void Session::SendRefusal(const Json& Id, const std::string& Why)
{
	Send(Json::MakeObject({{"id", Id}, {"ok", false}, {"status", NameOf(LastStatus)}, {"error", Why}}));
}

void Session::Send(const Json& Message)
{
	Output += Message.Dump();
	Output += '\n';
}

std::string Session::TakeOutput()
{
	std::string Bytes;
	Bytes.swap(Output);
	return Bytes;
}

} // namespace playtester
