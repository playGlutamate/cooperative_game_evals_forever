"""The first try with one repair: it goes around hard fights and rests when it is hurt."""

from cards import CARDS, FOES


def total(effects, name):
    return sum(e[1] * (e[2] if len(e) == 3 else 1) for e in effects if e[0] == name)


class Bot:
    def act(self, seen):
        options = seen["options"]
        if seen["fight"]:
            worths = [self.worth(seen, option) for option in options]
        else:
            worths = [self.taste(seen, option) for option in options]
        return worths.index(max(worths)) + 1

    def worth(self, seen, option):
        if option[0] == "end":
            return 0
        fight = seen["fight"]
        card = CARDS[fight["hand"][option[1]]]
        does = card.does + (card.bloom if card.season == fight["season"] else ())
        missing = max(0, self.blows(fight) - fight["guard"])
        return total(does, "hit") + total(does, "hit_all") + 2 * min(missing, total(does, "guard"))

    def blows(self, fight):
        coming = 0
        for foe in fight["foes"]:
            if foe["bark"] > 0:
                plan = FOES[foe["kind"]].plan
                coming += total(plan[foe["step"] % len(plan)], "hit")
        return coming

    def taste(self, seen, option):
        if option[0] == "go":
            kind = seen["map"][seen["floor"]][option[1]]["kind"]
            return {"elite": -1, "rest": 1 if seen["bark"] < 45 else 0}.get(kind, 0)
        return 0
