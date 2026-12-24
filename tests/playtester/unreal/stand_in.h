// A stand-in for the parts of Unreal's interface that the plugin uses. See stand_in.py: it proves nothing about Unreal.
#pragma once

#include <cmath>
#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <string>
#include <utility>
#include <vector>

using int32 = int32_t;
using int64 = int64_t;
using uint8 = uint8_t;
using uint32 = uint32_t;
using TCHAR = char16_t;
#define TEXT(Text) u##Text
#define UENUM(...)
#define USTRUCT(...)
#define UCLASS(...)
#define UPROPERTY(...)
#define UFUNCTION(...)
#define UMETA(...)
#define GENERATED_BODY(...)
#define PLAYTESTER_API
#define DEFINE_LOG_CATEGORY_STATIC(Name, ...) struct Name {}
#define UE_LOG(Category, Verbosity, Format, ...) FString::Printf(Format, ##__VA_ARGS__)
#define IMPLEMENT_MODULE(Class, Name) static Class Name##Module;
#define PLATFORM_SOCKETSUBSYSTEM 0
#define DECLARE_DYNAMIC_DELEGATE_OneParam(Name, Type, Param) \
	struct Name \
	{ \
		bool ExecuteIfBound(Type) const { return true; } \
		bool IsBound() const { return true; } \
	}

template <class T> std::remove_reference_t<T>&& MoveTemp(T&& Value) { return static_cast<std::remove_reference_t<T>&&>(Value); }
template <class T> using TFunction = std::function<T>;
template <class K, class V> struct TPair { K Key; V Value; };

template <class T> struct TArray
{
	std::vector<T> In;
	int32 Num() const { return int32(In.size()); }
	int32 Add(T Item) { In.push_back(std::move(Item)); return Num() - 1; }
	void Reset() { In.clear(); }
	void SetNumUninitialized(int32 Count) { In.resize(size_t(Count)); }
	T* GetData() { return In.data(); }
	const T* GetData() const { return In.data(); }
	template <class P> int32 RemoveAll(P) { return 0; }
	template <class P> bool ContainsByPredicate(P Predicate) const { for (const T& One : In) if (Predicate(One)) return true; return false; }
	auto begin() const { return In.begin(); }
	auto end() const { return In.end(); }
};
template <class T> using TArray64 = TArray<T>;

struct FString
{
	std::u16string In;
	FString() = default;
	FString(const TCHAR* Text) : In(Text) {}
	const TCHAR* operator*() const { return In.c_str(); }
	TCHAR operator[](int32 At) const { return In[size_t(At)]; }
	int32 Len() const { return int32(In.size()); }
	bool IsEmpty() const { return In.empty(); }
	FString ToUpper() const { return *this; }
	FString ToLower() const { return *this; }
	bool StartsWith(const TCHAR*) const { return true; }
	bool Split(const TCHAR*, FString*, FString*) const { return true; }
	FString& operator+=(const FString& Other) { In += Other.In; return *this; }
	friend FString operator+(FString One, const FString& Two) { One.In += Two.In; return One; }
	friend FString operator+(FString One, const TCHAR* Two) { One.In += Two; return One; }
	friend FString operator+(const TCHAR* One, const FString& Two) { return FString(One) + Two; }
	friend bool operator==(const FString& One, const FString& Two) { return One.In == Two.In; }
	friend bool operator==(const FString& One, const TCHAR* Two) { return One.In == Two; }
	friend bool operator<(const FString& One, const FString& Two) { return One.In < Two.In; }
	template <class... A> static FString Printf(const TCHAR*, A...) { return {}; }
};
inline std::string ToNarrow(const TCHAR*) { return {}; }
inline std::u16string ToWide(const char*) { return {}; }
#define TCHAR_TO_UTF8(Text) ToNarrow(Text).c_str()
#define UTF8_TO_TCHAR(Text) ToWide(Text).c_str()
struct FCString { static int32 Atoi(const TCHAR*) { return 0; } };
struct FName { FName() = default; explicit FName(const TCHAR*) {} FString ToString() const { return {}; } };
static const FName NAME_Stream;

