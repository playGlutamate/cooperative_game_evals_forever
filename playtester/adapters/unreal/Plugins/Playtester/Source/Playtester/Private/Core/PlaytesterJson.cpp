#include "PlaytesterJson.h"

#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>

namespace playtester
{

Json Json::MakeArray(std::vector<Json> Items)
{
	Json Made;
	Made.What = Kind::Array;
	Made.Elements = std::move(Items);
	return Made;
}

Json Json::MakeObject(std::vector<Member> Members)
{
	Json Made;
	Made.What = Kind::Object;
	Made.Fields = std::move(Members);
	return Made;
}

const Json* Json::Find(std::string_view Name) const
{
	for (auto Field = Fields.rbegin(); Field != Fields.rend(); ++Field)
	{
		if (Field->first == Name)
		{
			return &Field->second;
		}
	}
	return nullptr;
}

void Json::Set(std::string Name, Json Value)
{
	What = Kind::Object;
	for (Member& Field : Fields)
	{
		if (Field.first == Name)
		{
			Field.second = std::move(Value);
			return;
		}
	}
	Fields.emplace_back(std::move(Name), std::move(Value));
}

namespace
{

void DumpString(const std::string& Text, std::string& Out)
{
	Out += '"';
	for (const char Letter : Text)
	{
		const unsigned char Code = static_cast<unsigned char>(Letter);
		if (Letter == '"' || Letter == '\\')
		{
			Out += '\\';
			Out += Letter;
		}
		else if (Code < 0x20)
		{
			char Escaped[8];
			std::snprintf(Escaped, sizeof Escaped, "\\u%04x", static_cast<unsigned>(Code));
			Out += Escaped;
		}
		else
		{
			Out += Letter;
		}
	}
	Out += '"';
}

void DumpNumber(double Value, std::string& Out)
{
	if (!std::isfinite(Value))
	{
		Out += "null"; // JSON has no infinity
		return;
	}
	char Digits[40];
	const bool bWhole = Value == std::floor(Value) && std::fabs(Value) < 9007199254740992.0;
	std::snprintf(Digits, sizeof Digits, bWhole ? "%.0f" : "%.15g", Value);
	for (char* Letter = Digits; *Letter; ++Letter)
	{
		// The language of the machine may write a comma.
		Out += *Letter == ',' ? '.' : *Letter;
	}
}

void AppendUtf8(uint32_t Code, std::string& Out)
{
	if (Code < 0x80)
	{
		Out += static_cast<char>(Code);
	}
	else if (Code < 0x800)
	{
		Out += static_cast<char>(0xC0 | (Code >> 6));
		Out += static_cast<char>(0x80 | (Code & 0x3F));
	}
	else if (Code < 0x10000)
	{
		Out += static_cast<char>(0xE0 | (Code >> 12));
		Out += static_cast<char>(0x80 | ((Code >> 6) & 0x3F));
		Out += static_cast<char>(0x80 | (Code & 0x3F));
	}
	else
	{
		Out += static_cast<char>(0xF0 | (Code >> 18));
		Out += static_cast<char>(0x80 | ((Code >> 12) & 0x3F));
		Out += static_cast<char>(0x80 | ((Code >> 6) & 0x3F));
		Out += static_cast<char>(0x80 | (Code & 0x3F));
	}
}

class Reader
{
public:
	explicit Reader(std::string_view InText) : Text(InText) {}

	bool ReadAll(Json& Out)
	{
		if (!ReadValue(Out, 0))
		{
			return false;
		}
		SkipSpace();
		return At == Text.size();
	}

private:
	static constexpr int Deepest = 100;

	void SkipSpace()
	{
		while (At < Text.size() && (Text[At] == ' ' || Text[At] == '\t' || Text[At] == '\n' || Text[At] == '\r'))
		{
			++At;
		}
	}

	bool Take(char Wanted)
	{
		SkipSpace();
		if (At < Text.size() && Text[At] == Wanted)
		{
			++At;
			return true;
		}
		return false;
	}

