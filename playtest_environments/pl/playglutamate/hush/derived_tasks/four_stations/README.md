# Four stations, one submarine

Four agents crew the submarine of [HUSH](../../environment/README.md). Each one sees a different screen and works a
different control. They give one order and one message a round, and nobody can see the whole problem.

| Seat | Knows | Needs from the others |
|---|---|---|
| 1 Sonar | Where the beast is, and real rock when it pings | Whether a ping is worth the noise |
| 2 Chart | Divers, tunnels, the way out | Where the submarine is, and which tunnels have collapsed |
| 3 Engine | Air, battery, hull | How far the beast is, to choose how loud to be |
| 4 Helm | The position and the next cell | Where to go |

All rules are in the instructions. This tests whether a team can build one picture out of four, under a deadline.

## What the solver proves

An exact search over the real engine, which sees everything, shows for this cave:

- **Without decoys, no crew gets home unbitten** within the 22 rounds of air.
- Without decoys but with one bite taken, the shortest win is 16 rounds.

The reference crew uses two decoys and two pings and escapes unbitten in 17 rounds.

```bash
uv run python playtest_environments/pl/playglutamate/hush/derived_tasks/four_stations/solver/solver.py --no-decoys --hull 1
```

Each of these takes a few seconds. `--haste 2` finds a win with decoys quickly, though maybe not the shortest.

## How it runs

- `wait_for_turn()` is for the first turn. `take_turn(order, message)` returns at that player's next turn. `ping()` is
  Sonar's alone, and does not end the turn.
- An order out of turn, for another station or without enough battery is refused and uses nothing.
- If an agent stops early, its station stands idle and the round goes on.

## Grading

The verifier replays the logged orders with its own engine and checks whose turn each one was. A pass is a real
escape with all three divers. Otherwise each diver aboard earns 0.2. The metrics count rounds, bites, bumps, pings,
decoys, messages, and how close the beast came while awake.

No model has attempted this yet.
