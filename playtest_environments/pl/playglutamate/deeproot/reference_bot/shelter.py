"""How the partner brings a person through the first night.

Before dusk it calls, digs a stair to a small room in the rock beside the person, and closes it behind both.
Who does not come is guarded where they stand, and may still come later. Who walks off is left to it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from bot import DIRECTION, NEVER, OPEN, SIDES, SURFACE, UNKNOWN, Act, Cell, X, Y, Z, cell, far

if TYPE_CHECKING:
    from partner import Partner

CALL = 0.62  # the time of day at which it calls: about a hundred steps before dusk
NIGHTFALL = 0.70  # from now on it does not wait below for somebody who stands still
LATEST = 0.8  # it does not begin after this
DAWN, NOON = 0.27, 0.5
SEAL = 14  # below this lies the Rootworld, where the bot cannot go without armour
DOWN = 5  # steps of the stair. A husk strikes through two blocks of earth
LENGTH = DOWN + 2  # the stair and the room. The bot stands at the end, the person before it
DOOR = 4  # the step that is closed: a husk before it cannot reach the person
NEAR = 9  # how far from the person the stair may begin
AWAY = 10  # whoever goes this far from the place has plans of their own, and the bot goes on with its own too
PATIENCE = 12  # steps without a move after which it takes the person to stay where they are
WAITS = (
    30  # steps for which it waits below after nightfall for somebody who moves about, but not down the stair
)
TOO_LONG = 260  # steps after which it gives up digging
RETURNS = 2  # how often it leads the way again for somebody who comes late
CALLS = "Night comes. Follow me down!"
SAFE = "Safe. We wait here for the morning."
LESSON = "Morning! Tonight dig three deep yourself and wait there."
ROOM = b"~R?eHWF"  # water, the living root and what it must not dig: no room beside these


class Shelter:
    def __init__(self, bot: Partner) -> None:
        self.bot = bot
        self.phase = ""  # "", come, dig, wait, shut, guard, over
        self.began = 0
        self.top: Cell = 0  # where the stair begins, if there is one
        self.place: Cell = 0  # around which the person has to stay: the stair, or where they stood
        self.side: Cell = X
        self.spot: list[int] = []  # where the person was, and since when
        self.moved = 0
        self.returns = 0
        self.below = 0  # since when it waits at the end of the room

    # --- The place --------------------------------------------------------------------------------------

    def stand(self, k: int) -> Cell:
        """Where one stands on step `k`."""
        return self.top + self.side * k - Y * min(k, DOWN)

    def fits(self, top: Cell, side: Cell) -> bool:
        """Whether the stair ends in whole rock: no cave, water or root is cut open."""
        world, costs = self.bot.map, self.bot.costs
        end = top + side * (LENGTH + 1)
        x, z = (
            (top & 63) + (side == X) * 8 - (side == -X) * 8,
            (top >> 6 & 63) + (side == Z) * 8 - (side == -Z) * 8,
        )
        if not (3 < x < 60 and 3 < z < 60):
            return False
        across = Z if side in (X, -X) else X

        def whole(c: Cell) -> bool:
            return world[c] not in OPEN and world[c] != UNKNOWN

        for k in range(1, LENGTH + 1):
            n = top + side * k - Y * min(k, DOWN)
            high = 3 if k <= DOWN else 2
            if any(world[n + Y * up] in ROOM or costs[world[n + Y * up]] >= NEVER for up in range(high)):
                return False
            if not whole(n - Y):
                return False
            walls = [n + s + Y * up for s in (across, -across) for up in (0, 1)] + [n + Y * high]
            if k >= DOOR and not all(whole(c) for c in walls):
                return False
        return whole(end - Y * DOWN) and whole(end - Y * (DOWN - 1))

    def under_the_sky(self, c: Cell) -> bool:
        return all(self.bot.map[c + Y * up] in OPEN for up in range(1, 7))

    def find_site(self) -> bool:
        """The nearest place under the open sky around the person where a stair fits."""
        world, person = self.bot.map, cell(*self.bot.person["pos"])
        places = []
        for dx in range(-NEAR, NEAR + 1):
            for dz in range(-NEAR, NEAR + 1):
                for up in range(-3, 4):
                    c = person + dx * X + dz * Z + up * Y
                    ground = c >> 12 >= SURFACE - 2 and c + 9 * Y < len(world)
                    if ground and world[c] in OPEN and world[c] not in ROOM and self.under_the_sky(c):
                        if world[c - Y] not in OPEN:
                            places.append((2 * far(c, person) + far(c, self.bot.me), c))
        for _, c in sorted(places):
            for side in SIDES:
                if self.fits(c, side):
                    self.top, self.side, self.place = c, side, c
                    return True
        return False

    # --- The person -------------------------------------------------------------------------------------

    def watch(self) -> None:
        if self.bot.person["pos"] != self.spot:
            self.spot, self.moved = self.bot.person["pos"], self.bot.step

    def comes(self) -> bool:
        """Whether the person is on the stair, or has just set out."""
        step = self.bot.step
        return cell(*self.spot) in self.stair() or (
            step - self.moved < PATIENCE and step - self.below < WAITS
        )

    def has_left(self) -> bool:
        here = cell(*self.spot)
        return far(here, self.place) > AWAY and here not in self.stair()

    def stair(self) -> list[Cell]:
        return [self.stand(k) for k in range(1, LENGTH + 1)] if self.top else []

    def go_on(self) -> None:
        """The person wants no shelter."""
        if self.phase:
            self.phase = "over"

    # --- Without a shelter ------------------------------------------------------------------------------

    def outside(self) -> bool:
        """Night, no shelter, no armour: the surface is no place for the bot."""
        bot = self.bot
        light = DAWN <= bot.o["day"] < NIGHTFALL
        return not light and self.phase in ("", "over") and not bot.armed() and bot.order != "stay"

    def go_below(self) -> Act | None:
        """To a person who has dug in already, for the night."""
        if not self.outside() or not self.under_the_sky(self.bot.me) or self.under_the_sky(cell(*self.spot)):
            return None
        return self.bot.beside() if self.spot[1] >= SEAL else None

    def leads_out(self, act: Act) -> bool:
        """Whether the bot, safe below, is about to go up into the night for something that can wait."""
        bot = self.bot
        if act["name"] != "move" or bot.goal_name == "person" or bot.o["food"] <= bot.p["hunt_at"]:
            return False
        if not self.outside() or self.under_the_sky(bot.me):
            return False
        return any(self.under_the_sky(c) for c in bot.path)

    # --- One step ---------------------------------------------------------------------------------------

    def plan(self) -> Act | None:
        """What to do for the night. None when there is nothing to do for it."""
        bot, day = self.bot, self.bot.o["day"]
        self.watch()
        if not self.phase:
            pick = bot.count("wood_pick") + bot.count("stone_pick")
            if not CALL <= day < LATEST or not pick or self.spot[1] < SURFACE - 2 or bot.order == "stay":
                return self.go_below()
            self.phase, self.began = "come", bot.step
        if self.phase != "over" and self.phase != "shut" and "first_night" in bot.o["milestones"]:
            self.phase = "over"
        if self.phase == "come":
            flat, deep = bot.gap()
            if flat > 6 or deep > 4:
                return bot.beside()
            if not self.under_the_sky(cell(*self.spot)):  # digging already: ask again later
                self.phase = ""
                return self.go_below()
            self.place = cell(*self.spot)
            self.phase = "dig" if self.find_site() else "guard"
        if self.phase in ("dig", "wait", "guard") and self.has_left():
            self.phase = "over"
        if self.phase == "dig":
            act = self.dig()
            if act:
                return act
        if self.phase == "wait":
            act = self.wait()
            if act:
                return act
        if self.phase == "shut":
            return self.until_morning()
        if self.phase == "guard":
            return self.guard()
        return self.go_below()

    def dig(self) -> Act | None:
        bot = self.bot
        if bot.step - self.began > TOO_LONG:
            self.phase = "guard"
            return None
        k = next((k for k in range(LENGTH + 1) if self.stand(k) == bot.me), None)
        if k is None:
            top = self.top
            act = bot.go("stair", lambda c: c == top, lambda c: far(c, top)) or {"name": "wait"}
        elif k < LENGTH:
            n = self.stand(k + 1)
            blocks = [n + Y * up for up in ((2, 1, 0) if k < DOWN else (1, 0))]
            act = next((a for c in blocks if (a := bot.clear(c))), None) or {
                "name": "move",
                "args": {"dir": DIRECTION[self.side]},
            }
        else:
            self.phase, self.below = "wait", bot.step
            return None
        return bot.speak(act, CALLS)

    def wait(self) -> Act | None:
        """At the end of the room, until the person stands in it too. Then it closes the stair."""
        bot = self.bot
        if cell(*self.spot) in (self.stand(DOWN), self.stand(DOWN + 1)):
            for up in range(3):
                door = self.stand(DOOR) + Y * up
                if bot.is_open(door):
                    return bot.fill(door) or {"name": "wait"}
            self.phase = "shut"
        elif bot.o["day"] >= NIGHTFALL and not self.comes():
            self.phase = "guard"
        else:
            return {"name": "wait"}
        return None

    def until_morning(self) -> Act | None:
        bot = self.bot
        if cell(*self.spot) not in self.stair():  # the person has dug a way out
            self.phase = "guard" if self.under_the_sky(cell(*self.spot)) else "over"
            return self.guard() if self.phase == "guard" else None
        if not DAWN <= bot.o["day"] < NOON:
            return bot.speak({"name": "wait"}, SAFE)
        for up in (2, 1, 0):
            act = bot.clear(self.stand(DOOR) + Y * up)
            if act:
                return bot.speak(act, LESSON)
        self.phase = "over"
        return None

    def guard(self) -> Act | None:
        """Stays at the side of a person who did not come. If they set out after all, it leads the way."""
        bot = self.bot
        if DAWN <= bot.o["day"] < NOON:
            self.phase = "over"
            return None
        late = self.top and bot.step - self.moved < 2 and self.returns < RETURNS
        if late and bot.o["day"] >= NIGHTFALL:
            self.returns += 1
            self.phase, self.began = "dig", bot.step
            return self.dig()
        return bot.guard() or bot.beside()

    def tell(self) -> str:
        """What it is doing, in words for the page. Empty when it does nothing for the night."""
        return {
            "come": "Comes to you: the night is near",
            "dig": "Digs a shelter for two. Come down after it!",
            "wait": "Waits for you in the shelter. Come down the stair!",
            "shut": "Is safe down here with you until the morning. Let time pass",
            "guard": "Stays with you through the night",
        }.get(self.phase, "")
