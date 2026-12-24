#include "PlaytesterHands.h"

#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Framework/Application/SlateApplication.h"
#include "Input/Events.h"
#include "Widgets/SWindow.h"

using playtester::Action;
using playtester::Argument;
using playtester::Json;

namespace
{

constexpr int32 FramesPerSecond = 60;

const TMap<FString, FKey>& NamedKeys()
{
	static const TMap<FString, FKey> Names = {
		{TEXT("up"), EKeys::Up}, {TEXT("down"), EKeys::Down}, {TEXT("left"), EKeys::Left}, {TEXT("right"), EKeys::Right},
		{TEXT("space"), EKeys::SpaceBar}, {TEXT("enter"), EKeys::Enter}, {TEXT("escape"), EKeys::Escape}, {TEXT("tab"), EKeys::Tab},
		{TEXT("backspace"), EKeys::BackSpace}, {TEXT("delete"), EKeys::Delete}, {TEXT("insert"), EKeys::Insert},
		{TEXT("home"), EKeys::Home}, {TEXT("end"), EKeys::End}, {TEXT("page_up"), EKeys::PageUp}, {TEXT("page_down"), EKeys::PageDown},
		{TEXT("shift"), EKeys::LeftShift}, {TEXT("ctrl"), EKeys::LeftControl}, {TEXT("alt"), EKeys::LeftAlt},
		{TEXT("right_shift"), EKeys::RightShift}, {TEXT("right_ctrl"), EKeys::RightControl}, {TEXT("right_alt"), EKeys::RightAlt},
		{TEXT("0"), EKeys::Zero}, {TEXT("1"), EKeys::One}, {TEXT("2"), EKeys::Two}, {TEXT("3"), EKeys::Three}, {TEXT("4"), EKeys::Four},
		{TEXT("5"), EKeys::Five}, {TEXT("6"), EKeys::Six}, {TEXT("7"), EKeys::Seven}, {TEXT("8"), EKeys::Eight}, {TEXT("9"), EKeys::Nine},
		{TEXT("-"), EKeys::Hyphen}, {TEXT("="), EKeys::Equals}, {TEXT(","), EKeys::Comma}, {TEXT("."), EKeys::Period},
		{TEXT("/"), EKeys::Slash}, {TEXT(";"), EKeys::Semicolon}, {TEXT("`"), EKeys::Tilde}, {TEXT("["), EKeys::LeftBracket},
		{TEXT("]"), EKeys::RightBracket}, {TEXT("\\"), EKeys::Backslash}, {TEXT("'"), EKeys::Apostrophe},
	};
	return Names;
}

const TMap<FString, FKey>& NamedPadButtons()
{
	static const TMap<FString, FKey> Names = {
		{TEXT("a"), EKeys::Gamepad_FaceButton_Bottom}, {TEXT("b"), EKeys::Gamepad_FaceButton_Right},
		{TEXT("x"), EKeys::Gamepad_FaceButton_Left}, {TEXT("y"), EKeys::Gamepad_FaceButton_Top},
		{TEXT("lb"), EKeys::Gamepad_LeftShoulder}, {TEXT("rb"), EKeys::Gamepad_RightShoulder},
		{TEXT("lt"), EKeys::Gamepad_LeftTrigger}, {TEXT("rt"), EKeys::Gamepad_RightTrigger},
		{TEXT("back"), EKeys::Gamepad_Special_Left}, {TEXT("start"), EKeys::Gamepad_Special_Right},
		{TEXT("left_stick"), EKeys::Gamepad_LeftThumbstick}, {TEXT("right_stick"), EKeys::Gamepad_RightThumbstick},
		{TEXT("dpad_up"), EKeys::Gamepad_DPad_Up}, {TEXT("dpad_down"), EKeys::Gamepad_DPad_Down},
		{TEXT("dpad_left"), EKeys::Gamepad_DPad_Left}, {TEXT("dpad_right"), EKeys::Gamepad_DPad_Right},
	};
	return Names;
}

FString ToFString(const std::string& Text)
{
	return FString(UTF8_TO_TCHAR(Text.c_str()));
}

/** The key with this name, or an invalid one. */
FKey FindKey(const FString& Name)
{
	if (const FKey* Named = NamedKeys().Find(Name))
	{
		return *Named;
	}
	// The letters, and f1 to f12, have the same names in Unreal, but for the capital letter.
	const FKey Key(*Name.ToUpper());
	const bool bLetter = Name.Len() == 1 && Name[0] >= TEXT('a') && Name[0] <= TEXT('z');
	return (bLetter || (Name.Len() <= 3 && Name.StartsWith(TEXT("f")))) && Key.IsValid() ? Key : EKeys::Invalid;
}

FKey MouseButton(const Json& Arguments)
{
	const Json* Button = Arguments.Find("button");
	const std::string Name = Button ? Button->AsString() : "left";
	return Name == "right" ? EKeys::RightMouseButton : Name == "middle" ? EKeys::MiddleMouseButton : EKeys::LeftMouseButton;
}

double NumberIn(const Json& Arguments, const char* Name, double Otherwise)
{
	const Json* Value = Arguments.Find(Name);
	return Value ? Value->AsNumber(Otherwise) : Otherwise;
}

FVector2D PlaceIn(const Json& Arguments, const char* X, const char* Y)
{
	return FVector2D(NumberIn(Arguments, X, 0), NumberIn(Arguments, Y, 0));
}

Argument Describe(const char* Name, Argument::Type Kind, const char* Description, bool bRequired)
{
	Argument Made;
	Made.Name = Name;
	Made.Kind = Kind;
	Made.Description = Description;
	Made.bRequired = bRequired;
	return Made;
}

Argument DescribeSeconds(const char* Description, double Most, bool bRequired)
{
	Argument Made = Describe("seconds", Argument::Type::Number, Description, bRequired);
	Made.bLimited = true;
	Made.Most = Most;
	return Made;
}

Argument DescribePlace(const char* Name, bool bAcross)
{
	Argument Made = Describe(Name, Argument::Type::Number, bAcross ? "Pixels from the left edge of the picture" : "Pixels from the top edge of the picture", true);
	Made.Format = bAcross ? "screen-x" : "screen-y";
	return Made;
}

Argument DescribeButton()
{
	Argument Made = Describe("button", Argument::Type::Text, "The left one if left out", false);
	Made.Choices = {"left", "right", "middle"};
	return Made;
}

Argument DescribeStick(const char* Name, const char* Description)
{
	return Describe(Name, Argument::Type::Stick, Description, false);
}

FModifierKeysState ModifiersFor(const TSet<FKey>& Keys)
{
	return FModifierKeysState(Keys.Contains(EKeys::LeftShift), Keys.Contains(EKeys::RightShift), Keys.Contains(EKeys::LeftControl),
		Keys.Contains(EKeys::RightControl), Keys.Contains(EKeys::LeftAlt), Keys.Contains(EKeys::RightAlt), false, false, false);
}

TSharedPtr<SWindow> GameWindow()
{
	return GEngine && GEngine->GameViewport ? GEngine->GameViewport->GetWindow() : nullptr;
}

} // namespace

