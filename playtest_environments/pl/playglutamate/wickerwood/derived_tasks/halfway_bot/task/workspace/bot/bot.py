"""A small bot that plays cards without looking at what the foes are about to do."""

from cards import CARDS


class Bot:
    def act(self, seen):
        """Called for every pick. Returns the number of one of seen["options"], counted from 1."""
        options = seen["options"]
        if seen["fight"]:
            worths = [self.worth(seen, option) for option in options]
        else:
            worths = [self.taste(seen, option) for option in options]
        return worths.index(max(worths)) + 1

    def worth(self, seen, option):
        """In a fight: how good it is to play this card now. 0 is as good as ending the turn."""
        if option[0] == "end":
            return 0
        # option[1] is the card's place in the hand, and option[2] the foe it is aimed at, or -1.
        card = CARDS[seen["fight"]["hand"][option[1]]]
        return card.cost  # the dearest card first

    def taste(self, seen, option):
        """Between fights: how good this way, card, charm or rest is. All are the same to this bot."""
        return 0
