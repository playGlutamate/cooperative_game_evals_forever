"""Written from the instruction alone, without the game's code, so the two check each other."""

import json
from pathlib import Path

STEPS = {"U": (0, -1), "D": (0, 1), "L": (-1, 0), "R": (1, 0)}


def simulate(rows: list[str], moves: str) -> list[str]:
    tiles = {(x, y): c for y, row in enumerate(rows) for x, c in enumerate(row)}
    [carrot] = [at for at, c in tiles.items() if c == "@"]
    sheep = {at: int(c) for at, c in tiles.items() if c.isdigit()}
    ground = {at: c if c in "#~P" else "." for at, c in tiles.items()}
    wanted, over = 3, False
    for letter in moves:
        if over:
            break
        dx, dy = STEPS[letter]
        target = (carrot[0] + dx, carrot[1] + dy)
        line, past = [], target
        while past in sheep:
            line.append(past)
            past = (past[0] + dx, past[1] + dy)
        if not line:
            if ground[target] == "." or (ground[target] == "P" and wanted == 0):
                carrot, over = target, ground[target] == "P"
            continue
        numbers = [sheep.pop(at) for at in line]
        if ground[past] in "#~":
            if len(line) == 1:
                sheep[line[0]] = numbers[0]
                continue
            numbers[-2:] = [sum(numbers[-2:])]
        elif ground[past] == "P" and numbers[-1] == wanted:
            numbers.pop()
            wanted -= 1
        else:
            over = ground[past] == "P"
        # The carrot takes the first place, so the sheep that are left fill the places after it.
        sheep.update(zip([*line, past][1:], numbers, strict=False))
        carrot = target
    ground.update({at: str(n) for at, n in sheep.items()} | {carrot: "@"})
    return ["".join(ground[x, y] for x in range(len(row))) for y, row in enumerate(rows)]


if __name__ == "__main__":
    questions = json.loads(Path("/workspace/questions.json").read_text(encoding="utf-8"))
    answers = {q["id"]: simulate(q["board"], q["moves"]) for q in questions}
    Path("/workspace/answers.json").write_text(json.dumps(answers), encoding="utf-8")