std::vector<Action> FPlaytesterHands::Offered()
{
	Argument Keys = Describe("keys", Argument::Type::TextList, "Held together. a to z, 0 to 9, up, down, left, right, space, enter, escape, shift, ctrl, f1 ...", true);
	Argument PadButtons = Describe("buttons", Argument::Type::TextList, "Held together", false);
	for (const TPair<FString, FKey>& Button : NamedPadButtons())
	{
		PadButtons.Choices.push_back(TCHAR_TO_UTF8(*Button.Key));
	}
	const Argument Held = DescribeSeconds("How long it is held, in game time. 0.1 if left out", 10, false);
	return {
		{"press", "Hold keys together, then let them go", {Keys, Held}},
		{"click", "Click at a place in the picture",
			{DescribePlace("x", true), DescribePlace("y", false), DescribeButton(), Describe("double", Argument::Type::Boolean, "Twice", false), Held}},
		{"move_mouse", "Move the mouse to a place, without a click", {DescribePlace("x", true), DescribePlace("y", false)}},
		{"look", "Push the mouse by a number of pixels, to turn the view",
			{Describe("right", Argument::Type::Number, "Negative is left", true), Describe("down", Argument::Type::Number, "Negative is up", true)}},
		{"drag", "Press the mouse button at one place, move, and let it go at another",
			{DescribePlace("x", true), DescribePlace("y", false), DescribePlace("to_x", true), DescribePlace("to_y", false), DescribeButton(),
				DescribeSeconds("How long the movement takes. 0.3 if left out", 10, false)}},
		{"scroll", "Turn the mouse wheel at a place",
			{DescribePlace("x", true), DescribePlace("y", false), Describe("down", Argument::Type::Number, "Notches. Negative is up", true)}},
		{"type_text", "Type a text on the keyboard", {Describe("text", Argument::Type::Text, "", true)}},
		{"gamepad", "Hold buttons and sticks of a gamepad, then let them go",
			{PadButtons, DescribeStick("left", "The left stick, [x, y] from -1 to 1. Up is +1"),
				DescribeStick("right", "The right stick, [x, y] from -1 to 1. Up is +1"), Held}},
		{"wait", "Let the game go on without touching anything", {DescribeSeconds("Game time", 60, true)}},
	};
}