	bool TakeWord(std::string_view Word)
	{
		if (Text.substr(At, Word.size()) != Word)
		{
			return false;
		}
		At += Word.size();
		return true;
	}

	bool ReadValue(Json& Out, int Depth)
	{
		SkipSpace();
		if (At >= Text.size() || Depth > Deepest)
		{
			return false;
		}
		switch (Text[At])
		{
		case '{': return ReadObject(Out, Depth);
		case '[': return ReadArray(Out, Depth);
		case '"':
		{
			std::string Letters;
			if (!ReadString(Letters))
			{
				return false;
			}
			Out = Json(std::move(Letters));
			return true;
		}
		case 't': Out = Json(true); return TakeWord("true");
		case 'f': Out = Json(false); return TakeWord("false");
		case 'n': Out = Json(); return TakeWord("null");
		default: return ReadNumber(Out);
		}
	}

	bool ReadObject(Json& Out, int Depth)
	{
		++At;
		std::vector<Json::Member> Members;
		if (!Take('}'))
		{
			do
			{
				std::string Name;
				Json Value;
				SkipSpace();
				if (At >= Text.size() || Text[At] != '"' || !ReadString(Name) || !Take(':') || !ReadValue(Value, Depth + 1))
				{
					return false;
				}
				Members.emplace_back(std::move(Name), std::move(Value));
			}
			while (Take(','));
			if (!Take('}'))
			{
				return false;
			}
		}
		Out = Json::MakeObject(std::move(Members));
		return true;
	}

	bool ReadArray(Json& Out, int Depth)
	{
		++At;
		std::vector<Json> Items;
		if (!Take(']'))
		{
			do
			{
				Json Value;
				if (!ReadValue(Value, Depth + 1))
				{
					return false;
				}
				Items.push_back(std::move(Value));
			}
			while (Take(','));
			if (!Take(']'))
			{
				return false;
			}
		}
		Out = Json::MakeArray(std::move(Items));
		return true;
	}

	bool IsDigit() const { return At < Text.size() && Text[At] >= '0' && Text[At] <= '9'; }

	bool ReadNumber(Json& Out)
	{
		// Read by hand and not with strtod, which follows the language of the machine.
		const bool bNegative = At < Text.size() && Text[At] == '-';
		At += bNegative ? 1 : 0;
		if (!IsDigit())
		{
			return false;
		}
		const bool bZero = Text[At] == '0';
		double Value = 0;
		int Power = 0;
		size_t Digits = 0;
		for (; IsDigit(); ++At, ++Digits)
		{
			Value = Value * 10 + (Text[At] - '0');
		}
		if (bZero && Digits > 1)
		{
			return false;
		}
		if (At < Text.size() && Text[At] == '.')
		{
			++At;
			if (!IsDigit())
			{
				return false;
			}
			for (; IsDigit(); ++At)
			{
				if (Value < 1e17)
				{
					Value = Value * 10 + (Text[At] - '0');
					--Power;
				}
			}
		}
		if (At < Text.size() && (Text[At] == 'e' || Text[At] == 'E'))
		{
			++At;
			const bool bSmall = At < Text.size() && Text[At] == '-';
			At += At < Text.size() && (Text[At] == '-' || Text[At] == '+') ? 1 : 0;
			if (!IsDigit())
			{
				return false;
			}
			int Exponent = 0;
			for (; IsDigit(); ++At)
			{
				Exponent = Exponent < 10000 ? Exponent * 10 + (Text[At] - '0') : Exponent;
			}
			Power += bSmall ? -Exponent : Exponent;
		}
		// Dividing by a power of ten is exact more often than multiplying by its inverse: 0.1 stays 0.1.
		Value = Power < 0 ? Value / std::pow(10.0, -Power) : Value * std::pow(10.0, Power);
		Out = Json(bNegative ? -Value : Value);
		return std::isfinite(Value);
	}

