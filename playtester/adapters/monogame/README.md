# Playtest a MonoGame game

An agent plays your game like a new player: it sees the screen, and has a keyboard, a mouse and a gamepad. Your game stands still
while it thinks. You need MonoGame 3.8 and .NET 6 or later.

## Your first playtest

In the folder of your `.csproj` or `.sln`:

```bash
uv tool install "cooperative-game-evals-forever[claude] @ git+https://github.com/playGlutamate/cooperative_game_evals_forever#subdirectory=playtester"
playtester init
playtester doctor
playtester run --agent random           # random buttons, no account. Then without --agent, for a model
```

`init` copies the folder `Playtester` into your project and changes one line:

```csharp
Playtester.MonoGamePlaytest.Run(game);    // was: game.Run();
```

That is all. Your code still asks `Keyboard.GetState()`, and gets the agent's keys while an agent plays. When you start the game
yourself, or ship it, the line does the same as `game.Run()`: no connection is opened, and the real keyboard is read.

## Better reports: name your actions

With pictures and keys alone, much of a playtest goes into finding the controls. A few lines in `Program.cs` change that. Take only
those that you want:

```csharp
Playtester.MonoGamePlaytest.Run(game, play =>
{
    play.About = "Catch every firefly before the sun rises. Arrow keys walk, space shines.";
    play.Text = () => $"{game.Caught} caught, {game.SecondsLeft:0} seconds left.";
    play.Status = () => game.Won ? GameStatus.Won : game.Lost ? GameStatus.Lost : GameStatus.Playing;
    play.OnReset(seed => game.Restart(seed ?? 1));

    play.Keys("jump", "Jump over a gap", 0.1, "space");
    play.Action("walk", "Walk for some seconds", said => play.Press(said.Number("seconds"), said.Text("direction")),
        Arg.Choice("direction", "Where to", "left", "right"), Arg.Number("seconds", null, 0.1, 4));
    play.Action("buy", "Buy a thing from the shop", said =>
    {
        if (!game.Shop.Has(said.Text("thing"))) throw Playtest.CannotDo("The shop does not have that.");
        game.Shop.Buy(said.Text("thing"));
    }, Arg.Text("thing"));
});
```

This needs `using Playtester;` at the top of the file.

| | |
|---|---|
| `About` | What a player reads first: the goal and the controls |
| `Text` | What a player can know now, in words. Never a secret: the agent reads it |
| `Status` | `Playing`, `Won`, `Lost` or `Over` |
| `State` | Anything that you want to see in the report. The agent does not see it |
| `OnReset` | How to start again. Without it, the program is started again, which takes longer |
| `Action` | Something a player can do. Afterwards the game runs on for 0.25 seconds. `.Lasts(2)` changes that, and `.Until(() => !hero.IsWalking)` waits until something is over |
| `Keys` | An action that holds keys down for some seconds |
| `Available` | The names of the actions that work now, in a menu for example |
| `Controls` | `true`: keyboard, mouse and gamepad as well as your actions. `false`: never. If you say nothing, only a game without actions has them |
| `Event("...")` | Tells the player what just happened |

`example/` in [the repository](https://github.com/playglutamate/cooperative_game_evals_forever/tree/main/playtester/adapters/monogame/example)
is a whole small game. Its `Program.cs` holds everything about the playtest.

## Several players

One agent plays each of them. Say how they play in `playtester.toml` or on the command line: `co-op` if they win together, `multi` if
each plays for themselves.

**On one screen**, on one keyboard or in turns. Name the players, and say what each one knows:

```csharp
play.Players("red", "blue");
play.TextFor = who => game.Describe(who);
play.StatusFor = who => game.HasWon(who) ? GameStatus.Won : game.Ended ? GameStatus.Lost : GameStatus.Playing;
play.Keys("jump", "Jump", 0.1, who => new[] { who == "red" ? "w" : "up" });
play.Action("play_card", "Play a card", said => game.Play(said.Player, said.Whole("card")), Arg.Whole("card"));
play.Turn = () => new[] { game.WhoseTurn };    // only for a game with turns
```

Without `Turn`, all begin their actions at the same moment and time passes once. If the screen shows what only one of them may know, set
`play.Pictures = false`. `EventFor(player, "...")` tells one player only.

**With a server and one program for each player**, name both in `playtester.toml`:

```toml
[game]
server = "./build/YourServer"
command = "./build/YourGame"
players = ["red", "blue"]
```

Each program can ask `Playtest.PlayerName` and `Playtest.Seat` who it is, and join by itself.

## In a container, or on a server

A container keeps the game apart from your machine, and has a screen where a server has none. Build a version that brings its own
.NET, and name it in `playtester.toml`:

```bash
dotnet publish YourGame.csproj -c Release -r linux-x64 --self-contained -o build
```

```toml
[game]
engine = "monogame"
command = ["./build/YourGame"]
```

Then `playtester run --container`. Without a container, a Linux server needs `xvfb-run -a` before the command.

## If something does not work

| You see | Do |
|---|---|
| The report says that the game did not ask for the keyboard | The folder `Playtester` must be in the project whose code reads the input. Code that writes `Microsoft.Xna.Framework.Input.Keyboard` in full, or a `using` inside a namespace, goes past the adapter. So does a library that reads the keys itself |
| `no frame yet` in the log | `Update` in your game must call `base.Update(gameTime)` |
| `no picture yet` in the log | `Draw` in your game must call `base.Draw(gameTime)`. Put it last: what is drawn after it is not in the picture |
| `global using` is an error | The project is for an older .NET. Add `<LangVersion>10</LangVersion>` to it |
| `init` did not change the line | Your game starts in a way of its own. Write `Playtester.MonoGamePlaytest.Run(game)` where you call `game.Run()` |
| Two playtests with the same seed differ | Something in the game reads `DateTime.Now`, `Stopwatch` or an unseeded `Random`. Use the `gameTime` of `Update` |

Good to know:

- Each update stands for `TargetElapsedTime`, however long your computer needs. So the game may run faster or slower than usual to the eye.
- It is silent while an agent plays.
- Touch screens (`TouchPanel`) are not supported. If your game also listens to the mouse, the agent uses that.
- The agent's gamepad is plugged in when it first uses it, because many games stop listening to the keyboard when they find one.

## What was tried

On Linux with software OpenGL, .NET 8 and .NET 10, and MonoGame 3.8.4 and 3.8.6: the example, MonoGame's own templates "Cross-Platform
Desktop Application" and "2D StartKit", every control, and a restart. Not tried: Windows, macOS, `WindowsDX`, FNA and KNI. The members
of MonoGame that the adapter needs are the same in 3.8.0 to 3.8.6 and in `WindowsDX`.

## For a coding agent that sets this up

1. Run `playtester init --yes`, then `playtester doctor`. Do what it says until its first line starts with `ready`.
2. Read the class that extends `Game`. Find how it is won and lost, how it starts again, and what the player does.
3. In `Program.cs`, fill in `About`, `Text`, `Status`, `OnReset` and up to eight actions, as shown above. Make fields of the game
   `public` or `internal` where you need to read them, and change nothing else in the game.
4. Build. Then `playtester run --agent random`. Success: the last line names a report. Read its `problems` first.
5. Never put into `Text` what a player cannot see. Never edit the other files in `Playtester`: `playtester init --replace` updates them.