bool FPlaytesterHands::Knows(const std::string& Name)
{
	for (const Action& One : Offered())
	{
		if (One.Name == Name)
		{
			return true;
		}
	}
	return false;
}

FString FPlaytesterHands::NameOf(const FKey& Key)
{
	if (const FString* Name = NamedKeys().FindKey(Key))
	{
		return *Name;
	}
	const FString Own = Key.GetFName().ToString();
	return Own.Len() <= 3 ? Own.ToLower() : Own;
}

FString FPlaytesterHands::Plan(const playtester::Request& Wanted, TArray<FPlaytesterStep>& Steps, int32& Frames)
{
	const Json& Given = Wanted.Arguments;
	const auto At = [&Steps](int32 Frame, TFunction<void()> Do) { Steps.Add({Frame, MoveTemp(Do)}); };
	const auto InFrames = [&Given](double Otherwise)
	{ return FMath::Max(1, FMath::RoundToInt32(NumberIn(Given, "seconds", Otherwise) * FramesPerSecond)); };

	if (Wanted.Name == "press")
	{
		Frames = InFrames(0.1);
		for (const Json& Item : Given.Find("keys")->Items())
		{
			const FKey Key = FindKey(ToFString(Item.AsString()));
			if (Key == EKeys::Invalid)
			{
				return FString::Printf(TEXT("There is no key `%s`."), *ToFString(Item.AsString()));
			}
			At(0, [this, Key] { PressKey(Key, true); });
			At(Frames, [this, Key] { PressKey(Key, false); });
		}
	}
	else if (Wanted.Name == "click")
	{
		const FVector2D Where = PlaceIn(Given, "x", "y");
		const FKey Button = MouseButton(Given);
		const int32 Held = InFrames(0.1);
		// The game must see the mouse arrive before it sees the click.
		At(0, [this, Where] { Move(Where); });
		At(2, [this, Button] { PressButton(Button, true, false); });
		At(2 + Held, [this, Button] { PressButton(Button, false, false); });
		Frames = 2 + Held;
		const Json* Double = Given.Find("double");
		if (Double && Double->AsBool())
		{
			At(Frames + 3, [this, Button] { PressButton(Button, true, true); });
			At(Frames + 6, [this, Button] { PressButton(Button, false, false); });
			Frames += 6;
		}
	}
	else if (Wanted.Name == "move_mouse")
	{
		At(0, [this, Where = PlaceIn(Given, "x", "y")] { Move(Where); });
		Frames = 2;
	}
	else if (Wanted.Name == "look")
	{
		constexpr int32 Parts = 10;
		const FVector2D By = PlaceIn(Given, "right", "down") / Parts;
		for (int32 Part = 0; Part < Parts; ++Part)
		{
			At(Part, [this, By] { Push(By); });
		}
		Frames = Parts;
	}
	else if (Wanted.Name == "drag")
	{
		const FVector2D From = PlaceIn(Given, "x", "y");
		const FVector2D To = PlaceIn(Given, "to_x", "to_y");
		const FKey Button = MouseButton(Given);
		const int32 Moving = InFrames(0.3);
		At(0, [this, From] { Move(From); });
		At(2, [this, Button] { PressButton(Button, true, false); });
		for (int32 Part = 1; Part <= Moving; ++Part)
		{
			At(3 + Part, [this, Where = FMath::Lerp(From, To, double(Part) / Moving)] { Move(Where); });
		}
		Frames = Moving + 6;
		At(Frames, [this, Button] { PressButton(Button, false, false); });
	}
	else if (Wanted.Name == "scroll")
	{
		At(0, [this, Where = PlaceIn(Given, "x", "y")] { Move(Where); });
		At(2, [this, Notches = NumberIn(Given, "down", 0)] { Turn(static_cast<float>(-Notches)); });
		Frames = 3;
	}
	else if (Wanted.Name == "type_text")
	{
		const FString Text = ToFString(Given.Find("text")->AsString());
		for (int32 Index = 0; Index < Text.Len(); ++Index)
		{
			At(Index * 2, [this, Letter = Text[Index]] { Type(Letter); });
		}
		Frames = FMath::Max(1, Text.Len() * 2);
	}
	else if (Wanted.Name == "gamepad")
	{
		Frames = InFrames(0.1);
		if (const Json* Names = Given.Find("buttons"))
		{
			for (const Json& Item : Names->Items())
			{
				const FKey Button = NamedPadButtons().FindRef(ToFString(Item.AsString()));
				At(0, [this, Button] { PressKey(Button, true); });
				At(Frames, [this, Button] { PressKey(Button, false); });
			}
		}
		struct FAxis
		{
			const char* Stick;
			size_t Index;
			FKey Key;
		};
		const FAxis Axes[] = {{"left", 0, EKeys::Gamepad_LeftX}, {"left", 1, EKeys::Gamepad_LeftY},
			{"right", 0, EKeys::Gamepad_RightX}, {"right", 1, EKeys::Gamepad_RightY}};
		for (const FAxis& Axis : Axes)
		{
			const Json* Stick = Given.Find(Axis.Stick);
			const float Value = Stick ? static_cast<float>(Stick->Items()[Axis.Index].AsNumber()) : 0.0f;
			if (Value != 0)
			{
				// A stick is asked for its place again and again, not only when it moves.
				for (int32 Frame = 0; Frame < Frames; ++Frame)
				{
					At(Frame, [this, Key = Axis.Key, Value] { PushStick(Key, Value); });
				}
				At(Frames, [this, Key = Axis.Key] { PushStick(Key, 0); });
			}
		}
	}
	else
	{
		Frames = InFrames(1);
	}
	return FString();
}

