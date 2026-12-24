#include "PlaytesterSubsystem.h"

#include "Containers/Ticker.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EnhancedPlayerInput.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformProcess.h"
#include "HAL/ThreadHeartBeat.h"
#include "IImageWrapper.h"
#include "IImageWrapperModule.h"
#include "ImageUtils.h"
#include "InputAction.h"
#include "Interfaces/IPv4/IPv4Address.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/EngineVersion.h"
#include "Misc/FileHelper.h"
#include "Misc/OutputDevice.h"
#include "Misc/OutputDeviceRedirector.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Misc/ScopeLock.h"
#include "Modules/ModuleManager.h"
#include "SocketSubsystem.h"
#include "Sockets.h"
#include "Widgets/SWindow.h"

#include "Core/PlaytesterSession.h"
#include "PlaytesterHands.h"

DEFINE_LOG_CATEGORY_STATIC(LogPlaytester, Log, All);

namespace
{

constexpr double FrameSeconds = 1.0 / 60.0;
constexpr int32 LongestSide = 1280;
constexpr double ConnectSeconds = 10;
constexpr double BusyEverySeconds = 10;
constexpr int32 LongestWaitFrames = 60 * 60;
constexpr int32 MostProblems = 20;

std::string ToUtf8(const FString& Text)
{
	return std::string(TCHAR_TO_UTF8(*Text));
}

FString ToFString(const std::string& Text)
{
	return FString(UTF8_TO_TCHAR(Text.c_str()));
}

/** Collects the errors in the log, from every thread. */
class FPlaytesterLog : public FOutputDevice
{
public:
	virtual void Serialize(const TCHAR* Line, ELogVerbosity::Type Verbosity, const FName& Category) override
	{
		if ((Verbosity & ELogVerbosity::VerbosityMask) <= ELogVerbosity::Error)
		{
			FScopeLock Lock(&Guard);
			if (Lines.Num() < MostProblems)
			{
				Lines.Add(FString::Printf(TEXT("%s: %s"), *Category.ToString(), Line));
			}
		}
	}

	virtual bool CanBeUsedOnAnyThread() const override { return true; }

	TArray<FString> Take()
	{
		FScopeLock Lock(&Guard);
		return MoveTemp(Lines);
	}

private:
	FCriticalSection Guard;
	TArray<FString> Lines;
};

} // namespace

struct UPlaytesterSubsystem::FInner
{
	explicit FInner(UPlaytesterSubsystem& InOwner) : Owner(InOwner) {}

	struct FOffer
	{
		playtester::Action What;
		TFunction<void(UPlaytesterCall&)> Handler;
	};

	UPlaytesterSubsystem& Owner;
	playtester::Session Session;
	FPlaytesterHands Hands;
	FPlaytesterLog Log;
	FSocket* Socket = nullptr;
	FTSTicker::FDelegateHandle Ticker;
	FString Address;
	FString Token;
	bool bGreeted = false;
	int32 FramesSeen = 0;
	double ConnectingSince = 0;

	TArray<FOffer> Offers;
	FPlaytesterReset ResetHandler;
	FString Text;
	TArray<FString> Events;
	playtester::Json Details;
	playtester::Status Status = playtester::Status::Playing;
	int64 FramesPlayed = 0;

	// What is being done now.
	playtester::Request Current;
	TArray<FPlaytesterStep> Steps;
	int32 Frame = 0;
	int32 LastFrame = 0;
	double LastSign = 0;

	void Begin();
	void Stop();
	bool Tick();
	bool Connect();
	void Greet();
	bool Exchange();
	void WaitForWork();
	void Start();
	bool GoOn();
	void Finish();
	void SendActions();
	std::string TakePicture();
	FString DescribeInputMap() const;
	void Quit() const;
};

// ---- connecting ----

void UPlaytesterSubsystem::FInner::Begin()
{
	GLog->AddOutputDevice(&Log);
	// Every frame is one sixtieth of a second for the game, however long it takes to draw. So a slow machine plays the same
	// game as a fast one.
	FApp::SetUseFixedTimeStep(true);
	FApp::SetFixedDeltaTime(FrameSeconds);
	ConnectingSince = FPlatformTime::Seconds();
	Ticker = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateLambda([this](float) { return Tick(); }));
	SendActions();
}

