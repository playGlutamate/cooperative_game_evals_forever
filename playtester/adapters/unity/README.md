# Playtest a Unity game

An agent plays your game like a new player: it sees the screen, and has a keyboard, a mouse and a gamepad. Your game stands still
while it thinks. For Unity 2021.3 to Unity 6, with the older Input Manager, the newer Input System (1.3 or later),
or both.

> **Not yet tried in Unity itself.** Unity needs a licence, so it does not run where this was written. [What was tried and what was
> not](#what-was-tried) is below, with a checklist of ten minutes. If you have Unity, you may be the first.

## Your first playtest

In the folder of your project, the one that holds `Assets`:

```bash
uv tool install "cooperative-game-evals-forever[claude] @ git+https://github.com/playGlutamate/cooperative_game_evals_forever#subdirectory=playtester"
playtester init
```

`init` copies one package into `Packages/`. No scene and no script changes. If your scripts are in assembly definitions that read
`Input`, one reference is added to each, and `init` shows it first. Then choose:

**In the open editor**, without a build:

```bash
playtester play --listen
```

In Unity, choose the menu **Playtester > Connect and Play**. The game starts and pauses. Each action that you type in the terminal lets
it run on for a moment.

**By itself**, as for an agent. Close the editor first. The game is built with your own Unity into `.playtester/build`. That takes minutes
the first time, and later only after a change:

```bash
playtester doctor
playtester run --agent random           # random buttons, no account. Then without --agent, for a model
```

The scenes are those of your build settings, the first one first.

## Better reports: name your actions

With pictures and keys alone, much of a playtest goes into finding the controls. Without code: put the component **Playtester > Playtest
Setup** on any object of your first scene, and fill in what the game is about, keys with a name, and methods to call.

With code you can say more. One script anywhere in `Assets`; no object needs it:

```csharp
using Playtester;
using UnityEngine;

static class MyPlaytest
{
    [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
    static void Begin() => UnityPlaytest.Describe(play =>
    {
        play.About = "Catch every firefly before the sun rises. Arrow keys walk, space shines.";
        play.Text = () => $"{Game.Caught} caught, {Game.SecondsLeft:0} seconds left.";
        play.Status = () => Game.Won ? GameStatus.Won : Game.Lost ? GameStatus.Lost : GameStatus.Playing;
        play.OnReset(UnityPlaytest.LoadFirstScene);

        play.Keys("jump", "Jump over a gap", 0.1, "space");
        play.Action("walk", "Walk for some seconds", said => play.Press(said.Number("seconds"), said.Text("direction")),
            Arg.Choice("direction", "Where to", "left", "right"), Arg.Number("seconds", null, 0.1, 4));
        play.Action("end_turn", "End your turn", () => Game.EndTurn()).Until(() => Game.IsMyTurn);
    });
}
```

`Game` stands for your own classes. The functions run while the game plays, so they may look for objects then. Scripts in an assembly
definition need `Playtester` in its references for this.

| | |
|---|---|
| `About` | What a player reads first: the goal and the controls |
| `Text` | What a player can know now, in words. Never a secret: the agent reads it. Without it, the agent gets the texts and buttons of your UI (uGUI, TextMeshPro) with their places |
| `Status` | `Playing`, `Won`, `Lost` or `Over` |
| `State` | Anything that you want to see in the report. The agent does not see it |
| `OnReset` | How to start again. Without it, the program is started again, which takes longer and is always right. `LoadFirstScene` is enough if your game keeps nothing in static fields or `DontDestroyOnLoad` |
| `Action` | Something a player can do. Afterwards the game runs on for 0.25 seconds. `.Lasts(2)` changes that, and `.Until(() => !hero.IsWalking)` waits until something is over. If it cannot be done: `throw Playtest.CannotDo("There is a wall.");` |
| `Keys` | An action that holds keys down for some seconds |
| `Available` | The names of the actions that work now, in a menu for example |
| `Controls` | `true`: keyboard, mouse and gamepad as well as your actions. If you say nothing, only a game without actions has them |
| `Event("...")` | Tells the player what just happened |

Errors and exceptions of your scripts go into the report by themselves, with file and line.

An example: in the Package Manager, choose Playtester, then Samples, and import **Fireflies**. Open its scene and press Play.

## Several players

One agent plays each of them. Say how they play in `playtester.toml` or on the command line: `co-op` if they win together, `multi` if
each plays for themselves.

**On one screen**, on one keyboard or in turns. Name the players, and say what each one knows:

```csharp
play.Players("red", "blue");
play.TextFor = who => Game.Describe(who);
play.StatusFor = who => Game.HasWon(who) ? GameStatus.Won : Game.Ended ? GameStatus.Lost : GameStatus.Playing;
play.Keys("jump", "Jump", 0.1, who => new[] { who == "red" ? "w" : "up" });
play.Action("play_card", "Play a card", said => Game.Play(said.Player, said.Whole("card")), Arg.Whole("card"));
play.Turn = () => new[] { Game.WhoseTurn };    // only for a game with turns
```

Without `Turn`, all begin their actions at the same moment and time passes once. If the screen shows what only one of them may know, set
`play.Pictures = false`. `EventFor(player, "...")` tells one player only.

**With a server and one program for each player**, name both in `playtester.toml`:

```toml
[game]
server = "./Builds/Linux/YourGame.x86_64 -batchmode -nographics -yourServerFlag"
command = "./Builds/Linux/YourGame.x86_64"
players = ["red", "blue"]
```

Each program can ask `Playtest.PlayerName` and `Playtest.Seat` who it is, and join by itself.

## Other ways to install

In the Package Manager, choose *Add package from git URL*:
`https://github.com/playglutamate/cooperative_game_evals_forever.git?path=/playtester/adapters/unity/package`. The repository is large,
so `playtester init` is quicker. To remove the package, delete `Packages/com.playglutamate.playtester`.

In a container (`playtester run --container`) or on a server you need a Linux build: add Linux Build Support to your Unity in Unity Hub.

## How it works, and what does not

- **In a build that you ship, the package does nothing.** It starts only if the variable `PLAYTESTER_ADDRESS` is set. To leave it out
  altogether, remove the package.
- **Older input**: scripts that say `Input.GetKey` get an `Input` of ours with the same members, because it is in no namespace and C# looks
  there first. It passes everything on to Unity while no agent plays. `Jump` and `Horizontal` mean what your project's Input Manager says.
  Not heard: `UnityEngine.Input` in full, and compiled plugins. To switch it off: the scripting define `PLAYTESTER_KEEP_INPUT`.
- **Newer Input System**: the agent's keyboard, mouse and gamepad are devices like yours. Nothing changes.
- **Time**: each frame stands for 1/60 second. `Time.unscaledTime`, `Time.realtimeSinceStartup` and `DateTime.Now` go on while the agent
  thinks. An animation or a timer that uses them jumps.
- Clicks work on uGUI, on `OnMouseDown` (older input), and wherever your scripts ask for the mouse. UI Toolkit should work with the newer
  Input System. Touch is not supported: let the game listen to the mouse as well.
- WebGL builds have no sockets. Playtest them as a web page: `playtester init --screen <address>`.

## What was tried

| | |
|---|---|
| Tried on Linux | The part without Unity: the protocol, actions, controls, pictures, time. The same code runs in the [MonoGame adapter](https://github.com/playglutamate/cooperative_game_evals_forever/blob/main/playtester/adapters/monogame/README.md), in real games |
| Tried in a stand-in for Unity that we wrote | That the package compiles as C# 9 with the references of its assembly definitions, in five kinds of project, and that a playtest runs from start to end: both inputs, uGUI, scenes, errors, the example, and two players at once or in turns. It shows mistakes in our code. It cannot show where we are wrong about Unity |
| Confirmed by a web search of Unity's documentation, not by opening it | `Time.captureDeltaTime` and what it leaves alone, coroutines in batch mode, `AlwaysLinkAssembly`, `BackgroundBehavior.IgnoreFocus`, `KeyboardState`, `inputOverride`, git addresses with `?path=`. The other members that we use are from memory |
| **Not tried** | Unity itself, every version. The build from the command line, IL2CPP, the menu in the editor, the sample's scene, installing from a git address, macOS, Windows |

### The checklist, for somebody who has Unity

About ten minutes, in a copy of a project. Tell us which line failed, with the Console's first error:
[open an issue](https://github.com/playglutamate/cooperative_game_evals_forever/issues).

1. `playtester init`, then open the project. The Console shows no error, and the menu **Playtester** is there.
2. Press Play. The game plays as always with your own keyboard and mouse.
3. Stop. `playtester play --listen` in a terminal, then **Playtester > Connect and Play**. The terminal says that the game has started, and the
   editor's pause button is on.
4. Type `press space`, or another key of your game. The game does it and pauses again.
5. Type `wait 1`. The game goes on for about a second. Then wait half a minute and type `wait 0.1`: nothing has jumped.
6. Click a button of your game with `click X Y`: X and Y are pixels of the picture, from its top left corner.
7. Close the editor. `playtester doctor`. After the build, its first line is `ready`.
8. `playtester run --agent random --max-actions 20`. The pictures in the report are the right way up, and not black.
9. If you ship with IL2CPP: set it in Player Settings, and repeat 7.
10. Import the sample Fireflies, open its scene, and press Play.

### Where to look first, if it does not compile

These members we could not compare with Unity's documentation. If one of them is wrong, the Console names the file:

| File in `Runtime/` or `Editor/` | What we are not sure of |
|---|---|
| `Input/Input.cs` | Each member of `UnityEngine.Input` that is passed on, most of all `gyro`, `compass`, `location`, `imeCompositionMode` |
| `InputSystem/InputSystemDevices.cs` | `MouseState.WithButton`, `GamepadState.WithButton`, `QueueStateEvent`, `QueueTextEvent`, and the names and order in `Key` and `GamepadButton` |
| `UI/ScreenReader.cs` | `ProcessEvent` and `ForceLabelUpdate` of `TMP_InputField`; `Resources.FindObjectsOfTypeAll` for texts in a scene |
| `Runner.cs` | `ReadPixels` with `GetRawTextureData` (is the picture the right way up?), `logMessageReceivedThreaded`, `developerConsoleVisible` |
| `MouseMessages.cs` | `Physics.Raycast` and `Physics2D.GetRayIntersection` with these arguments, `Camera.eventMask` |
| `PlaytestBuild.cs` | `IsBuildTargetSupported`, `BuildPlayerOptions`, `BuildReport.summary` |
| the `.asmdef` files | That Unity ignores the reference to `Unity.TextMeshPro` in a project without it |

What compiles and can still be wrong: whether `Input` without a namespace wins over `UnityEngine.Input` in all your scripts, whether the
editor's pause holds the game between two actions, and the hand-written scene of the sample.

## For a coding agent that sets this up

1. Run `playtester init --yes` in the folder that holds `Assets`.
2. Find how the game is won and lost, how it starts again, and what the player does. Write `Assets/Playtest/MyPlaytest.cs` as shown above:
   `About`, `Text`, `Status`, `OnReset` and up to eight actions. Change nothing else in the game.
3. If the game's scripts are in an assembly definition, put `MyPlaytest.cs` into the same folder and add `Playtester` to its references.
4. `playtester doctor` builds the game, which can be silent for many minutes: give it a long time limit. The editor must be closed, so ask the
   person first. A compile error is shown with its file and line.
5. `playtester run --agent random`. Success: the last line names a report. Read its `problems` first.
6. Never put into `Text` what a player cannot see. Never edit files in `Packages/com.playglutamate.playtester`.
