# Containers

A container keeps the game that an agent plays away from your files and your network. You need
[Docker](https://docs.docker.com/get-docker/) or Podman, and nothing else: `playtester` builds the image that your game needs
on your own machine, the first time.

```toml
# playtester.toml
[container]
use = "auto"          # Docker, or else Podman. "none" runs the game directly on your machine
```

Or for one run: `playtester run --container`. `playtester doctor` says whether it works here.

## What it protects, and what it does not

| In a container, the game | Without a container |
|---|---|
| cannot reach the internet or your network | can use both |
| sees its own folder and nothing else of yours, and cannot change it | can read and change every file that you can |
| does not see your environment, so no keys | gets your environment, without what is called a key, token, secret or password |
| ends when it takes more than 4 GB of memory, 2 processors, 512 processes or an hour; you can change each | has no limit but the hour |
| is gone afterwards with everything that it started, also if `playtester` itself is killed | the same, except on Windows if `playtester` itself is killed |

A container shares the kernel with your machine. It stops accidents and careless code. It is **not** a wall against somebody who
attacks it on purpose, so do not run a game in it that you believe to be malicious. It also does not protect the result from the
game: a game can always lie about itself.

Not limited: how much an agent's shell writes to the disk in `open_workspace`. A `prepare` command under `[game]` and the build of
a Dockerfile of yours run with the network, and `prepare` runs directly on your machine.

[tests/playtester/test_containers.py](https://github.com/playglutamate/cooperative_game_evals_forever/blob/main/tests/playtester/test_containers.py)
tries each of these walls from the inside.

## How the game talks to the tester without a network

The container has a loopback of its own. A small relay in it listens where `PLAYTESTER_ADDRESS` points, and carries every
connection through the container's standard input and output. So an adapter works in the same way in both cases, over TCP and over
a WebSocket. Several players, each with a program of their own, share one such loopback with the game's server, and TCP and UDP on
127.0.0.1 work between them.

## Images

| `image =` | Holds | Size |
|---|---|---|
| `base` | Ubuntu 24.04, Python, the libraries that engines look for | 170 MB |
| `screen` (the default) | also a virtual screen, OpenGL and Vulkan in software, sound that nobody hears | 640 MB |
| `browser` (the default for a `url`) | `base`, Chromium with WebGL in software, Node 22 | 600 MB |
| `godot:4.5.1` | `screen` and that official Godot, compared with the checksum of its release | 780 MB |
| any other | your own. It needs `python3` | |

More settings, all under `[container]`:

```toml
packages = ["libsdl2-2.0-0"]     # Ubuntu packages to add
dockerfile = "Dockerfile"        # your own instead. It may start with FROM playtester/screen
mounts = ["../assets"]           # more to show to the game, read-only
writable = true                  # the game gets a copy of its folder that it can change, and that is thrown away
network = true                   # opens the internet and your network to the game
memory = "8g"
cpus = 4
seconds = 7200
```

`playtester containers` lists the images, `playtester containers build` makes the one that your game needs ahead of time, and
`playtester containers clean` removes them all.

## When something goes wrong

- **The program could not be started, permission denied**: `chmod +x` it. Downloads and build services often drop that mark.
- **It is a program for Windows or macOS**: export the game for Linux, or use `use = "none"`.
- **The game writes next to itself and fails**: `writable = true`. A web game's own server, such as Vite's, gets that by itself.
- **Docker runs on another machine**, or inside another container, and sees none of your files: `writable = true` copies them.
- **A web game made on a Mac or on Windows**: some packages in `node_modules` hold programs for that system. Play the built page,
  such as `url = "dist/index.html"`, or use `use = "none"`.
- **Behind a proxy**: `https_proxy` and, for a proxy that opens encrypted connections, `SSL_CERT_FILE` are used for the build. Neither
  stays in the image.

## Measured

On Linux, amd64, 4 processors, December 2026. The middle one of five, a small Python program that connects and answers.

| | From nothing to the first answer | One question and answer | To end it |
|---|---|---|---|
| No container | 0.03 s | 0.05 ms | 0.01 s |
| Docker, `base` | 0.4 s | 0.6 ms | 0.1 s |
| Docker, `screen` | 0.5 s | 0.7 ms | 0.1 s |
| Podman, `base` | 0.7 s | 0.6 ms | 0.2 s |
| Podman, `screen` | 0.7 s | 0.5 ms | 0.2 s |

Building took 22 s for `base` and about 75 s for `screen` with a fast connection. A MonoGame game with pictures was at its first
action after 1.4 s, a small Godot project after 8 s, most of it the import of its assets.

**Tried**: Docker 29 and Podman 4.9 as root on Linux, amd64, and both as an ordinary user on GitHub's Ubuntu machines; games made with Godot 4.5, MonoGame, three.js with Vite, and plain web pages.
**Not tried**: arm64 (every package and image that ours are made of exists for it, but none has run), Docker Desktop on Windows and macOS, Unity and Unreal builds.

## In Python

```python
from playtester.containers import Limits, grade, open_box, open_workspace

with open_box(
    ["./Game.x86_64"], folder="build", address="127.0.0.1:41873", limits=Limits(memory="2g")
) as box:
    box.wait(60)
    print(box.exit_code, box.reason, box.log())

with open_workspace("my-game") as shell:  # a copy, for an agent that changes the game
    code, printed = shell.bash("python3 -m unittest")
    shell.copy_out("src", Path("changed"))  # ordinary files only, no links

grade(["python3", "judge.py"], submission=Path("changed"), output=Path("verdict"), folder=Path("judge"))
```

`grade` judges in a new container that the agent never touched. The program finds the work in `$PLAYTESTER_SUBMISSION` and leaves
its results in `$PLAYTESTER_VERDICT`. With `isolation="none"`, every call works without a container; `box.notice` says in one
sentence what is then not protected, so show it to the person.