void UPlaytesterSubsystem::FInner::Stop()
{
	if (Ticker.IsValid())
	{
		FTSTicker::GetCoreTicker().RemoveTicker(Ticker);
		Ticker.Reset();
		GLog->RemoveOutputDevice(&Log);
		FApp::SetUseFixedTimeStep(false);
	}
	if (Socket)
	{
		Socket->Close();
		ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM)->DestroySocket(Socket);
		Socket = nullptr;
	}
}

bool UPlaytesterSubsystem::FInner::Connect()
{
	ISocketSubsystem* Sockets = ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM);
	FString Host;
	FString Port;
	FIPv4Address Ip;
	if (!Address.Split(TEXT(":"), &Host, &Port) || !FIPv4Address::Parse(Host == TEXT("localhost") ? TEXT("127.0.0.1") : Host, Ip))
	{
		return false;
	}
	const TSharedRef<FInternetAddr> Where = Sockets->CreateInternetAddr();
	Where->SetIp(Ip.Value);
	Where->SetPort(FCString::Atoi(*Port));
	Socket = Sockets->CreateSocket(NAME_Stream, TEXT("playtester"), false);
	if (!Socket || !Socket->Connect(*Where))
	{
		if (Socket)
		{
			Sockets->DestroySocket(Socket);
			Socket = nullptr;
		}
		return false;
	}
	Socket->SetNonBlocking(true);
	Socket->SetNoDelay(true);
	return true;
}

/** Sends and receives what there is. False if the tester is gone. */
bool UPlaytesterSubsystem::FInner::Exchange()
{
	const std::string Output = Session.TakeOutput();
	const uint8* Data = reinterpret_cast<const uint8*>(Output.data());
	for (int32 Left = static_cast<int32>(Output.size()); Left > 0;)
	{
		int32 Sent = 0;
		if (Socket->Send(Data, Left, Sent))
		{
			Data += Sent;
			Left -= Sent;
		}
		else if (ISocketSubsystem::Get(PLATFORM_SOCKETSUBSYSTEM)->GetLastErrorCode() == SE_EWOULDBLOCK)
		{
			Socket->Wait(ESocketWaitConditions::WaitForWrite, FTimespan::FromMilliseconds(100));
		}
		else
		{
			return false;
		}
	}
	uint8 Room[16384];
	int32 Count = 0;
	// Recv says false when the other side has closed, and true with no bytes when there is nothing yet.
	while (Socket->Recv(Room, sizeof Room, Count))
	{
		if (Count == 0)
		{
			return true;
		}
		Session.Receive(std::string_view(reinterpret_cast<const char*>(Room), static_cast<size_t>(Count)));
	}
	return false;
}

void UPlaytesterSubsystem::FInner::Greet()
{
	playtester::Hello Who;
	Who.Token = ToUtf8(Token);
	Who.Game = ToUtf8(FApp::GetProjectName());
	Who.Engine = "unreal " + ToUtf8(FEngineVersion::Current().ToString(EVersionComponent::Patch));
	const FString Controls = Offers.Num() == 0 || Owner.bKeepControls ? DescribeInputMap() : FString();
	Who.About = ToUtf8(Owner.About + (Owner.About.IsEmpty() || Controls.IsEmpty() ? TEXT("") : TEXT("\n\n")) + Controls);
	Who.Can = {"state"};
	if (FApp::CanEverRender())
	{
		Who.Can.push_back("screenshot");
	}
	if (ResetHandler.IsBound())
	{
		Who.Can.push_back("reset");
		Who.Can.push_back("seed");
	}
	Session.Start(Who);
	bGreeted = true;
}

// ---- each frame ----

bool UPlaytesterSubsystem::FInner::Tick()
{
	if (!Socket && !Connect())
	{
		if (FPlatformTime::Seconds() - ConnectingSince > ConnectSeconds)
		{
			UE_LOG(LogPlaytester, Error, TEXT("playtester does not answer at %s."), *Address);
			Quit();
			return false;
		}
		return true;
	}
	if (!bGreeted)
	{
		// The first level must run, and must have been drawn once.
		const UWorld* World = Owner.GetGameInstance()->GetWorld();
		FramesSeen = World && World->HasBegunPlay() ? FramesSeen + 1 : 0;
		if (FramesSeen < 5)
		{
			return true;
		}
		Greet();
	}
	if (Session.IsWorking())
	{
		++FramesPlayed;
		if (GoOn())
		{
			return true;
		}
		Finish();
	}
	WaitForWork();
	return !Session.IsFinished();
}

