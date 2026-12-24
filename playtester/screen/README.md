# Playtest any game, unchanged

An agent plays your game like a person at a screen: it sees pictures and uses a keyboard and a mouse. Nothing is added to the
game, so this works with every engine. All you need is a web page, or a build for Linux.

## 1. Start

In the folder of your game, with the address of the page, an HTML file, or the program:

```bash
uv tool install "cooperative-game-evals-forever[claude] @ git+https://github.com/playGlutamate/cooperative_game_evals_forever#subdirectory=playtester"
playtester init --screen index.html                   # or http://localhost:8000, or ./build/MoonGarden.x86_64
playtester doctor
```

Success: the first line of `doctor` is `ready`.

| Your machine | A web page | A Linux program |
|---|---|---|
| Linux | Yes, with Chrome, Edge or Chromium | Yes, with `sudo apt install xvfb libxtst6 libxdamage1 libturbojpeg gcc` (Debian: `libturbojpeg0`) |
| macOS, Windows | Yes, with Chrome or Edge. Made for it, not tried yet | Only in a container: `playtester run --container` |
| Anywhere with Docker | `--container` brings its own browser | `--container` brings the screen |

On macOS and Windows, a game that has no Linux or web build needs the adapter for its engine: see the
[list](../README.md#which-games).

## 2. Get a report

```bash
playtester run --agent random    # random buttons: finds crashes, costs nothing
playtester run                   # a model plays and says what it thinks. It asks before it starts
```

Or try the controls yourself: `playtester play "press right 0.5" "click 320 200" "wait 1" --pictures shots`.

## 3. Your game waits while the agent thinks

A model needs seconds for each move. So time in the game passes only during an action. The agent says how long: `press right` for
half a second is half a second in the game, however fast or slow your machine is.

- **A web page** has its clock held: `requestAnimationFrame`, timers, `Date`, `performance.now()`, CSS animations and sound all wait.
  Each second of the game gets 60 pictures, or down to 20 on a slow machine. The length of the second stays the same.
- **A program** is stopped between two actions, and a small library takes the pauses out of its clock, so it never notices them. If
  your machine draws under 30 pictures a second, the clock is also slowed down, so that the game still plays as it should.
- After an action, a game that was at rest goes on until the picture is still, for at most one second. A game that never rests gets
  only a tenth of a second more.

## Settings in playtester.toml

```toml
[game]
name = "Moon Garden"
about = "Plant ten seeds before the sun rises. Arrow keys walk, space plants."    # worth writing: a player reads it first
command = "./build/MoonGarden.x86_64"
way = "screen"

[screen]
size = "1280x720"      # at most 1280 on each side. A smaller screen is quicker and costs fewer tokens
time = "stopped"       # or "running": the game goes on while the agent thinks, for games on a live server
speed = "auto"         # of a program's clock, or a number from 0.05 to 1
settle = 1             # at most so many seconds until the picture is still
picture = "jpeg"       # or "png": sharper small text, larger files
```

For a page, write `url = "index.html"` or `url = "http://localhost:8000"` and leave out `command`. If the page needs its own server, give
both: the command starts the server. An HTML file is served with the headers that builds from Unity and Godot want.

## Good to know

- **It is always a new player.** Every playtest and every reset has an empty home folder, or a browser without cookies.
- **What the report cannot know:** who won. The agent only sees pictures, so read its words. An [adapter](../README.md) knows it.
- **A crash, a hang and a black picture** are noticed and told. Errors in the console of a page are listed in the report.
- **The agent hears nothing.** Sound that is needed to play is a problem worth knowing about.
- **On Ubuntu 24.04 and later,** use Google Chrome or a container. A Chromium that was only unpacked may not start there.
- **Long actions hide what happens on the way:** the agent sees the picture at the end. Several short actions show more.
- **Gamepad:** on web pages, yes. For programs, no.
- **What cannot wait:** web workers, network connections, and programs that are linked statically or are 32-bit. The agent is told when
  a program's clock could not be held. Games that take their time from the music may drift.
- **Without a graphics card,** 3D is drawn by the processor. It works, but a heavy page may need a second for each picture.

**Tried on Linux:** SuperTux (also by a model, 16 actions, about $0.01), Freedoom and Neverball, pages with WebGL and
three.js, both containers. **Not tried:** builds from Unity and Unreal,
macOS, Windows, ARM.

## For your coding agent

Paste this:

> Set up `playtester` for this game without changing its code. Find or make a web build or a Linux build. Run
> `uv tool install "cooperative-game-evals-forever[claude] @ git+https://github.com/playGlutamate/cooperative_game_evals_forever#subdirectory=playtester"`, `playtester init --yes --screen <the page, address or program>` and `playtester doctor`, and fix
> what `doctor` names until its first line is `ready`. Write `about` in `playtester.toml`: the goal and the controls, only what a player
> is told. Check with `playtester play "wait 1" --pictures shots` that the picture shows the game. Then run
> `playtester run --agent random` and show me the report. Ask me before you run `playtester run`: that uses my plan or credits.
