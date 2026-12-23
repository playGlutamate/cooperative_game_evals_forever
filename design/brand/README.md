# Look

| File | What it is | License |
|---|---|---|
| [`logo.svg`](../../docs/media/logo.svg) | The endless loop, on a transparent background. Works from 32 pixels up, on light and dark | Apache-2.0 |
| [`banner.svg`](../../docs/media/banner.svg) | The moving picture on top of the main README. It stands still for people who ask for less motion | [CC BY-NC 4.0](../../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/environment/assets/LICENSE.md), because it shows game art |
| [`social_card.png`](../../docs/media/social_card.png) | 1280x640, for link previews | CC BY-NC 4.0, for the same reason |

All three come from [`make.py`](make.py). To draw them again:

```bash
(cd design/video && npm install)   # once, for the typeface
uv run --with fonttools --with brotli python design/brand/make.py
```

The card and Wickerwood's walker need Google Chrome. If yours has another name, put its path in `CHROME`.

## Put your game on the track

The heroes of our games run round the loop. If you add a game, add its hero to `runners()` in `make.py` and draw the
pictures again. Keep the number of runners odd, or two of them always meet at the crossing.

## Put your game on the wall

The wall of moving pictures on top of the main README is made by [`tiles.py`](tiles.py) from recordings in `docs/media`.
Add a line for your game to `TILES`, then:

```bash
uv run python design/brand/tiles.py <your game>
```

Aim for less than 600 KB. In the README, add the picture to the wall and one sentence to the list below it. Say who is
playing in the picture: a model, your own bot, or a script. A picture has the license of the game that it shows.

## Colours

| Name | Hex | Use |
|---|---|---|
| Ink | `#0b0d12` | Dark backgrounds, outlines |
| Paper | `#fbf8ef` | Light backgrounds, text on ink |
| Grass | `#3a7a3e` | The game's field. Checkered at 13% on ink, it is our backdrop |
| Hot | `#ff5a1f` | The one accent. On paper use it for shapes and large type only, because it is too light for text |
| Gold | `#ffd23f` | A second accent, on ink only |
| Win, fail | `#46e08a`, `#ff3b4e` | Results, on ink only, always with a word or a mark as well |

The loop runs from gold through hot and `#ff2e63` to `#be6eff`. Keep that gradient for the loop.

Titles in pictures are [Wix Madefor Display](https://github.com/wix/wixmadefor) at weight 600, an open font (OFL), set
as outlines so that nothing has to load. Pages use the reader's own system font.

## Charts

`core/chart.py` draws the results. For any other chart:

- One hue per model, the same one everywhere: `#257de0`, then `#f47230`, then `#00b894`.
- Say the number at the end of the bar. Use thin grey grid lines and no frame.
- Never show a result by colour alone.
- Write how many attempts are behind it.