/**
 * The game stands still while the player thinks, because its main thread waits here. Physics, timers, animations and sound that
 * the game starts all wait with it, and since each frame has a fixed length, nothing has to be made up for afterwards.
 */
void UPlaytesterSubsystem::FInner::WaitForWork()
{
	FSlowHeartBeatScope NoAlarm; // or the engine takes the wait for a hang
	while (!Session.IsWorking())
	{
		if (!Exchange() || Session.IsFinished())
		{
			if (!Session.RefusedBecause().empty())
			{
				UE_LOG(LogPlaytester, Error, TEXT("playtester refused this game: %s"), *ToFString(Session.RefusedBecause()));
			}
			Quit();
			return;
		}
		if (Session.Next(Current))
		{
			Start();
		}
		else
		{
			Socket->Wait(ESocketWaitConditions::WaitForRead, FTimespan::FromMilliseconds(20));
		}
	}
}

void UPlaytesterSubsystem::FInner::Start()
{
	Steps.Reset();
	Frame = 0;
	LastFrame = 0;
	LastSign = FPlatformTime::Seconds();
	Owner.CurrentCall = nullptr;
	if (Current.What == playtester::Request::Op::Observe)
	{
		Finish();
		return;
	}
	const int32 Settling = FMath::Max(2, FMath::RoundToInt32(Owner.SettleSeconds * 60));
	if (Current.What == playtester::Request::Op::Reset)
	{
		Status = playtester::Status::Playing;
		Events.Reset();
		FramesPlayed = 0;
		ResetHandler.ExecuteIfBound(Current.bSeeded ? Current.Seed : FMath::Rand());
		LastFrame = Settling;
		return;
	}
	for (const FOffer& Offer : Offers)
	{
		if (Offer.What.Name == Current.Name)
		{
			UPlaytesterCall* Call = NewObject<UPlaytesterCall>(&Owner);
			Owner.CurrentCall = Call;
			for (const playtester::Json::Member& Given : Current.Arguments.Members())
			{
				const FString Name = ToFString(Given.first);
				Call->Texts.Add(Name, Given.second.Is(playtester::Json::Kind::String) ? ToFString(Given.second.AsString()) : ToFString(Given.second.Dump()));
				Call->Numbers.Add(Name, Given.second.AsNumber());
				Call->Truths.Add(Name, Given.second.AsBool());
			}
			const TFunction<void(UPlaytesterCall&)> Handler = Offer.Handler; // The handler may change the list.
			Handler(*Call);
			if (Call->bRefused)
			{
				Session.Refuse(ToUtf8(Call->Said));
				return;
			}
			LastFrame = Settling;
			return;
		}
	}
	const FString Wrong = Hands.Plan(Current, Steps, LastFrame);
	if (!Wrong.IsEmpty())
	{
		Session.Refuse(ToUtf8(Wrong));
		return;
	}
	LastFrame += Current.Name == "wait" ? 0 : Settling;
	for (const FPlaytesterStep& Step : Steps)
	{
		if (Step.Frame == 0)
		{
			Step.Do();
		}
	}
}

/** One more frame of the action. False when it is done. */
bool UPlaytesterSubsystem::FInner::GoOn()
{
	++Frame;
	for (const FPlaytesterStep& Step : Steps)
	{
		if (Step.Frame == Frame)
		{
			Step.Do();
		}
	}
	const double Now = FPlatformTime::Seconds();
	if (Now - LastSign > BusyEverySeconds)
	{
		LastSign = Now;
		Session.SayBusy();
		if (!Exchange())
		{
			Quit();
		}
	}
	if (Owner.CurrentCall && Owner.CurrentCall->bWaiting && Frame < LongestWaitFrames)
	{
		LastFrame = Frame + FMath::Max(2, FMath::RoundToInt32(Owner.SettleSeconds * 60));
		return true;
	}
	return Frame < LastFrame;
}

