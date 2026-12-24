// JSON for the playtester protocol, in plain C++17 without Unreal, exceptions or RTTI, so that it can be tested anywhere.
#pragma once

#include <string>
#include <string_view>
#include <utility>
#include <vector>

namespace playtester
{

class Json
{
public:
	enum class Kind { Null, Bool, Number, String, Array, Object };
	using Member = std::pair<std::string, Json>;

	Json() = default;
	Json(bool Value) : What(Kind::Bool), Truth(Value) {}
	Json(double Value) : What(Kind::Number), Amount(Value) {}
	Json(int Value) : What(Kind::Number), Amount(Value) {}
	Json(std::string Value) : What(Kind::String), Letters(std::move(Value)) {}
	Json(const char* Value) : What(Kind::String), Letters(Value) {}

	static Json MakeArray(std::vector<Json> Items = {});
	static Json MakeObject(std::vector<Member> Members = {});

	Kind GetKind() const { return What; }
	bool Is(Kind Wanted) const { return What == Wanted; }

	bool AsBool(bool Otherwise = false) const { return What == Kind::Bool ? Truth : Otherwise; }
	double AsNumber(double Otherwise = 0) const { return What == Kind::Number ? Amount : Otherwise; }
	const std::string& AsString() const { return Letters; }
	const std::vector<Json>& Items() const { return Elements; }
	const std::vector<Member>& Members() const { return Fields; }

	// The member with this name, or nothing. Of two with the same name, the last one counts.
	const Json* Find(std::string_view Name) const;
	// Sets a member of an object, or adds it.
	void Set(std::string Name, Json Value);
	void Add(Json Value) { Elements.push_back(std::move(Value)); }

	// One line without any line break in it.
	std::string Dump() const;
	// False if the text is not JSON. Then Out is not changed.
	static bool Parse(std::string_view Text, Json& Out);

private:
	void DumpTo(std::string& Out) const;

	Kind What = Kind::Null;
	bool Truth = false;
	double Amount = 0;
	std::string Letters;
	std::vector<Json> Elements;
	std::vector<Member> Fields;
};

std::string EncodeBase64(const unsigned char* Data, size_t Size);

} // namespace playtester