struct FKey
{
	int32 In = 0;
	FKey() = default;
	explicit FKey(const TCHAR*) {}
	bool IsValid() const { return true; }
	bool IsGamepadKey() const { return false; }
	FName GetFName() const { return {}; }
	friend bool operator==(const FKey& One, const FKey& Two) { return One.In == Two.In; }
	friend bool operator<(const FKey& One, const FKey& Two) { return One.In < Two.In; }
};
struct EKeys
{
	static inline const FKey Invalid, Up, Down, Left, Right, SpaceBar, Enter, Escape, Tab, BackSpace, Delete, Insert, Home, End, PageUp, PageDown,
		LeftShift, LeftControl, LeftAlt, RightShift, RightControl, RightAlt, Zero, One, Two, Three, Four, Five, Six, Seven, Eight, Nine, Hyphen,
		Equals, Comma, Period, Slash, Semicolon, Tilde, LeftBracket, RightBracket, Backslash, Apostrophe, LeftMouseButton, RightMouseButton,
		MiddleMouseButton, Gamepad_FaceButton_Bottom, Gamepad_FaceButton_Right, Gamepad_FaceButton_Left, Gamepad_FaceButton_Top,
		Gamepad_LeftShoulder, Gamepad_RightShoulder, Gamepad_LeftTrigger, Gamepad_RightTrigger, Gamepad_Special_Left, Gamepad_Special_Right,
		Gamepad_LeftThumbstick, Gamepad_RightThumbstick, Gamepad_DPad_Up, Gamepad_DPad_Down, Gamepad_DPad_Left, Gamepad_DPad_Right,
		Gamepad_LeftX, Gamepad_LeftY, Gamepad_RightX, Gamepad_RightY;
};
struct FInputKeyManager
{
	static FInputKeyManager& Get();
	void GetCodesFromKey(const FKey, const uint32*&, const uint32*&) const {}
};

template <class K, class V> struct TMap
{
	std::vector<TPair<K, V>> In;
	TMap() = default;
	TMap(std::initializer_list<TPair<K, V>> Items) : In(Items) {}
	const V* Find(const K&) const { return nullptr; }
	const K* FindKey(const V&) const { return nullptr; }
	V FindRef(const K&) const { return {}; }
	V& FindOrAdd(const K&) { return In[0].Value; }
	void Add(const K&, const V&) {}
	auto begin() const { return In.begin(); }
	auto end() const { return In.end(); }
};
template <class T> struct TSet { void Add(const T&) {} void Remove(const T&) {} bool Contains(const T&) const { return false; } };

template <class T> struct TSharedRef { T* In; T* operator->() const { return In; } T& operator*() const { return *In; } };
template <class T> struct TSharedPtr
{
	T* In = nullptr;
	TSharedPtr() = default;
	TSharedPtr(std::nullptr_t) {}
	explicit operator bool() const { return In; }
	T* operator->() const { return In; }
	TSharedRef<T> ToSharedRef() const { return {In}; }
};
template <class T> struct TObjectPtr
{
	T* In = nullptr;
	TObjectPtr() = default;
	TObjectPtr(T* Value) : In(Value) {}
	TObjectPtr(std::nullptr_t) {}
	operator T*() const { return In; }
	T* operator->() const { return In; }
};
template <class T> struct TUniquePtr : std::unique_ptr<T>
{
	using std::unique_ptr<T>::unique_ptr;
	TUniquePtr(std::unique_ptr<T>&& Other) : std::unique_ptr<T>(std::move(Other)) {}
	bool IsValid() const { return bool(*this); }
	void Reset() { this->reset(); }
};
template <class T, class... A> std::unique_ptr<T> MakeUnique(A&&... Args) { return std::make_unique<T>(std::forward<A>(Args)...); }

struct FVector2D
{
	double X = 0, Y = 0;
	FVector2D() = default;
	FVector2D(double InX, double InY) : X(InX), Y(InY) {}
	static const FVector2D ZeroVector;
	friend FVector2D operator+(FVector2D A, FVector2D B) { return {A.X + B.X, A.Y + B.Y}; }
	friend FVector2D operator*(FVector2D A, double B) { return {A.X * B, A.Y * B}; }
	friend FVector2D operator/(FVector2D A, double B) { return {A.X / B, A.Y / B}; }
};
inline const FVector2D FVector2D::ZeroVector;
struct FIntVector { int32 X, Y, Z; FIntVector(int32 A, int32 B, int32 C) : X(A), Y(B), Z(C) {} };
struct FColor { uint8 B, G, R, A; };
struct FMath
{
	template <class T> static T Max(T A, T B) { return A > B ? A : B; }
	static int32 RoundToInt32(double Value) { return int32(std::lround(Value)); }
	static int32 Rand() { return 4; }
	static FVector2D Lerp(FVector2D A, FVector2D, double) { return A; }
};

