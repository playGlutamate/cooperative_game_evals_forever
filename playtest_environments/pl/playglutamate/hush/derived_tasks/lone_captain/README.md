# One captain, four screens

The same dive as [`four_stations`](../four_stations), with the same cave, rules and verifier, but **one agent sees all
four screens** and gives all four orders. In place of messages to a crew, it writes a captain's log.

It is there to be compared. If a model escapes alone and its crew of four does not, the crew most likely lost it by not
sharing what it knew. If it fails both ways, the plan was the hard part. One attempt at each is too few to tell: run several.

What stays hidden is hidden from the captain too: the fallen rock, and the beast after a loud round.

Other differences remain. The captain gives a round's orders together, where a crew gives them one after another. A crew
has four separate contexts and 80 turns for each player, where the captain has one context and 100 turns. Both have 90
minutes.

The reference dive is the scripted crew's: 17 rounds, two pings, two decoys, no bite. The best possible is 16 rounds
without a bite. What an exact search shows about the cave is in the README of `four_stations`.

## Grading

As in `four_stations`: a pass is a real escape with all three divers, and otherwise each diver aboard earns 0.2. The
verdict has the same metrics. `messages_per_player` counts the log under the fourth station, the helm.

No model has attempted this yet.
