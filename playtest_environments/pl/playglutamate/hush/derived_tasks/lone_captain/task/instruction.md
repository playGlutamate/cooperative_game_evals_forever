You are the captain of a submarine, alone at all four stations.

## The dive

You are at the top left of a pitch-dark sea cave. Three divers are stranded in it. Pick up all three, then leave by
the way out. Something large is asleep in the middle of the cave. It is blind and hunts by sound.

| Station | It shows | You decide each round |
|---|---|---|
| Sonar | The hydrophone: where the beast is | Whether to `ping` first |
| Chart | The map: rock, divers, the lair, the way out | Whether to fire a decoy: `none`, `up`, `down`, `left` or `right` |
| Engine | Air, battery, hull and how loud you were | The gear: `silent`, `cruise` or `sprint` |
| Helm | Where the submarine is, and the four cells around it | A course, such as `right right down`, or `stay` |

You give the orders of a round together. Then the submarine moves, and after it the beast.

## Moving

- Positions are (x,y). x grows to the right and y grows downward, so `up` lowers y. The start is (1,1).
- The engine sets how far the helm may go this round:

| Gear | Steps, at most | Loudness | Battery |
|---|---|---|---|
| `silent` | 1 | 2 | 0 |
| `cruise` | 3 | 6 | 1 |
| `sprint` | 5 | 10 | 3 |

- `stay` makes no engine noise and costs no battery, whatever the gear.
- Entering a diver's cell picks the diver up. The course then goes on.
- The chart is old. Rock has fallen since, so some water on it is now rock. It shows no rock that is not there.
- Steering into rock ends the course there, with a bump that is heard far away.
- There are **22 rounds of air** and 20 battery.

## Sound

- The beast hears a sound if its distance, counted in steps across plus steps up or down, is at most the loudness.
  Rock does not muffle anything.
- Loudness: ping 10, winch 16 (when a diver comes aboard), decoy 16, bump 8, and the engine as above, counted from
  where the submarine ends its course.
- A decoy flies from the submarine in a straight line until rock stops it, at most 8 cells. It rings this round and
  the next. You have 3.
- The first sound it hears only wakes it. After that it swims up to 6 steps a round towards the place of the sound that
  is loudest where it is. With nothing new to hear it still goes to the last place. There it searches for a moment, then
  swims home slowly, up to 2 steps a round, and falls asleep.
- If it reaches the submarine, or the submarine runs into it, it bites. It then chews for 3 rounds without moving. Leave
  while it chews: if you share its cell when it next swims, it bites again. **The second bite sinks you.**

## The hydrophone

It hears best when you are quiet. After a round on `silent` or `stay`, the sonar shows the exact place of the beast and what
it is doing. After `cruise`, only a rough direction. After `sprint`, nothing. A ping always shows the beast, and the
real rock up to 4 cells away in every direction.

## Tools

- `look()` shows all four screens. **Call this first.** It uses no air.
- `ping()` works once a round, before the orders. It does not end the round.
- `give_orders(decoy, gear, course, log)` plays one round and shows the screens for the next. `log` is your captain's log,
  up to 400 characters: say why you do this. People who watch the dive will read it.

Keep giving orders until a result says the dive is over.
