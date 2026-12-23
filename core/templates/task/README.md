# xxtasktitlexx

Say in two sentences what the agent has to do, and what is hard about it.

**Measures:** interactive rule discovery. Change this and `capabilities` in `task.toml` if your task measures something
else. The choices are in `taxonomy/taxonomy.toml`.

| | |
|---|---|
| Tools | `look` (free) and `act` |
| Pass | The verifier plays the actions again in its own container, and the game is won |
| Reward | 1 for a win. Otherwise the best progress reached, always below 1 |

- `task/instruction.md`: the prompt.
- `task/shared/xxtaskxx_rules.py`: the action limit, and `progress`, which gives partial credit.
- `task/solution/actions.json`: a solution. It must win.

```bash
uv run python -m core.cli check xxtaskxx
uv run python -m core.cli run xxtaskxx --model <model>
```

After you post a rollout, any edit in `task/` makes it invalid. Finish the task first.
