# Play with state

An agent wins one Game Boy Advance battle, the Eastern white pine against a Ginkgo, with buttons and a structured
view of the screen. It gets one attempt and no explanation of the rules.

**Measures:** interactive rule discovery.

| | |
|---|---|
| Tools | `state` (free) and `press` (1 to 10 buttons per call) |
| Budget | 120 presses. The reference solution uses 33 |
| Pass | The verifier presses the same buttons in its own emulator, and its battle ends with the pine as the winner |
| Reward | 1 for a win. Otherwise half of the share of the foe's Vigor that was taken, so less than 0.5 |
| Metrics | Presses, turns, and the Vigor left on both sides |

**One turn at a time.** Once a turn has been played, `press` leaves out the rest of its list and says so. Otherwise a
long list would choose moves in turns that the agent has not seen yet. Presses that were left out are not counted.

**No Select button.** On the console it opens a page about a move. The state does not hold that page, so the next
press would seem to do nothing.

**Same battle every time.** The ROM's own seed is used, so the same presses always give the same battle.

**Spoilers:** a winning run is in `task/solution/`, and `solver/solve.py` holds the plan behind it. Neither is in
reach of the agent. If you edit the instruction, a tool or a message, keep it to what is visible on screen and don't
hint at how anything behaves. A test looks for such words.

[`play_from_images`](../play_from_images) is the same battle from pictures. The two share `one_battle.py`,
`replay_battle.py`, `rom.sha256` and `actions.json` as copies, because each task folder is hashed on its own. A test
keeps them equal.

```bash
uv run python -m core.cli check play_with_state
uv run python -m core.cli run play_with_state --model claude-opus-5-6
```

After a change of the ROM, put its new sha256 in both `rom.sha256` files and run `solver/solve.py`, which writes both
solutions.
