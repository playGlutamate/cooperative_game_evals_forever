# Design

Everything used to make the project's logo, pictures, videos and music, as code.

| Folder | What it holds |
|---|---|
| [`brand/`](brand) | The logo, the README banner and the social card, with our colours and chart style |
| [`pictures/`](pictures) | Posters of games and pictures of tasks, from the games' own frames and data |
| [`video/`](video) | The trailers: a browser scene per shot, and an exporter that renders them frame by frame |
| [`music/`](music) | Their themes and sound effects, synthesised from scratch in Python |

There are three films. Each has a shot list, and a timeline that is the single source of truth for its timing: picture
and music both follow it.

| Film | Shot list | Timeline | `--film` |
|---|---|---|---|
| Carrot Count Sheep, 30 s | [STORYBOARD.md](STORYBOARD.md) | [`timeline.js`](video/src/timeline.js) | `trailer`, the default |
| Dendrology Battle, 47.8 s | [STORYBOARD_DENDROLOGY.md](STORYBOARD_DENDROLOGY.md) | [`dendrology/timeline.js`](video/src/dendrology/timeline.js) | `dendrology` |
| Is it fun?, 60 s | [STORYBOARD_FUN.md](STORYBOARD_FUN.md) | [`fun/timeline.js`](video/src/fun/timeline.js) | `fun` |
