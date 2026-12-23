# Play visual

An agent plays level 1 from pixels with a mouse. It is told "Win the game using mouse controls." and nothing about
the rules, the buttons or what a click does.

- **Tools:** `screenshot()` and `click(x, y)`. Both return a 768 by 864 PNG and the number of clicks left.
- **Budget:** 200 clicks. The reference solution uses 23. Off-screen clicks are refused and cost nothing.
- **Controls (for people, not the agent):** clicking a tile directly beside the carrot moves it one step that way.
  The Undo and Restart buttons work as labelled, including after a loss. Other clicks do nothing.
- **Passing:** the verifier replays the click log in its own container and passes only a win.
- **Reward:** 1.0 for a win. Otherwise the most sheep penned at any point, out of 3, divided by 4.
- **Metrics:** clicks, clicks that did nothing, moves, undos, restarts and best sheep penned. A click on a blocked
  tile counts as doing nothing, though the replay still shows it.

```bash
uv run python -m core.cli check play_visual
uv run python -m core.cli run play_visual --model claude-opus-5-6
```
