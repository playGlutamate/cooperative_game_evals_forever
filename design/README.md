# Design

Everything used to make the project's videos and music, as code.

| Folder | What it holds |
|---|---|
| [`video/`](video) | The announcement trailer: a browser scene per shot, and an exporter that renders it frame by frame |
| [`music/`](music) | The trailer's main theme and sound effects, synthesised from scratch in Python |

[STORYBOARD.md](STORYBOARD.md) is the shot list. [`video/src/timeline.js`](video/src/timeline.js) is the single
source of truth for timing: picture and music both follow it.
