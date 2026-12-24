# Playtest a Godot 4 game

An agent plays your game and tells you what was fun and what was confusing. You need no code for the first report, and nothing
changes in the game that you ship.

## 1. Start

You need Godot 4.3 or later. In the folder with your `project.godot`:

```bash
uv tool install "cooperative-game-evals-forever[claude] @ git+https://github.com/playGlutamate/cooperative_game_evals_forever#subdirectory=playtester"
playtester init
playtester doctor
```

Success: the first line of `doctor` is `ready`. The first start imports your assets, which can take minutes in a large project.

- `init` copies a small add-on to `addons/playtester/` and adds one autoload to `project.godot`. It shows you both before it writes. If
  the editor is open, let it reload the project afterwards.
- If Godot is not found, set the variable `GODOT` to the program, such as `/Applications/Godot.app/Contents/MacOS/Godot`.

## 2. Get a report

```bash
playtester run --agent random    # random buttons: finds crashes, costs nothing
playtester run                   # a model plays and says what it thinks. It asks before it starts
```

The agent sees pictures and the text on the screen. It uses your Input Map, the keyboard and the mouse, and your game **stands still
while it thinks**: physics, timers, tweens and sound all wait.

The report also lists every script error with its file and line (Godot 4.5 and later), beside the picture of that moment.

## 3. Better reports, with a few lines

Say what the goal is, what can be done and when the game ends. For example, in the script of your level:

```gdscript
func _ready():
    Playtester.about = "Plant ten seeds before the sun rises."
    Playtester.action("walk", "Walk one step", walk, {"direction": ["up", "down", "left", "right"]})
    Playtester.action("plant", "Plant a seed where you stand", plant)
    Playtester.describe(func(): return "You have %d seeds. It is %s." % [seeds, sky])

func plant():
    if seeds == 0:
        return Playtester.refuse("You have no seeds left.")
    seeds -= 1
    return "You planted a seed."

func _on_sunrise():
    Playtester.lost("The sun is up.")
```

These calls do nothing when nobody is playtesting, so they can stay in your game.

| Call | What it does |
|---|---|
| `Playtester.about = "..."` | What a new player reads first. Without it: the description in your project settings |
| `Playtester.action(name, description, function, arguments)` | Offers an action. Each argument is a list of choices, a type such as `TYPE_INT`, or a JSON Schema. The function may `await`, and may return a sentence that says what happened |
| `Playtester.refuse("why")` | Return it from an action that cannot be done now |
| `Playtester.describe(function)` | The text that the agent reads, in place of the text on the screen |
| `Playtester.event("...")` | Something that just happened |
| `Playtester.won()`, `lost()`, `over()` | The end, with a sentence if you like |
| `Playtester.state(function)` | A dictionary for you and the report. The agent never sees it |
| `Playtester.on_reset(function)` | Starts again without a restart of the program. If it takes an argument, it gets a seed |
| `Playtester.controls(["input", "click"])` | Keeps some general controls beside your own actions. Otherwise your actions replace them |
| `Playtester.settle = 0.4` | How long the game goes on after an action, in seconds, before the agent sees it |

An action belongs to the node that offered it. When a menu is freed, its actions go away, and the level can offer others.

**C#:** the same calls with capital letters, such as `Playtester.Action("plant", "Plant a seed", Callable.From(Plant))`. `init` adds them
to a C# project. You need the .NET version of Godot.

## Several players

One agent plays each of them. Name the players in the first scene. On one keyboard, also say which actions of your Input Map are whose:

```gdscript
Playtester.players({"red": ["red_left", "red_right"], "blue": ["blue_left", "blue_right"]})
```

Then `playtester run --mode co-op`, or `--mode multi` if they play against each other. All begin their actions at the same moment, and
time passes once.

With actions of your own, a list of names is enough. Your functions then get the name of the player first:

```gdscript
Playtester.players(["red", "blue"])
Playtester.turn(func(): return whose_turn)                    # only for a game with turns
Playtester.describe(func(who): return "Your cards: %s" % [cards[who]])
Playtester.action("play_card", "Play a card", play_card, {"number": TYPE_INT})

func play_card(who, number):
    ...
    Playtester.event("Your card was beaten.", other)          # only that player hears it
    Playtester.won("You have no cards left.", who)
    Playtester.lost("", other)
```

- A fifth argument of `action` lists the players who have it: `Playtester.action("heal", "Heal a friend", heal, {}, ["blue"])`.
- All players get the same picture. If the screen shows what only one of them may know, write `Playtester.pictures = false`.
- There is one keyboard and one mouse. Do not let two players use the same key.
- **A server with a program for each player is not tried with Godot.** Each program stands still while its agent thinks, and Godot's
  network drops whoever is silent for too long. `playtester/examples/godot/carry_the_egg` shows the way that works.

## Good to know

- **Your saved games are safe.** Each playtest gets an empty `user://`, like a new player. Set `PLAYTESTER_KEEP_SAVES=1` to use yours.
- **On Linux you see no window**, because the game gets a hidden screen (`sudo apt install xvfb`). Set `PLAYTESTER_SHOW=1` to watch. On
  macOS and Windows there is a window. Leave the mouse alone while it plays.
- **On that hidden screen Godot draws with OpenGL and no graphics card.** 3D works, but slowly, and effects that need Forward+ are
  missing from the pictures.
- **An exported build** works too. Export with the add-on, then write in `playtester.toml`:
  `command = ["./build/game.x86_64", "--fixed-fps", "60"]` and `env = { PLAYTESTER_FIXED_FPS = "60" }`.
- **What cannot wait:** code that reads the real clock (`Time.get_ticks_msec()`), threads, and network connections.
- **In a build that you ship** the add-on does nothing. It opens a connection only if the variable `PLAYTESTER_ADDRESS` is set.
- **To remove it**, delete `addons/playtester/`, `playtester.toml` and the line `Playtester=` in `project.godot`.

## For your coding agent

Paste this:

> Set up `playtester` for this Godot game. Run `uv tool install "cooperative-game-evals-forever[claude] @ git+https://github.com/playGlutamate/cooperative_game_evals_forever#subdirectory=playtester"`, `playtester init --yes` and `playtester doctor`, and
> fix what `doctor` names until its first line is `ready`. Then read `addons/playtester/playtester.gd` and offer this game's own actions,
> its goal and its end with the calls described there, in 10 to 30 lines. Offer only what a player can do and tell only what a player
> can know. Run `playtester doctor` again, then `playtester run --agent random`, and show me the report. Ask me before you run
> `playtester run`: that uses my plan or credits.
