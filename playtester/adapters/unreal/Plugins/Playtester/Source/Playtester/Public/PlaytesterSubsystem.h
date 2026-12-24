// What a game can tell playtester. Everything here also works in Blueprints: `Get PlaytesterSubsystem`, then `Offer Action`.
// Nothing is needed for a first playtest, and nothing happens in a game that playtester did not start.
#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Templates/UniquePtr.h"

#include "PlaytesterSubsystem.generated.h"

UENUM(BlueprintType)
enum class EPlaytesterArgument : uint8
{
	Text,
	Number,
	Integer,
	Boolean
};

/** One thing that a player must or can say about an action, such as a direction. */
USTRUCT(BlueprintType)
struct PLAYTESTER_API FPlaytesterArgument
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Playtester")
	FString Name;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Playtester")
	EPlaytesterArgument Type = EPlaytesterArgument::Text;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Playtester")
	FString Description;

	/** For a text: nothing else is accepted. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Playtester")
	TArray<FString> Choices;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Playtester")
	bool bRequired = true;

	/** Whether a number must be from Least to Most. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Playtester")
	bool bLimited = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Playtester", meta = (EditCondition = "bLimited"))
	double Least = 0;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Playtester", meta = (EditCondition = "bLimited"))
	double Most = 0;
};

/** A player does one of your actions. Read what they said, do it, and answer if you like. */
UCLASS(BlueprintType)
class PLAYTESTER_API UPlaytesterCall : public UObject
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintPure, Category = "Playtester")
	FString GetText(const FString& Argument) const;

	UFUNCTION(BlueprintPure, Category = "Playtester")
	double GetNumber(const FString& Argument) const;

	UFUNCTION(BlueprintPure, Category = "Playtester")
	int32 GetInteger(const FString& Argument) const;

	UFUNCTION(BlueprintPure, Category = "Playtester")
	bool GetBoolean(const FString& Argument) const;

	/** What happened, in a sentence for the player. */
	UFUNCTION(BlueprintCallable, Category = "Playtester")
	void Done(const FString& WhatHappened = TEXT(""));

	/** It cannot be done now, and nothing was changed. Say why, for the player. */
	UFUNCTION(BlueprintCallable, Category = "Playtester")
	void Refuse(const FString& Why);

	/** The action takes a while: the game goes on until you call Done, for at most a minute. */
	UFUNCTION(BlueprintCallable, Category = "Playtester")
	void Wait();

private:
	friend class UPlaytesterSubsystem;

	TMap<FString, FString> Texts;
	TMap<FString, double> Numbers;
	TMap<FString, bool> Truths;
	FString Said;
	bool bRefused = false;
	bool bWaiting = false;
};

DECLARE_DYNAMIC_DELEGATE_OneParam(FPlaytesterAction, UPlaytesterCall*, Call);
DECLARE_DYNAMIC_DELEGATE_OneParam(FPlaytesterReset, int32, Seed);

UCLASS()
class PLAYTESTER_API UPlaytesterSubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	UPlaytesterSubsystem();
	virtual ~UPlaytesterSubsystem() override;

	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	/** What a new player reads first: the goal and the controls. Set it when the first level begins. */
	UPROPERTY(BlueprintReadWrite, Category = "Playtester")
	FString About;

	/** Seconds of game time that go on after an action, before the player sees the result. */
	UPROPERTY(BlueprintReadWrite, Category = "Playtester")
	float SettleSeconds = 0.1f;

	/** Your own actions replace keys, mouse and gamepad. Set this to keep both. */
	UPROPERTY(BlueprintReadWrite, Category = "Playtester")
	bool bKeepControls = false;

	/** Whether playtester started this game. */
	UFUNCTION(BlueprintPure, Category = "Playtester")
	bool IsPlaytesting() const;

	/** Something that a player can do now. The same name again replaces the old one. */
	UFUNCTION(BlueprintCallable, Category = "Playtester", meta = (AutoCreateRefTerm = "Arguments"))
	void OfferAction(const FString& Name, const FString& Description, const TArray<FPlaytesterArgument>& Arguments, FPlaytesterAction Handler);

	/** For C++: the same with a lambda. */
	void OfferAction(const FString& Name, const FString& Description, const TArray<FPlaytesterArgument>& Arguments, TFunction<void(UPlaytesterCall&)> Handler);

	/** The player cannot do this any more. */
	UFUNCTION(BlueprintCallable, Category = "Playtester")
	void WithdrawAction(const FString& Name);

	/** What the player can know now, in words. It stays until you set another one. */
	UFUNCTION(BlueprintCallable, Category = "Playtester")
	void SetText(const FString& Text);

	/** Something that just happened, in a short sentence. */
	UFUNCTION(BlueprintCallable, Category = "Playtester")
	void AddEvent(const FString& Sentence);

	/** For you and the report. The player never sees it. */
	UFUNCTION(BlueprintCallable, Category = "Playtester")
	void SetState(const FString& Name, const FString& Value);

	UFUNCTION(BlueprintCallable, Category = "Playtester")
	void Won(const FString& Sentence = TEXT(""));

	UFUNCTION(BlueprintCallable, Category = "Playtester")
	void Lost(const FString& Sentence = TEXT(""));

	/** The game has ended, neither won nor lost. */
	UFUNCTION(BlueprintCallable, Category = "Playtester")
	void Over(const FString& Sentence = TEXT(""));

	/** Starts the game again without a restart of the program. Without this, playtester restarts the program. */
	UFUNCTION(BlueprintCallable, Category = "Playtester")
	void OnReset(FPlaytesterReset Handler);

	/** Connects to a waiting `playtester play --listen`. For the console command Playtester.Connect in the editor. */
	void ConnectToListener();

private:
	struct FInner;
	TUniquePtr<FInner> Inner;

	UPROPERTY()
	TObjectPtr<UPlaytesterCall> CurrentCall;
};
