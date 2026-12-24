// The hands of a player: keys, mouse and gamepad go into Slate, the same way as those of a person. So UMG menus, the older
// input system and Enhanced Input all see them.
#pragma once

#include "CoreMinimal.h"
#include "InputCoreTypes.h"

#include "Core/PlaytesterSession.h"

/** Something that the hands do in a certain frame, counted from the start of the action. */
struct FPlaytesterStep
{
	int32 Frame = 0;
	TFunction<void()> Do;
};

class FPlaytesterHands
{
public:
	/** The actions that fit every game, with the names and arguments of PROTOCOL.md. */
	static std::vector<playtester::Action> Offered();
	static bool Knows(const std::string& Name);

	/** Plans one of these actions. Returns nothing, or why it cannot be done. Frames is how long it takes. */
	FString Plan(const playtester::Request& Wanted, TArray<FPlaytesterStep>& Steps, int32& Frames);

	/** Pixels of the window for one pixel of the picture. */
	float Scale = 1.0f;

	static FString NameOf(const FKey& Key);

private:
	void PressKey(const FKey& Key, bool bDown);
	void PressButton(const FKey& Button, bool bDown, bool bDouble);
	void Move(FVector2D InPicture);
	void Push(FVector2D By);
	void Turn(float Notches);
	void Type(TCHAR Letter);
	void PushStick(const FKey& Axis, float Value);

	FVector2D Place = FVector2D::ZeroVector;
	TSet<FKey> Buttons;
	TSet<FKey> Keys;
};