struct FSlateRect { float Left, Top, Right, Bottom; };
struct FGenericWindow {};
struct SWidget {};
struct SWindow : SWidget { FSlateRect GetClientRectInScreen() const { return {}; } TSharedPtr<FGenericWindow> GetNativeWindow() { return {}; } };
struct FModifierKeysState { FModifierKeysState() = default; FModifierKeysState(bool, bool, bool, bool, bool, bool, bool, bool, bool) {} };
struct FKeyEvent { FKeyEvent(const FKey, const FModifierKeysState&, uint32, bool, uint32, uint32) {} };
struct FAnalogInputEvent { FAnalogInputEvent(const FKey, const FModifierKeysState&, uint32, bool, uint32, uint32, float) {} };
struct FCharacterEvent { FCharacterEvent(TCHAR, const FModifierKeysState&, uint32, bool) {} };
struct FPointerEvent
{
	FPointerEvent(uint32, const FVector2D&, const FVector2D&, const TSet<FKey>&, FKey, float, const FModifierKeysState&) {}
	FPointerEvent(uint32, const FVector2D&, const FVector2D&, const FVector2D&, const TSet<FKey>&, const FModifierKeysState&) {}
};
struct FGestureEvent;
struct FSlateApplication
{
	static FSlateApplication& Get();
	void SetCursorPos(const FVector2D&) {}
	bool ProcessKeyDownEvent(const FKeyEvent&) { return true; }
	bool ProcessKeyUpEvent(const FKeyEvent&) { return true; }
	bool ProcessKeyCharEvent(const FCharacterEvent&) { return true; }
	bool ProcessAnalogInputEvent(const FAnalogInputEvent&) { return true; }
	bool ProcessMouseMoveEvent(const FPointerEvent&, bool = false) { return true; }
	bool ProcessMouseButtonDownEvent(const TSharedPtr<FGenericWindow>&, const FPointerEvent&) { return true; }
	bool ProcessMouseButtonDoubleClickEvent(const TSharedPtr<FGenericWindow>&, const FPointerEvent&) { return true; }
	bool ProcessMouseButtonUpEvent(const FPointerEvent&) { return true; }
	bool ProcessMouseWheelOrGestureEvent(const FPointerEvent&, const FPointerEvent*) { return true; }
	bool TakeScreenshot(const TSharedRef<SWindow>&, TArray<FColor>&, FIntVector&) { return true; }
};

struct UObject { virtual ~UObject() = default; FString GetName() const { return {}; } };
template <class T> T* NewObject(UObject*) { return new T; }
template <class T> T* Cast(UObject* Object) { return dynamic_cast<T*>(Object); }
struct UInputAction : UObject {};
struct FEnhancedActionKeyMapping { TObjectPtr<const UInputAction> Action; FKey Key; };
struct UPlayerInput : UObject {};
struct UEnhancedPlayerInput : UPlayerInput { const TArray<FEnhancedActionKeyMapping>& GetEnhancedActionMappings() const; };
struct APlayerController : UObject { TObjectPtr<UPlayerInput> PlayerInput; };
struct UGameInstance;
struct UWorld : UObject { bool HasBegunPlay() const { return true; } UGameInstance* GetGameInstance() const { return nullptr; } };
struct UGameInstance : UObject
{
	UWorld* GetWorld() const { return nullptr; }
	APlayerController* GetFirstLocalPlayerController(const UWorld* = nullptr) const { return nullptr; }
	template <class T> T* GetSubsystem() const { return nullptr; }
};
struct FSubsystemCollectionBase {};
struct UGameInstanceSubsystem : UObject
{
	using Super = UGameInstanceSubsystem;
	virtual void Initialize(FSubsystemCollectionBase&) {}
	virtual void Deinitialize() {}
	UGameInstance* GetGameInstance() const { return nullptr; }
};
struct UGameViewportClient : UObject { TSharedPtr<SWindow> GetWindow() { return {}; } };
struct UEngine : UObject { TObjectPtr<UGameViewportClient> GameViewport; };
extern UEngine* GEngine;
namespace EQuitPreference { enum Type { Quit, Background }; }
struct UKismetSystemLibrary { static void QuitGame(const UObject*, APlayerController*, EQuitPreference::Type, bool) {} };