void UPlaytesterSubsystem::FInner::Finish()
{
	if (Owner.CurrentCall && Owner.CurrentCall->bRefused)
	{
		Session.Refuse(ToUtf8(Owner.CurrentCall->Said));
		return;
	}
	playtester::Observation Seen;
	Seen.State = Status;
	Seen.Text = ToUtf8(Text);
	if (Owner.CurrentCall && !Owner.CurrentCall->Said.IsEmpty())
	{
		Seen.Events.push_back(ToUtf8(Owner.CurrentCall->Said));
	}
	for (const FString& Event : Events)
	{
		Seen.Events.push_back(ToUtf8(Event));
	}
	Events.Reset();
	for (const FString& Problem : Log.Take())
	{
		Seen.Problems.push_back(ToUtf8(Problem));
	}
	Seen.Details = Details;
	Seen.Time = static_cast<double>(FramesPlayed) * FrameSeconds;
	if (Current.bScreenshot)
	{
		Seen.Picture = TakePicture();
	}
	Owner.CurrentCall = nullptr;
	Session.Answer(Seen);
}

void UPlaytesterSubsystem::FInner::SendActions()
{
	std::vector<playtester::Action> Now;
	for (const FOffer& Offer : Offers)
	{
		Now.push_back(Offer.What);
	}
	if (Offers.Num() == 0 || Owner.bKeepControls)
	{
		for (playtester::Action& General : FPlaytesterHands::Offered())
		{
			const bool bTaken = Offers.ContainsByPredicate([&General](const FOffer& Offer) { return Offer.What.Name == General.Name; });
			if (!bTaken)
			{
				Now.push_back(MoveTemp(General));
			}
		}
	}
	Session.SetActions(MoveTemp(Now));
}

// ---- what the player sees ----

/** The window with everything on it, menus included, as a JPEG. Nothing if this program draws nothing. */
std::string UPlaytesterSubsystem::FInner::TakePicture()
{
	const TSharedPtr<SWindow> Window = GEngine && GEngine->GameViewport ? GEngine->GameViewport->GetWindow() : nullptr;
	TArray<FColor> Pixels;
	FIntVector Size(0, 0, 0);
	if (!FApp::CanEverRender() || !Window || !FSlateApplication::Get().TakeScreenshot(Window.ToSharedRef(), Pixels, Size) || Size.X <= 0 || Size.Y <= 0)
	{
		return std::string();
	}
	const int32 Longest = FMath::Max(Size.X, Size.Y);
	Hands.Scale = 1.0f;
	if (Longest > LongestSide)
	{
		const int32 Width = FMath::Max(1, Size.X * LongestSide / Longest);
		const int32 Height = FMath::Max(1, Size.Y * LongestSide / Longest);
		TArray<FColor> Smaller;
		Smaller.SetNumUninitialized(Width * Height);
		FImageUtils::ImageResize(Size.X, Size.Y, Pixels, Width, Height, Smaller, false);
		Hands.Scale = static_cast<float>(Size.X) / Width;
		Pixels = MoveTemp(Smaller);
		Size = FIntVector(Width, Height, 0);
	}
	IImageWrapperModule& Wrappers = FModuleManager::LoadModuleChecked<IImageWrapperModule>(TEXT("ImageWrapper"));
	const TSharedPtr<IImageWrapper> Jpeg = Wrappers.CreateImageWrapper(EImageFormat::JPEG);
	if (!Jpeg || !Jpeg->SetRaw(Pixels.GetData(), Pixels.Num() * sizeof(FColor), Size.X, Size.Y, ERGBFormat::BGRA, 8))
	{
		return std::string();
	}
	const TArray64<uint8> Packed = Jpeg->GetCompressed(85);
	return std::string(reinterpret_cast<const char*>(Packed.GetData()), static_cast<size_t>(Packed.Num()));
}

