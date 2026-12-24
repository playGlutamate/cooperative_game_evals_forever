# Playtest an Unreal 5 game

> **Not tried in Unreal yet.** This plugin was written on a machine without Unreal. The part that speaks to `playtester` is plain C++,
> and is compiled and tested. The part that calls the engine was only read by a compiler, against headers that we wrote ourselves.
> Expect a compile error or two. The [checklist](#checklist-for-somebody-who-has-unreal) below takes about half an hour, and its result is
> worth more than all our tests. **Without the plugin,** a packaged Linux build can be played on the
> [screen way](../../screen/README.md). That works with other engines, and was not tried with an Unreal build either.

An agent plays your game and tells you what was fun and what was confusing. You need no code for the first report.

## 1. Start

You need Unreal 5.3 or later, and a compiler for C++ (Visual Studio, Xcode, or Unreal's Linux toolchain), also for a project that has only
Blueprints. In the folder with your `.uproject`:

```bash
uv tool install "cooperative-game-evals-forever[claude] @ git+https://github.com/playGlutamate/cooperative_game_evals_forever#subdirectory=playtester"
playtester init
```

`init` copies the plugin to `Plugins/Playtester`. Then compile it once. Open the project in the editor and say yes when it asks to build
the missing module, or, on Linux:

```bash
"$UE_ROOT/Engine/Build/BatchFiles/Linux/Build.sh" UnrealEditor Linux Development "$PWD/MyGame.uproject"
```

A project with only Blueprints has no target of its own, so this builds the editor's. Then:

```bash
playtester doctor
```

Success: the first line is `ready`. The first start compiles shaders and can take many minutes. If Unreal is not found, set `UE_ROOT` to its
folder, the one that holds `Engine`.

## 2. Get a report

```bash
playtester run --agent random    # random buttons: finds crashes, costs nothing
playtester run                   # a model plays and says what it thinks. It asks before it starts
```

The agent sees the window with all menus, and has a keyboard, a mouse and a gamepad. It is told which keys your Enhanced Input
actions use. Every frame counts as one sixtieth of a second, and the game **stands still while the agent thinks**. Errors in the log go into
the report.

## 3. Better reports, with a few nodes

Say what the goal is, what can be done and when the game ends. In Blueprints, for example in your level: get the
`PlaytesterSubsystem`, then use its nodes. `Offer Action` has a red `Handler` pin: drag from it and choose *Create Event* or *Add Custom Event*.
In C++, with `"Playtester"` added to your `Build.cs`:

```cpp
#include "PlaytesterSubsystem.h"

void AGarden::BeginPlay()
{
	Super::BeginPlay();
	UPlaytesterSubsystem* Playtester = GetGameInstance()->GetSubsystem<UPlaytesterSubsystem>();
	Playtester->About = TEXT("Plant ten seeds before the sun rises.");
	Playtester->OfferAction(TEXT("plant"), TEXT("Plant a seed where you stand"), {}, [this](UPlaytesterCall& Call)
	{
		if (Seeds == 0)
		{
			Call.Refuse(TEXT("You have no seeds left."));
			return;
		}
		--Seeds;
		Call.Done(TEXT("You planted a seed."));
	});
}
```

These calls do nothing when nobody is playtesting, so they can stay in your game.

| Node or function | What it does |
|---|---|
| `About` | What a new player reads first. Set it when the first level begins |
| `Offer Action`, `Withdraw Action` | What a player can do now, and what no longer. Arguments have a type, choices and limits |
| `Get Text`, `Get Number`, `Get Integer`, `Get Boolean` | On the call: what the player said |
| `Done`, `Refuse` | On the call: what happened, or why it cannot be done. `Done` may be left out |
| `Wait` | On the call: the action takes a while. The game goes on until you call `Done` |
| `Set Text`, `Add Event` | What the player can know now, and what just happened, in words |
| `Won`, `Lost`, `Over` | The end, with a sentence if you like |
| `Set State` | A name and a value for you and the report. The agent never sees it |
| `On Reset` | Starts again without a restart of the program. Without it, the program is started again |
| `Keep Controls` | Keeps keys, mouse and gamepad beside your own actions. Otherwise your actions replace them |
| `Settle Seconds` | How long the game goes on after an action before the agent sees it. 0.1 |

## Good to know

- **To play a packaged build**, for example in a container or on a server, package it for Linux as below, and write
  `command = "./Packaged/Linux/MyGame.sh"` in `playtester.toml`:

  ```bash
  "$UE_ROOT/Engine/Build/BatchFiles/RunUAT.sh" BuildCookRun -project="$PWD/MyGame.uproject" -platform=Linux \
      -clientconfig=Development -build -cook -stage -pak -archive -archivedirectory="$PWD/Packaged"
  ```

- **In the editor:** run `playtester play --listen`, press Play, and type `Playtester.Connect` in the console. The editor stands still too
  while the agent thinks, since both share one thread.
- **Saved games:** the plugin does not touch them. A playtest starts with the saves that are there.
- **Without a graphics card** Unreal needs Vulkan in software, which is slow. With `-nullrhi` there are no pictures, so offer your own actions
  and `Set Text`.
- **What cannot wait:** code that reads the real clock, threads of your own, and network connections.
- **In a build that you ship** the plugin does nothing. It opens a connection only if `PLAYTESTER_ADDRESS` is set.
- **To remove it**, delete `Plugins/Playtester` and `playtester.toml`.

## Checklist for somebody who has Unreal

Use a new project from the template *Third Person*, with C++. Please tell us the version of Unreal and the first step that fails.

1. `playtester init` copies the plugin, and the project compiles. If not, the first error is what we need.
2. The game starts from the editor as before, without playtester.
3. `playtester doctor` says `ready`.
4. `playtester conformance` finds nothing to mend.
5. `playtester play "press w 1" "press space 0.1" "look 300 0" --pictures shots`: the character walked, jumped and turned.
6. The pictures show the menus of UMG too, and a click on a button hits it.
7. `playtester play "wait 1"` twice, with a minute between: animations and physics went on by one second only.
8. A Blueprint action from section 3 is offered, answers, and can refuse.
9. A packaged Linux build plays as well, and the same build without playtester opens no connection.

## For your coding agent

Paste this:

> Set up `playtester` for this Unreal game. Run `uv tool install "cooperative-game-evals-forever[claude] @ git+https://github.com/playGlutamate/cooperative_game_evals_forever#subdirectory=playtester"` and `playtester init --yes`, then compile the project
> with Unreal's `Build` script. The plugin in `Plugins/Playtester` was never tried in a real Unreal: if it does not compile, correct it there
> and tell me what you changed. Run `playtester doctor` and fix what it names until its first line is `ready`. Then read
> `Plugins/Playtester/Source/Playtester/Public/PlaytesterSubsystem.h` and offer this game's own actions, its goal and its end, in 10 to 30
> lines. Offer only what a player can do and tell only what a player can know. Run `playtester run --agent random` and show me the
> report. Ask me before you run `playtester run`: that uses my plan or credits.
