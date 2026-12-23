# where_was_this

Capability: `visual_localisation`. The agent gets a whole Deeproot world as data, a map, and twelve photos taken from
the ground at different hours. For each photo it says where the camera stood and which way it looked.

`multi_view` asks for a scene that is unknown, from pictures. Here the scene is known and the camera is not. Nothing
tells the agent how it is doing, but it has all it needs to build its own test: work out what a place would show, and
compare.

A photo is found within 1.5 blocks and 10 degrees. **Ten of twelve pass.** The reward gives credit for near misses,
photo by photo, so an agent that only recognises the lake and the glade still scores.

## Can it be solved?

`solver/find_places.py` uses only the agent's files. For every column and direction it casts rays through the blocks
and asks how well the blocks they meet explain the photo's colours. It finds **all twelve, to the exact block and
degree**, in about 20 seconds on four cores. That shows that the photos hold enough to go on. It says nothing about how
hard the task is for a model: no model has tried it yet.

Guessing does not help: random answers average below 0.02, and the best single place for all photos stays below 0.15.
Both are tests. The seed of the world is not in the agent's files, and the photos carry no metadata.

## Making the files

```bash
uv run python <this folder>/render/make_task.py               # world, map, truth and photos; needs Node and Playwright
uv run python <this folder>/render/make_task.py --no-photos   # everything but the photos
uv run python <this folder>/solver/find_places.py
```

The photos come from the film player in `environment/web/`. Their pixels depend on the graphics driver, so the files
in `task/workspace/photos/` are the ones that count and no test draws them again. These were drawn by SwiftShader,
Chromium's software renderer. The world is a file too: a later change to the game's world generator does not
change this task, and `make_task.py` would then write a different one, so raise the version if you run it.