/** The keys that the game itself listens to now, by the names of its input actions. */
FString UPlaytesterSubsystem::FInner::DescribeInputMap() const
{
	const APlayerController* Player = Owner.GetGameInstance()->GetFirstLocalPlayerController();
	const UEnhancedPlayerInput* Input = Player ? Cast<UEnhancedPlayerInput>(Player->PlayerInput) : nullptr;
	TMap<FString, FString> KeysOf;
	if (Input)
	{
		for (const FEnhancedActionKeyMapping& Mapping : Input->GetEnhancedActionMappings())
		{
			if (Mapping.Action && Mapping.Key.IsValid() && !Mapping.Key.IsGamepadKey())
			{
				FString& Keys = KeysOf.FindOrAdd(Mapping.Action->GetName());
				Keys += (Keys.IsEmpty() ? TEXT("") : TEXT(", ")) + FPlaytesterHands::NameOf(Mapping.Key);
			}
		}
	}
	FString Lines;
	for (const TPair<FString, FString>& One : KeysOf)
	{
		Lines += FString::Printf(TEXT("%s- %s: %s"), Lines.IsEmpty() ? TEXT("The game listens to these keys:\n") : TEXT("\n"), *One.Key, *One.Value);
	}
	return Lines;
}

void UPlaytesterSubsystem::FInner::Quit() const
{
	UKismetSystemLibrary::QuitGame(Owner.GetGameInstance(), nullptr, EQuitPreference::Quit, true);
}

// ---- the subsystem ----

UPlaytesterSubsystem::UPlaytesterSubsystem() = default;
UPlaytesterSubsystem::~UPlaytesterSubsystem() = default;

void UPlaytesterSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	FString Address = FPlatformMisc::GetEnvironmentVariable(TEXT("PLAYTESTER_ADDRESS"));
	FString Token = FPlatformMisc::GetEnvironmentVariable(TEXT("PLAYTESTER_TOKEN"));
	FParse::Value(FCommandLine::Get(), TEXT("PlaytesterAddress="), Address);
	FParse::Value(FCommandLine::Get(), TEXT("PlaytesterToken="), Token);
	if (Address.IsEmpty())
	{
		return;
	}
	Inner = MakeUnique<FInner>(*this);
	Inner->Address = Address;
	Inner->Token = Token;
	Inner->Begin();
}

void UPlaytesterSubsystem::Deinitialize()
{
	if (Inner)
	{
		Inner->Stop();
		Inner.Reset();
	}
	Super::Deinitialize();
}

void UPlaytesterSubsystem::ConnectToListener()
{
	const FString Path = FPaths::Combine(FPaths::ProjectDir(), TEXT(".playtester"), TEXT("connect.json"));
	FString Written;
	playtester::Json Found;
	if (!FFileHelper::LoadFileToString(Written, *Path) || !playtester::Json::Parse(ToUtf8(Written), Found) || !Found.Find("address") || !Found.Find("token"))
	{
		UE_LOG(LogPlaytester, Error, TEXT("Nobody is waiting. Start `playtester play --listen` first. (No %s)"), *Path);
		return;
	}
	if (Inner)
	{
		Inner->Stop();
	}
	Inner = MakeUnique<FInner>(*this);
	Inner->Address = ToFString(Found.Find("address")->AsString());
	Inner->Token = ToFString(Found.Find("token")->AsString());
	Inner->Begin();
}

static FAutoConsoleCommandWithWorld ConnectCommand(TEXT("Playtester.Connect"),
	TEXT("Lets a waiting `playtester play --listen` play the game that runs in the editor."),
	FConsoleCommandWithWorldDelegate::CreateLambda([](UWorld* World)
	{
		UGameInstance* Game = World ? World->GetGameInstance() : nullptr;
		if (UPlaytesterSubsystem* Subsystem = Game ? Game->GetSubsystem<UPlaytesterSubsystem>() : nullptr)
		{
			Subsystem->ConnectToListener();
		}
	}));

bool UPlaytesterSubsystem::IsPlaytesting() const
{
	return Inner.IsValid();
}

void UPlaytesterSubsystem::OfferAction(const FString& Name, const FString& Description, const TArray<FPlaytesterArgument>& Arguments, FPlaytesterAction Handler)
{
	OfferAction(Name, Description, Arguments, TFunction<void(UPlaytesterCall&)>([Handler](UPlaytesterCall& Call) { Handler.ExecuteIfBound(&Call); }));
}

