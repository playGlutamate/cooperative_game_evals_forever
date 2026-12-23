"""Stops the blows that are coming, fells the weak foe first, and picks its way and its cards."""

from cards import CARDS, FOES

SEASONS = ("spring", "summer", "autumn", "winter")
# What a card or a charm adds in the first half of the wood. A card below 3 is left where it is.
TASTE = {
    "old_growth": 9, "whole_year": 9, "conkers": 8, "leafstorm": 8, "sunlash": 8, "icicle": 7,
    "smoulder": 6, "swarm": 6,
    "long_day": 6, "deep_roots": 6, "snowdrift": 6, "sapling_shove": 6, "nest": 5, "husk": 5,
    "green_tangle": 4, "frostbite": 4, "windfall": 4, "fresh_shoots": 3, "lean_in": 2, "pull_the_burrs": 1,
    "growth_ring": 9, "clay_cup": 9, "moss_coat": 9, "knotted_rope": 8, "crow_feather": 7,
    "rain_barrel": 5, "sundial": 3, "queen_bee": 2,
}  # fmt: skip
PLACES = {"rest": 3, "market": 2, "charm": 4, "fight": 0, "elite": -12, "boss": 0}
HALF = 10


class Bot:
    def act(self, seen):
        judge = self.worth if seen["fight"] else self.taste
        worths = [judge(seen, option) for option in seen["options"]]
        return worths.index(max(worths)) + 1

    # --- In a fight ---

    def worth(self, seen, option):
        """What playing this card is worth for each sap it costs."""
        if option[0] == "end":
            return 0
        fight = seen["fight"]
        card = CARDS[fight["hand"][option[1]]]
        does = card.does + (card.bloom if card.season == fight["season"] else ())
        target = fight["foes"][option[2]] if option[2] >= 0 else None
        blows = {n: self.blow(fight, foe) for n, foe in enumerate(fight["foes"])}
        missing = max(0, sum(blows.values()) - fight["guard"])
        value = 0
        for name, amount, *more in does:
            times = more[0] if more else 1
            if name in ("hit", "hit_all", "hit_with_guard"):
                if name == "hit_with_guard":
                    amount = fight["guard"] * amount // 100
                for foe in fight["foes"] if name == "hit_all" else [target]:
                    value += self.hit(fight, foe, amount, times, min(missing, self.blow(fight, foe)))
            elif name == "guard":
                value += 2 * min(missing, amount)
            elif name == "heal":
                value += 1.5 * min(amount, seen["max_bark"] - seen["bark"])
            elif name == "burrs":
                value += min(target["bark"], amount * (amount + 1) / 2 * 0.8)
            elif name == "pull_burrs":
                value += min(target["bark"], target["burrs"] * amount) * 0.8
            elif name == "chill":
                value += min(missing, self.blow(fight, target) / 4) + 2
            else:  # what helps in the turns to come counts for more in a long fight
                long = sum(foe["bark"] for foe in fight["foes"]) > 25
                value += (
                    amount
                    * {"vigour": 6, "roots": 5, "brittle": 4, "draw": 3, "sap": 5, "thorns": 1}.get(name, 0)
                    * long
                )
        return value / max(card.cost, 0.5)

    def blow(self, fight, foe):
        """What this foe hits for when the turn ends."""
        if foe["bark"] <= 0:
            return 0
        plan = FOES[foe["kind"]].plan
        whole = 0
        for name, amount, *more in plan[foe["step"] % len(plan)]:
            if name == "hit":
                amount += foe["vigour"]
                amount = amount * 3 // 4 if foe["chill"] else amount
                amount = amount * 3 // 2 if fight["cracked"] else amount
                whole += amount * (more[0] if more else 1)
        return whole

    def hit(self, fight, foe, amount, times, saved):
        """Bark that the foe loses, and more if it falls, because then it does not strike."""
        amount += fight["vigour"]
        amount = amount * 3 // 4 if fight["damp"] else amount
        amount = amount * 3 // 2 if foe["brittle"] else amount
        lost = max(0, amount * times - foe["guard"])
        if foe["bark"] <= 0:
            return 0
        if lost >= foe["bark"]:
            return foe["bark"] + 4 + 2 * saved
        return lost + (
            1 - foe["bark"] / foe["max_bark"]
        )  # of two equal blows, the one on the foe that is nearly down

    # --- Between fights ---

    def taste(self, seen, option):
        what, *rest = option
        hurt = 1 - seen["bark"] / seen["max_bark"]
        if what == "go":
            return self.way(seen, seen["floor"], rest[0], hurt)
        if what in ("take", "buy"):
            return TASTE[rest[0]] - 2.5
        if what == "heal":
            return 1 if hurt > 0.3 else -1
        if what == "graft":
            return TASTE.get(rest[0], 3)
        if what == "prune":
            return {"twig_jab": 2, "bark_up": 1}.get(rest[0], -TASTE.get(rest[0], 0))
        return {"choose_prune": 0.4}.get(what, 0)

    def way(self, seen, floor, lane, hurt):
        """The best sum of places from here to the middle of the wood."""
        place = seen["map"][floor][lane]
        here = PLACES[place["kind"]] + (8 * hurt if place["kind"] == "rest" else 0)
        if floor + 1 >= HALF:
            return here
        return here + 0.8 * max(self.way(seen, floor + 1, on, hurt) for on in place["to"])
