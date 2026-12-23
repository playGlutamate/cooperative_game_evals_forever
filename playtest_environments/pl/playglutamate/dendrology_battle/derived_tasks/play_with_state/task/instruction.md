Win one battle on a Game Boy Advance.

You play the Eastern white pine. Your foe is a Ginkgo. The battle is already on, and it can be won. You have one
attempt: there is no restart, and a lost battle stays lost.

Nobody will explain the rules. We are leaving them out on purpose: working them out from what you see is part of the
task.

- `state` reads what the screen shows, as JSON. It is free.
- `press` presses one to ten buttons in order, and then shows the state. The buttons are `a`, `b`, `up`, `down`,
  `left` and `right`.
- As soon as the game moves on to a new choice, `press` leaves out the rest of your list and says so. Nothing is
  pressed before you have seen what you are choosing.
- The game waits for you. It never moves on by itself.
- You have 120 presses. That is about three times what the battle needs.

You succeed only if the pine wins. Speed earns nothing.

When the battle is over, finish with a short playtest note as your last message. The game's author will read it, so
be honest and specific:

1. Was it fun? Which moment was best, and which was worst?
2. What was confusing, or behaved differently from what you expected?
3. What do you now think the rules are? Say which ones you saw happen and which you are guessing.
