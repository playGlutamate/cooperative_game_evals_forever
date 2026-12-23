# cooperative_game_evals_forever

An open, crowd-sourced library of game-based evals and benchmarks. Put your game up as an environment, and agent rollouts come back to you as playtesting feedback.

**Status:** day one. There is no code yet. Start with the [constitution](CONSTITUTION.md), the prompt this project began as.

## Planned layout

| Path | Purpose |
|---|---|
| `core/` | Stable foundations; should rarely change |
| `interfaces/` | Stable base abstractions for environments and tools |
| `taxonomy/` | Central list of the capabilities that tasks measure |
| `playtest_environments/<first two letters>/<github username>/` | Each contributor's tasks and rollouts, e.g. `playtest_environments/pl/playglutamate/` |

Games can live in their own repositories and be linked from here.

## License

[Apache-2.0](LICENSE). Linked games keep their own licenses.