struct FTimespan { static FTimespan FromMilliseconds(double) { return {}; } };
struct FTickerDelegate { template <class F> static FTickerDelegate CreateLambda(F Do) { std::function<bool(float)> Checked(Do); return {}; } };
struct FTSTicker
{
	struct FDelegateHandle { bool IsValid() const { return true; } void Reset() {} };
	static FTSTicker& GetCoreTicker();
	FDelegateHandle AddTicker(const FTickerDelegate&, float = 0) { return {}; }
	static void RemoveTicker(FDelegateHandle) {}
};
struct FApp
{
	static void SetUseFixedTimeStep(bool) {}
	static void SetFixedDeltaTime(double) {}
	static bool CanEverRender() { return true; }
	static const TCHAR* GetProjectName() { return u""; }
};
enum class EVersionComponent { Major, Minor, Patch };
struct FEngineVersion { static const FEngineVersion& Current(); FString ToString(EVersionComponent) const { return {}; } };
struct FPlatformTime { static double Seconds() { return 0; } };
struct FPlatformMisc { static FString GetEnvironmentVariable(const TCHAR*) { return {}; } };
struct FCommandLine { static const TCHAR* Get() { return u""; } };
struct FParse { static bool Value(const TCHAR*, const TCHAR*, FString&) { return true; } };
struct FPaths { static FString ProjectDir() { return {}; } template <class... A> static FString Combine(A&&...) { return {}; } };
struct FFileHelper { static bool LoadFileToString(FString&, const TCHAR*) { return true; } };
struct FSlowHeartBeatScope { FSlowHeartBeatScope() {} ~FSlowHeartBeatScope() {} };
struct FCriticalSection {};
struct FScopeLock { explicit FScopeLock(FCriticalSection*) {} ~FScopeLock() {} };
namespace ELogVerbosity { enum Type : uint8 { NoLogging, Fatal, Error, Warning, VerbosityMask = 0xf }; }
struct FOutputDevice
{
	virtual ~FOutputDevice() = default;
	virtual void Serialize(const TCHAR*, ELogVerbosity::Type, const FName&) = 0;
	virtual bool CanBeUsedOnAnyThread() const { return false; }
};
struct FOutputDeviceRedirector { void AddOutputDevice(FOutputDevice*) {} void RemoveOutputDevice(FOutputDevice*) {} };
extern FOutputDeviceRedirector* GLog;
struct FConsoleCommandWithWorldDelegate { template <class F> static FConsoleCommandWithWorldDelegate CreateLambda(F Do) { std::function<void(UWorld*)> Checked(Do); return {}; } };
struct FAutoConsoleCommandWithWorld { FAutoConsoleCommandWithWorld(const TCHAR*, const TCHAR*, const FConsoleCommandWithWorldDelegate&) {} };
struct FDefaultModuleImpl {};

struct FIPv4Address { uint32 Value = 0; static bool Parse(const FString&, FIPv4Address&) { return true; } };
struct FInternetAddr { void SetIp(uint32) {} void SetPort(int32) {} };
namespace ESocketWaitConditions { enum Type { WaitForRead, WaitForWrite }; }
enum ESocketErrors { SE_NO_ERROR, SE_EWOULDBLOCK };
struct FSocket
{
	bool Connect(const FInternetAddr&) { return true; }
	bool Close() { return true; }
	bool SetNonBlocking(bool = true) { return true; }
	bool SetNoDelay(bool = true) { return true; }
	bool Send(const uint8*, int32, int32&) { return true; }
	bool Recv(uint8*, int32, int32&) { return true; }
	bool Wait(ESocketWaitConditions::Type, FTimespan) { return true; }
};
struct ISocketSubsystem
{
	static ISocketSubsystem* Get(int32);
	TSharedRef<FInternetAddr> CreateInternetAddr() { return {}; }
	FSocket* CreateSocket(const FName&, const FString&, bool) { return nullptr; }
	void DestroySocket(FSocket*) {}
	ESocketErrors GetLastErrorCode() { return SE_NO_ERROR; }
};

struct FImageUtils { static void ImageResize(int32, int32, const TArray<FColor>&, int32, int32, TArray<FColor>&, bool) {} };
enum class EImageFormat : uint8 { PNG, JPEG };
enum class ERGBFormat : uint8 { RGBA, BGRA };
struct IImageWrapper { bool SetRaw(const void*, int64, int32, int32, ERGBFormat, int32) { return true; } TArray64<uint8> GetCompressed(int32) { return {}; } };
struct IImageWrapperModule { TSharedPtr<IImageWrapper> CreateImageWrapper(EImageFormat) { return {}; } };
struct FModuleManager { template <class T> static T& LoadModuleChecked(const TCHAR*); };
