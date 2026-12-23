"""A young worm that cannot crawl yet, and the 109 numbers that are all it knows.

`crawl(numbers, seed)` lets it live for 400 steps and returns how much it ate. The grader calls it, too.
"""

from math import cos, hypot, pi, sin, tanh
from random import Random

JOINTS = 5  # between six pieces
SENSES = (
    JOINTS + 3
)  # the angle of each joint; the food: how far ahead and how far to the left, together 1; always 1
MIDDLE = 8  # cells between the senses and the nerves
NUMBERS = SENSES * MIDDLE + (MIDDLE + 1) * JOINTS

STEPS = 400
TIME = 0.2  # of one step
PIECES = (1.3, 0.7, 1.1, 0.8, 1.2, 0.6)  # their lengths, the head first
SIDEWAYS = (
    8.0  # the ground holds a piece this much harder sideways than along itself. That is why crawling works
)
BEND = 1.1  # the widest angle that a joint is told to take
PULL, FASTEST = 0.35, 0.5  # how hard a joint is pulled to that angle, and how fast it can turn
MOUTH = 1.0  # food within this distance of the head is eaten
# The nerves grew crossed. One row for each joint: how much each of the five nerves has to say there.
CROSSED = (
    (-0.35, 0.8, 0.1, 0.0, -0.2),
    (0.2, 0.1, -0.9, 0.3, 0.0),
    (0.7, 0.3, 0.0, -0.2, 0.4),
    (0.0, -0.3, 0.2, 0.1, 0.9),
    (-0.1, 0.2, 0.3, -0.85, 0.1),
)


def nerves(numbers, senses):
    """The worm's whole mind. Two layers, each sum squeezed into -1 to 1."""
    cells = []
    at = 0
    a, b, c, d, e, f, g, h = senses
    for _ in range(MIDDLE):
        i, j, k, m, n, o, p, q = numbers[at : at + SENSES]
        cells.append(tanh(a * i + b * j + c * k + d * m + e * n + f * o + g * p + h * q))
        at += SENSES
    a, b, c, d, e, f, g, h = cells
    out = []
    for _ in range(JOINTS):
        i, j, k, m, n, o, p, q, r = numbers[at : at + MIDDLE + 1]
        out.append(tanh(a * i + b * j + c * k + d * m + e * n + f * o + g * p + h * q + r))
        at += MIDDLE + 1
    return out


def crawl(numbers, seed, track=None):
    """The bites it ate, and the part of the way to the next one. Give a list as `track` to see each step."""
    luck = Random(seed)
    x = y = 0.0  # the head
    facing = luck.uniform(-pi, pi)
    joints = [luck.uniform(-0.4, 0.4) for _ in range(JOINTS)]
    limp = luck.randrange(JOINTS + 1)  # this joint is never pulled aside. With the last number, all are well
    eaten, far = 0, 0.0
    food_x, food_y, far = _food(luck, x, y)
    for _ in range(STEPS):
        ahead, left = food_x - x, food_y - y
        away = hypot(ahead, left)
        if away < MOUTH:
            eaten += 1
            food_x, food_y, far = _food(luck, x, y)
            ahead, left, away = food_x - x, food_y - y, far
        c, s = cos(facing) / away, sin(facing) / away
        told = nerves(numbers, (*joints, ahead * c + left * s, left * c - ahead * s, 1.0))
        if track is not None:
            track.append((x, y, facing, tuple(joints), food_x, food_y, eaten, limp))
        turns = []
        a, b, c, d, e = told
        for joint, (i, j, k, m, n) in enumerate(CROSSED):
            wish = 0.0 if joint == limp else BEND * max(-1.0, min(1.0, a * i + b * j + c * k + d * m + e * n))
            turns.append(max(-FASTEST, min(FASTEST, PULL * (wish - joints[joint]))))
        x, y, facing = _slide(x, y, facing, joints, turns)
        joints = [angle + turn * TIME for angle, turn in zip(joints, turns)]
    return eaten + max(0.0, 1 - hypot(food_x - x, food_y - y) / far)


def _food(luck, x, y):
    way, far = luck.uniform(-pi, pi), luck.uniform(5, 9)
    return x + far * cos(way), y + far * sin(way), far


def _slide(x, y, facing, joints, turns):
    """Where the body slides when its joints turn: so that the forces of the ground add up to nothing."""
    angle, spin = facing, 0.0
    end_x = end_y = move_x = move_y = 0.0  # the end of the piece before, seen from the head, and how it moves
    xx = xy = yy = xw = yw = ww = push_x = push_y = twist = 0.0
    for piece, length in enumerate(PIECES):
        c, s = cos(angle), sin(angle)
        half = length / 2
        rx, ry = end_x - c * half, end_y - s * half
        vx, vy = move_x + spin * s * half, move_y - spin * c * half
        along = length * (1 - SIDEWAYS) * c
        kxx, kxy, kyy = length * SIDEWAYS + along * c, along * s, length - along * c
        own = SIDEWAYS * length**3 / 12
        fx, fy = kxy * rx - kxx * ry, kyy * rx - kxy * ry
        xx, xy, yy, xw, yw = xx + kxx, xy + kxy, yy + kyy, xw + fx, yw + fy
        ww += rx * fy - ry * fx + own
        gx, gy = kxx * vx + kxy * vy, kxy * vx + kyy * vy
        push_x, push_y, twist = push_x - gx, push_y - gy, twist - (rx * gy - ry * gx + own * spin)
        end_x, end_y = end_x - c * length, end_y - s * length
        if piece < JOINTS:
            move_x, move_y = move_x + spin * s * length, move_y - spin * c * length
            angle += joints[piece]
            spin += turns[piece]
    # Three unknown speeds, three equations.
    a, b, c = yy * ww - yw * yw, xw * yw - xy * ww, xy * yw - yy * xw
    whole = xx * a + xy * b + xw * c
    d, e, f = xx * ww - xw * xw, xy * xw - xx * yw, xx * yy - xy * xy
    speed_x = (a * push_x + b * push_y + c * twist) / whole
    speed_y = (b * push_x + d * push_y + e * twist) / whole
    turn = (c * push_x + e * push_y + f * twist) / whole
    return x + speed_x * TIME, y + speed_y * TIME, facing + turn * TIME


def shape(x, y, facing, joints):
    """The seven ends of the six pieces, from the head to the tail."""
    ends, angle = [(x, y)], facing
    for piece, length in enumerate(PIECES):
        x, y = x - cos(angle) * length, y - sin(angle) * length
        ends.append((x, y))
        if piece < JOINTS:
            angle += joints[piece]
    return ends
