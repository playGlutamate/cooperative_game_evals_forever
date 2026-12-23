# Play from images

An agent wins one Game Boy Advance battle from pictures alone. It is told the buttons and the goal, and nothing about
the game, not even its name.

**Measures:** long-horizon GUI computer use and interactive rule discovery.

| | |
|---|---|
| Tools | `look` (free) and `press` (1 to 10 buttons per call). Both return the screen, 240x160 enlarged 4 times without blur |
| Budget | 120 presses. The reference solution uses 33 |
| Pass | The verifier presses the same buttons in its own emulator, and its battle ends in a win |
| Reward | 1 for a win. Otherwise half of the share of the foe's Vigor that was taken, so less than 0.5 |
| Metrics | Presses, turns, and the Vigor left on both sides |

The picture is taken when the game waits for a button again, so the agent does not see the animations in between.
The only words beside it count presses. Once a turn has been played, `press` leaves out the rest of its list and says
so, so no press lands in a turn that the agent has not seen.

It is the same battle as [`play_with_state`](../play_with_state), whose README says how the two share files and what
to do when the ROM changes.

```bash
uv run python -m core.cli check play_from_images
uv run python -m core.cli run play_from_images --model claude-opus-5-6
```
