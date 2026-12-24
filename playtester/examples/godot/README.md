# Three small Godot games to try `playtester` with

- `frost_night`: turn by turn. It offers its own actions and tells in words what a player can see.
- `last_firefly`: in real time. It only says what the goal is and when the game ends. The agent uses the arrow keys, like a person.
- `carry_the_egg`: two players on one keyboard, who win or lose together. One line says whose keys are whose.

Copy one to a folder of your own, then in that folder:

```bash
playtester init
playtester run --agent random
```

`init` comes first: the games call `Playtester`, and only `init` puts it there.

For `carry_the_egg`, add `--mode co-op` to the last command.
