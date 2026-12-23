# Four carrots, eighteen moves

Four agents share level 1. Each one controls a carrot of its own colour, and they take turns counter-clockwise.
A turn is one step plus one message to the other three. The agents cannot see each other's thoughts, so the
messages are the only way to agree on a plan. All rules are in the instructions: this tests coordination, not
discovery.

| Seat | Colour | Start |
|---|---|---|
| 1 | grey | (2,5), the original start |
| 2 | blue | (6,4) |
| 3 | pink | (6,1) |
| 4 | purple | (2,2) |

## Why it needs all four

The budget is 18 moves for the whole team. The solver proves two things by exhaustive search over the real engine:

- **18 is the exact optimum.** No sequence of 17 moves wins.
- **Every carrot is needed.** If any one of them never pushes a sheep or enters the pen, the other three cannot win
  in 18 moves, even if the fourth may walk anywhere or pass for free.

A perfect budget still leaves some room. The reference solution has 10 moves that do something and 8 passes, and
there are many different ways to win in 18.

```bash
ENV=playtest_environments/pl/playglutamate/carrot_count_sheep_level_1
PYTHONPATH=.:$ENV/environment:$ENV/derived_tasks/multi_agent_4p/task/shared \
  uv run python $ENV/derived_tasks/multi_agent_4p/solver/solver.py
```

That takes about 20 seconds. Add `--search` to compare every seating with one carrot in each corner of the board
(much slower).

## How it runs

- `take_turn(direction, message)` plays a turn and returns at that player's next turn. `wait_for_turn()` is for the
  first turn. Playing out of turn is refused and uses no move.
- Walking into something solid changes nothing and uses a move, so it works as a pass.
- If an agent stops early, its remaining turns are passed for it and still use the budget. Nobody waits forever.

## Grading

The verifier replays the log with its own engine and checks turn order, budget and messages. Only a win passes.
Otherwise the reward is 0.25 for each sheep penned in order. An invalid log scores 0. It reports moves used, moves
that changed the board and moves that pushed a sheep or entered the pen for each player, wasted moves, and
messages sent. The replay stores each message with its move. Turns passed for a
player who left are counted in the metrics and are not replay steps, because the game never saw a move.

## Credit

Inspired by [MAC Bench](https://github.com/bespokelabsai/multi-agent-coordination-bench) by Bespoke Labs
(Apache-2.0), where isolated agents share a message board and depend on each other's work. No code was copied.