	bool ReadHex(uint32_t& Out)
	{
		if (At + 4 > Text.size())
		{
			return false;
		}
		Out = 0;
		for (int Count = 0; Count < 4; ++Count, ++At)
		{
			const char Letter = Text[At];
			const int Digit = Letter >= '0' && Letter <= '9' ? Letter - '0'
				: Letter >= 'a' && Letter <= 'f' ? Letter - 'a' + 10
				: Letter >= 'A' && Letter <= 'F' ? Letter - 'A' + 10
				: -1;
			if (Digit < 0)
			{
				return false;
			}
			Out = Out * 16 + static_cast<uint32_t>(Digit);
		}
		return true;
	}

	bool ReadString(std::string& Out)
	{
		++At;
		while (At < Text.size())
		{
			const char Letter = Text[At++];
			if (Letter == '"')
			{
				return true;
			}
			if (static_cast<unsigned char>(Letter) < 0x20)
			{
				return false;
			}
			if (Letter != '\\')
			{
				Out += Letter;
				continue;
			}
			if (At >= Text.size())
			{
				return false;
			}
			switch (Text[At++])
			{
			case '"': Out += '"'; break;
			case '\\': Out += '\\'; break;
			case '/': Out += '/'; break;
			case 'b': Out += '\b'; break;
			case 'f': Out += '\f'; break;
			case 'n': Out += '\n'; break;
			case 'r': Out += '\r'; break;
			case 't': Out += '\t'; break;
			case 'u':
			{
				uint32_t Code = 0;
				if (!ReadHex(Code))
				{
					return false;
				}
				if (Code >= 0xD800 && Code < 0xDC00 && Text.substr(At, 2) == "\\u")
				{
					uint32_t Low = 0;
					At += 2;
					if (!ReadHex(Low))
					{
						return false;
					}
					Code = Low >= 0xDC00 && Low < 0xE000 ? 0x10000 + ((Code - 0xD800) << 10) + (Low - 0xDC00) : 0xFFFD;
				}
				AppendUtf8(Code >= 0xD800 && Code < 0xE000 ? 0xFFFD : Code, Out);
				break;
			}
			default: return false;
			}
		}
		return false;
	}

	std::string_view Text;
	size_t At = 0;
};

} // namespace

void Json::DumpTo(std::string& Out) const
{
	const char* Between = "";
	switch (What)
	{
	case Kind::Null: Out += "null"; break;
	case Kind::Bool: Out += Truth ? "true" : "false"; break;
	case Kind::Number: DumpNumber(Amount, Out); break;
	case Kind::String: DumpString(Letters, Out); break;
	case Kind::Array:
		Out += '[';
		for (const Json& Element : Elements)
		{
			Out += Between;
			Element.DumpTo(Out);
			Between = ",";
		}
		Out += ']';
		break;
	case Kind::Object:
		Out += '{';
		for (const Member& Field : Fields)
		{
			Out += Between;
			DumpString(Field.first, Out);
			Out += ':';
			Field.second.DumpTo(Out);
			Between = ",";
		}
		Out += '}';
		break;
	}
}

std::string Json::Dump() const
{
	std::string Out;
	DumpTo(Out);
	return Out;
}

bool Json::Parse(std::string_view Text, Json& Out)
{
	Json Value;
	if (!Reader(Text).ReadAll(Value))
	{
		return false;
	}
	Out = std::move(Value);
	return true;
}

std::string EncodeBase64(const unsigned char* Data, size_t Size)
{
	static const char Letters[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
	std::string Out;
	Out.reserve((Size + 2) / 3 * 4);
	for (size_t At = 0; At < Size; At += 3)
	{
		const size_t Left = Size - At;
		const uint32_t Three = (uint32_t(Data[At]) << 16) | (Left > 1 ? uint32_t(Data[At + 1]) << 8 : 0) | (Left > 2 ? uint32_t(Data[At + 2]) : 0);
		Out += Letters[Three >> 18];
		Out += Letters[(Three >> 12) & 63];
		Out += Left > 1 ? Letters[(Three >> 6) & 63] : '=';
		Out += Left > 2 ? Letters[Three & 63] : '=';
	}
	return Out;
}

} // namespace playtester