void UPlaytesterSubsystem::OfferAction(const FString& Name, const FString& Description, const TArray<FPlaytesterArgument>& Arguments, TFunction<void(UPlaytesterCall&)> Handler)
{
	if (!Inner)
	{
		return;
	}
	FInner::FOffer Offer;
	Offer.What.Name = ToUtf8(Name);
	Offer.What.Description = ToUtf8(Description);
	Offer.Handler = MoveTemp(Handler);
	for (const FPlaytesterArgument& One : Arguments)
	{
		playtester::Argument Made;
		Made.Name = ToUtf8(One.Name);
		Made.Description = ToUtf8(One.Description);
		Made.bRequired = One.bRequired;
		Made.bLimited = One.bLimited;
		Made.Least = One.Least;
		Made.Most = One.Most;
		switch (One.Type)
		{
		case EPlaytesterArgument::Number: Made.Kind = playtester::Argument::Type::Number; break;
		case EPlaytesterArgument::Integer: Made.Kind = playtester::Argument::Type::Integer; break;
		case EPlaytesterArgument::Boolean: Made.Kind = playtester::Argument::Type::Boolean; break;
		default: Made.Kind = playtester::Argument::Type::Text; break;
		}
		for (const FString& Choice : One.Choices)
		{
			Made.Choices.push_back(ToUtf8(Choice));
		}
		Offer.What.Arguments.push_back(MoveTemp(Made));
	}
	Inner->Offers.RemoveAll([&Offer](const FInner::FOffer& Old) { return Old.What.Name == Offer.What.Name; });
	Inner->Offers.Add(MoveTemp(Offer));
	Inner->SendActions();
}

void UPlaytesterSubsystem::WithdrawAction(const FString& Name)
{
	if (Inner)
	{
		const std::string Wanted = ToUtf8(Name);
		Inner->Offers.RemoveAll([&Wanted](const FInner::FOffer& Old) { return Old.What.Name == Wanted; });
		Inner->SendActions();
	}
}

void UPlaytesterSubsystem::SetText(const FString& Text)
{
	if (Inner)
	{
		Inner->Text = Text;
	}
}

void UPlaytesterSubsystem::AddEvent(const FString& Sentence)
{
	if (Inner && !Sentence.IsEmpty())
	{
		Inner->Events.Add(Sentence);
	}
}

void UPlaytesterSubsystem::SetState(const FString& Name, const FString& Value)
{
	if (Inner)
	{
		Inner->Details.Set(ToUtf8(Name), ToUtf8(Value));
	}
}

void UPlaytesterSubsystem::Won(const FString& Sentence)
{
	AddEvent(Sentence);
	if (Inner)
	{
		Inner->Status = playtester::Status::Won;
	}
}

void UPlaytesterSubsystem::Lost(const FString& Sentence)
{
	AddEvent(Sentence);
	if (Inner)
	{
		Inner->Status = playtester::Status::Lost;
	}
}

void UPlaytesterSubsystem::Over(const FString& Sentence)
{
	AddEvent(Sentence);
	if (Inner)
	{
		Inner->Status = playtester::Status::Over;
	}
}

void UPlaytesterSubsystem::OnReset(FPlaytesterReset Handler)
{
	if (Inner)
	{
		Inner->ResetHandler = Handler;
	}
}

// ---- a call ----

FString UPlaytesterCall::GetText(const FString& Argument) const
{
	return Texts.FindRef(Argument);
}

double UPlaytesterCall::GetNumber(const FString& Argument) const
{
	return Numbers.FindRef(Argument);
}

int32 UPlaytesterCall::GetInteger(const FString& Argument) const
{
	return FMath::RoundToInt32(Numbers.FindRef(Argument));
}

bool UPlaytesterCall::GetBoolean(const FString& Argument) const
{
	return Truths.FindRef(Argument);
}

void UPlaytesterCall::Done(const FString& WhatHappened)
{
	Said = WhatHappened;
	bWaiting = false;
}

void UPlaytesterCall::Refuse(const FString& Why)
{
	Said = Why.IsEmpty() ? FString(TEXT("That is not possible now.")) : Why;
	bRefused = true;
	bWaiting = false;
}

void UPlaytesterCall::Wait()
{
	bWaiting = true;
}
