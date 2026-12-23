"""Your learner. See the instructions for what it is asked and what it may answer."""


class Learner:
    def act(self, asked: dict) -> dict:
        return {
            "choose": {
                "circle_distance": 4,
                "charge_distance": 4,
                "rest_distance": 4,
                "circle_strike": 0,
                "charge_strike": 0,
                "rest_strike": 0,
            }
        }