void FPlaytesterHands::PressKey(const FKey& Key, bool bDown)
{
	const uint32* Code = nullptr;
	const uint32* Letter = nullptr;
	FInputKeyManager::Get().GetCodesFromKey(Key, Code, Letter);
	if (bDown)
	{
		Keys.Add(Key);
	}
	const FKeyEvent Event(Key, ModifiersFor(Keys), 0, false, Letter ? *Letter : 0, Code ? *Code : 0);
	FSlateApplication& Slate = FSlateApplication::Get();
	if (bDown)
	{
		Slate.ProcessKeyDownEvent(Event);
	}
	else
	{
		Keys.Remove(Key);
		Slate.ProcessKeyUpEvent(Event);
	}
}

void FPlaytesterHands::Type(TCHAR Letter)
{
	FSlateApplication::Get().ProcessKeyCharEvent(FCharacterEvent(Letter, FModifierKeysState(), 0, false));
}

void FPlaytesterHands::PushStick(const FKey& Axis, float Value)
{
	FSlateApplication::Get().ProcessAnalogInputEvent(FAnalogInputEvent(Axis, FModifierKeysState(), 0, false, 0, 0, Value));
}

void FPlaytesterHands::Move(FVector2D InPicture)
{
	const TSharedPtr<SWindow> Window = GameWindow();
	if (!Window)
	{
		return;
	}
	const FSlateRect Inside = Window->GetClientRectInScreen();
	const FVector2D Before = Place;
	Place = FVector2D(Inside.Left, Inside.Top) + InPicture * Scale;
	FSlateApplication& Slate = FSlateApplication::Get();
	Slate.SetCursorPos(Place);
	Slate.ProcessMouseMoveEvent(FPointerEvent(0, Place, Before, Buttons, EKeys::Invalid, 0, ModifiersFor(Keys)));
}

void FPlaytesterHands::Push(FVector2D By)
{
	FSlateApplication::Get().ProcessMouseMoveEvent(FPointerEvent(0, Place, Place, By, Buttons, ModifiersFor(Keys)));
}

void FPlaytesterHands::PressButton(const FKey& Button, bool bDown, bool bDouble)
{
	FSlateApplication& Slate = FSlateApplication::Get();
	if (bDown)
	{
		Buttons.Add(Button);
	}
	else
	{
		Buttons.Remove(Button);
	}
	const FPointerEvent Event(0, Place, Place, Buttons, Button, 0, ModifiersFor(Keys));
	const TSharedPtr<SWindow> Window = GameWindow();
	const TSharedPtr<FGenericWindow> Native = Window ? Window->GetNativeWindow() : nullptr;
	if (bDouble)
	{
		Slate.ProcessMouseButtonDoubleClickEvent(Native, Event);
	}
	else if (bDown)
	{
		Slate.ProcessMouseButtonDownEvent(Native, Event);
	}
	else
	{
		Slate.ProcessMouseButtonUpEvent(Event);
	}
}

void FPlaytesterHands::Turn(float Notches)
{
	FSlateApplication::Get().ProcessMouseWheelOrGestureEvent(
		FPointerEvent(0, Place, Place, Buttons, EKeys::Invalid, Notches, ModifiersFor(Keys)), nullptr);
}
