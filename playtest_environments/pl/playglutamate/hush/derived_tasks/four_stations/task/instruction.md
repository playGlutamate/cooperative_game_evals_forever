You are **player {{player}}** of four in a submarine. The other three are separate agents. You all win together or
lose together. You cannot see their thoughts or their screens. The only way to talk is the message you send with each
order.

## The dive

You are at the top left of a pitch-dark sea cave. Three divers are stranded in it. Pick up all three, then leave by
the way out. Something large is asleep in the middle of the cave. It is blind and hunts by sound.

| Player | Station | Only you see | Your order each round |
|---|---|---|---|
| 1 | Sonar | The hydrophone: where the beast is | `listen`, and before that you may `ping` |
| 2 | Chart | The map: rock, divers, the lair, the way out | `hold`, or fire a decoy: `decoy_up`, `decoy_down`, `decoy_left`, `decoy_right` |
| 3 | Engine | Air, battery, hull and how loud you were | `silent`, `cruise` or `sprint` |
| 4 | Helm | Where the submarine is, and the four cells around it | A course, such as `right right down`, or `stay` |

Every round goes 1, 2, 3, 4. Then the submarine moves, and after it the beast. Nobody else is told your order, so say
what matters in your message.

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

It hears best when you are quiet. After a round on `silent` or `stay`, Sonar gets the exact place of the beast and what
it is doing. After `cruise`, only a rough direction. After `sprint`, nothing. A ping always shows the beast, and the
real rock up to 4 cells away in every direction.

## Tools

- `wait_for_turn()` waits for your turn, then shows your screen and the messages since your last turn. **Call this
  first.**
- `take_turn(order, message)` gives your order. It then waits by itself and returns what you see at your next turn, so
  you do not need `wait_for_turn` again. Messages can be up to 400 characters.
- `ping()` is for Sonar only, on its turn, once a round at most. It does not end the turn.

If a player stops playing early, their station stands idle: no pings, no decoys, `silent`, or `stay`. Keep taking your
turns until a result says the dive is over.
