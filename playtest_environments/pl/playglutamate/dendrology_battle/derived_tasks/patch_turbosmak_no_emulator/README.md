# patch_turbosmak_no_emulator

Capability: `binary_reverse_engineering`. The same task as [`patch_turbosmak`](../patch_turbosmak), with the same demands
and the same grader, but **no emulator is provided**: only the ROM, Python with numpy and capstone, and an ARM
toolchain. No source and no network. See the other README for the grading and its limits.

The agent has to find the move table, the damage code and the texts by reading the machine code. It learns whether the
patched ROM even starts only when it is graded. That is meant to be hard, and nothing was made easier. It is possible:
the reference solution changes the bytes directly and does not run the game.

## What the agent can still do

- **Write its own tools, an emulator included.** That is allowed, and the prompt says so.
- **Run pieces of the ROM's code, on some machines.** Docker Desktop registers qemu-arm with the kernel, so 32-bit ARM
  Linux programs run in every container there, although the image has no qemu. An agent can link a piece of the ROM's
  code into such a program and call it. It is no Game Boy Advance emulator: there is no screen, sound or keypad. We
  can't switch it off for one container. On a machine without that handler it is missing, so results from different
  machines may not be comparable.

The image was searched for an emulator, leftovers of a build, the solution and notes on the game's memory. There are none.

## Keeping both tasks the same

`task/solution`, `task/verifier` and `task/rom.sha256` are copies. Change them in `patch_turbosmak`, then run
`python ../patch_turbosmak/tests/test_same_grader.py`. The tests there fail if the copies or the demands in the prompts
differ, or if the workspace gets more than the ROM.

```bash
uv run python -m core.cli check patch_turbosmak_no_emulator
```
