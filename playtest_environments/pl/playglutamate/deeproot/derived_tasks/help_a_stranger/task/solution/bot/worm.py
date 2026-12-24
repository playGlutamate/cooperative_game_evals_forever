"""The worm's own rules, as far as a player can work them out: what it will do in the next steps.

A state is (phase, until, aim, ready, trail). `trail` has the places of the head and the body behind it.
"""

LASTS = {"circle": 26, "charge": 16, "stunned": 14}
AFTER = {"circle": "charge", "charge": "stunned", "stunned": "circle"}
RING = ((6, 0), (4, 4), (0, 6), (-4, 4), (-6, 0), (-4, -4), (0, -6), (4, -4))


def tick(state, step, players):
    """The worm's turn at the end of a step. Returns its new state, who is hit, and how hard."""
    phase, until, aim, ready, trail = state
    hx, hy, hz = trail[0]
    px, py, pz = min(players, key=lambda p: abs(p[0] - hx) + abs(p[2] - hz) + abs(p[1] - hy))
    if step >= until:
        phase = AFTER[phase]
        until, aim = step + LASTS[phase], (px, py, pz)
    if phase == "stunned":
        return (phase, until, aim, ready, trail), None, 0
    if phase == "circle":
        near = abs(px - hx) + abs(pz - hz) < 16
        if step % 2 and near:
            return (phase, until, aim, ready, trail), None, 0
        wx, wz = RING[step // 6 % 8] if near else (0, 0)
        goal = (px + wx, min(11, py + 3), pz + wz)
    else:
        goal = aim
        if trail[0] == aim:
            return ("stunned", step + 14, aim, ready, trail), None, 0
    gaps = (goal[0] - hx, goal[1] - hy, goal[2] - hz)
    sizes = [abs(g) for g in gaps]
    most = max(sizes)
    if most:
        axis = sizes.index(most)
        spot = [hx, hy, hz]
        spot[axis] += 1 if gaps[axis] > 0 else -1
        x, y, z = min(62, max(1, spot[0])), min(12, max(2, spot[1])), min(62, max(1, spot[2]))
        if not any(q[0] == x and q[2] == z and q[1] <= y <= q[1] + 1 for q in players):
            trail = ((x, y, z), *trail[:-1])
    if step >= ready:
        for i, (x, y, z) in enumerate(trail if phase == "circle" else trail[:1]):
            for who, q in enumerate(players):
                if abs(x - q[0]) + abs(z - q[2]) <= 1 and -1 <= y - q[1] <= 2:
                    if i == 0 and phase == "charge":
                        phase, until = "stunned", step + 14
                    return (phase, until, aim, step + 8, trail), who, 1 if i else 5
    return (phase, until, aim, ready, trail), None, 0


class Watcher:
    """Follows the worm from observation to observation, and corrects itself where it was wrong."""

    def __init__(self):
        self.state, self.step, self.wrong, self.right = None, 0, 0, 0

    def look(self, step, act, trail, players):
        """`players` in the order of their numbers. Returns the state now, or None before it was seen."""
        act = act if act in LASTS else "circle"
        if not trail:  # out of sight, or not awake yet
            self.step = step
            if self.state:
                self.state, _, _ = tick(self.state, step, players)
            return self.state
        old, self.step = self.state, step
        if old is None:
            start = 4 if step < 8 else step
            self.state = (act, start + LASTS[act], players[0], 0, trail)
            return self.state
        new, _, _ = tick(old, step, players)
        if new[4] != trail or act not in (new[0], old[0]):
            self.wrong += 1
            phase, until, aim, ready, _ = new
            if act not in (new[0], old[0]):
                phase, until = act, step + LASTS[act]
                hx, hy, hz = old[4][0]
                aim = min(players, key=lambda p: abs(p[0] - hx) + abs(p[2] - hz) + abs(p[1] - hy))
            new = (phase, until, aim, ready, trail)
        else:
            self.right += 1
        self.state = new
        return new
