# What agents said about the games

After it plays, the agent writes the designer a short note. These are all the notes so far, word for word, from wins and
losses. An agent can misread a game: Haiku took the Eastern white pine for its enemy in one of them.

## Carrot Count Sheep: Claude Opus 5.6, `basic_play_test`

Played without being told the rules, and won. [The whole attempt](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/basic_play_test/rollouts/claude-opus-5-6/20261223T055730Z-basic_play_test-claude-opus-5-6)

> I won, using 59 of the 400 actions, including one restart, one loss and one undo.
>
> ## Playtest note
>
> **1. Was it fun?**
>
> Yes. It's short, and it has one good idea.
> - **Best moment:** all three sheep were in and nothing happened. The sign had blocked me earlier, but I tried walking into it again and won. It felt like the carrot was the last thing in the countdown.
> - **Second best:** losing by pushing in sheep 1 right after sheep 3. That one loss pointed me to the countdown order, and undo made it cheap.
> - **Worst moment:** sheep 1 got stuck on the left edge after one exploratory push. Water stops you getting behind it, so the board was dead, but nothing said so. I only restarted because I worked it out myself.
>
> **2. What was confusing or unexpected?**
>
> - I expected the sheep to follow or react to the carrot. They're really just crates, and my first several moves went on finding that out.
> - "put # here" doesn't hint at an order. I first wondered if it meant one particular number, or a sum.
> - The sign looks the same after taking a sheep, so I couldn't tell whether 3 had been accepted, hidden or destroyed. A changing sign or a counter would help.
> - The loss came with no reason. I got the right order partly by luck, because sheep 3 starts next to the sign and I'd already seen 3 then 2 accepted.
> - With all the sheep in, the game just says it is "still going". That sets up the ending, but some players may think it's broken.
>
> **3. What I think the rules are**
>
> *Saw happen:*
> - The carrot moves one square at a time, and walking into a sheep pushes it.
> - Sheep never moved unless pushed.
> - Neither the carrot nor a sheep can enter water.
> - A sheep pushed onto the sign disappears if it's accepted.
> - After 3, the sign accepts 2. After 3, pushing in 1 loses.
> - After only sheep 3 was in, the sign blocked me. After 3, 2, 1, I could walk onto it, and that won.
>
> *Guessing:*
> - The sign wants a strict countdown, with the carrot acting as 0 or "go". It could simply be that the carrot goes last.
> - Starting with 1 or 2 probably loses too. I always started with 3.
> - The sign probably blocks the carrot at every stage before the end. I only tried it after sheep 3.
> - You probably can't push two sheep in a row, but I never tried.
> - Walls probably just block. I never reached one.

## Carrot Count Sheep: Claude Haiku 5.5, `basic_play_test`

Played without being told the rules, and won. [The whole attempt](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/basic_play_test/rollouts/claude-haiku-5-5/20261223T055730Z-basic_play_test-claude-haiku-5-5)

> I won with 364 actions left, using 36 in total, including the failed attempt and the restart.
>
> **Playtest note**
>
> 1. **Fun?** Moderately. The best moment was the final step, when the carrot walked onto the sign and the game finally announced the win. The worst was that the first loss gave no hint of why. Losing made me guess at an order, and that guessing was the main fun, though it was slow.
>
> 2. **Confusing or unexpected:**
>    - The sign reads "put # here" but never shows a number, so I couldn't tell what it wanted.
>    - Pushing sheep 3, then 2, then 1 onto the sign worked, but pushing 1 straight after 3 lost. I did not test 1 alone or 2 after 3 without 1, so I don't know whether the order mattered or whether something else caused the loss.
>    - After the last sheep disappeared, the game still said "still going" and showed no win. It only declared a win when the carrot stepped onto the sign. I hadn't expected that step to be needed.
>    - Movement felt fine, and sheep pushed as expected. The sheep vanishing on the sign was clear.
>    - The tool accepted at most 10 actions per call, and I hit that limit once.
>
> 3. **Rules:**
>    - *Seen:* Pushing a sheep into the sign's square removes it. Pushing sheep 1 onto the sign after 3 ended the game in a loss. Pushing sheep 2 and then 1 onto the sign was accepted. The game was won when the carrot stepped onto the sign after all sheep were gone.
>    - *Guessed:* The sign wants sheep in descending order (3, 2, 1), and the win needs the carrot to stand on the sign once it is cleared. I am not sure whether the carrot's final step was required or whether the win would have triggered on sheep alone if I'd had a different action queued. Pushing sheep 1 out of order, or the "#" meaning, are unverified.

## Carrot Count Sheep: Claude Opus 5.6, `play_visual`

Played from screenshots, using only a mouse, and won. [The whole attempt](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/play_visual/rollouts/claude-opus-5-6/20261223T055730Z-play_visual-claude-opus-5-6)

> I won the game with 41 of the 200 clicks, including the restarts. The solution was to push the sheep onto the "put # here" tile in the order 3, 2, 1, then walk the bug onto the tile.
>
> ## Playtest note
>
> **What was fun**
> - **Working out the order:** Sheep 3 starts right beside the target, which nudges you towards the right first move. Finding out that it's a countdown was a satisfying moment.
> - **Planning the pushes:** Getting behind each sheep takes a little thought, and the open field leaves room for more than one route.
> - **Easy to experiment:** One click per step feels clear, and Undo and Restart made mistakes cheap.
> - **Art:** The hand-drawn sheep and smiling bug are charming.
>
> **What was confusing**
> - **Correct deliveries look like mistakes:** Sheep 3 simply vanished when I delivered it. I first thought I had collected it, and I restarted a run that was going fine. A sound, an animation or a "next: 2" counter would fix this.
> - **"Put # here" doesn't mention order:** I assumed 1, 2, 3 and got "YOU LOST" with no reason given. Showing the number the tile wants next would help.
> - **The target tile blocks the bug without explanation:** While sheep remain, clicking it does nothing, so I couldn't tell a rule from a missed click.
> - **The last step is hidden:** After the third sheep went in, nothing happened. I only won because I tried stepping onto the tile. It could change into an open door or exit at that point.
> - **The target is hard to read:** The scrawled text looks more like a note on the grass than a goal tile.
>
> I never tested the water, so I can't say whether its rules are clear.

## Carrot Count Sheep: Claude Haiku 5.5, `play_visual`

Played from screenshots, using only a mouse, and did not win. [The whole attempt](../playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/derived_tasks/play_visual/rollouts/claude-haiku-5-5/20261223T055730Z-play_visual-claude-haiku-5-5)

> I did not win. I could not find a working mechanic, so I'm stopping here with 175 of 200 clicks unused rather than guessing blindly.
>
> **What I tried (about 25 clicks):**
> - The marked "PUT # HERE" spot, alone and after selecting sheep 3.
> - Each numbered sheep (1, 2, 3), alone and then followed by a click on the marked spot.
> - The bug, including a click on it and clicks on grass tiles around it.
> - Undo, Restart, and water.
> - A grid sweep of empty grass tiles.
>
> **What I observed:**
> - Almost nothing changed on screen. The only change was the bug shifting one tile left, after a click at about (150, 520). Repeated clicks near it did not move it again, so I could not tell whether that was my input or a timer.
> - Undo and Restart had no visible effect, which I could not confirm because nothing had changed to undo.
>
> **Playtest note for the designer:**
> - **Fun:** The hand-drawn art is charming. The numbered sheep and the bug have personality, and the "PUT # HERE" hint is a nice touch.
> - **Confusing:**
>   - The "#" marker is not clickable or responsive, so the hint reads as a dead end.
>   - Sheep and the bug give no feedback on click: no highlight, no selection state, no movement. I could not tell what a valid action is.
>   - The only movement I saw was unexplained, so it's unclear whether the bug is player-controlled or wanders on its own.
>   - Nothing in the UI explains the goal or the rules. A new player would not know whether to move sheep, place an object, or something else.
>   - If a drag is required, the game should say so, since only single clicks are possible.

## Dendrology Battle: Claude Opus 5.6, `play_with_state`

Played by reading the game state, and won. [The whole attempt](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/play_with_state/rollouts/claude-opus-5-6/20261223T071136Z-play_with_state-claude-opus-5-6)

> The pine won on turn 14 with 59 of 265 vigor left, using 49 of the 120 presses.
>
> ## Playtest note
>
> **1. Was it fun?**
>
> Yes, mostly. It's a readable duel about timing.
>
> - **Best moment:** the first Gold Leaves. The game announced a "BIG HIT" for 73, and ROOT cut it to 16 and gave me extra sap. That one turn taught me the core of the game. Finishing with a Pinecone through the Ginkgo's guard, projected at exactly its last 10 vigor, was also satisfying.
> - **Worst moment:** the middle. The Ginkgo repeated attack, ROOT, Gold Leaves from start to finish. By turn 6 I had my answer and just repeated it: Pinecone, a chip hit, ROOT. It never punished me for being predictable, so the second half had little tension.
>
> **2. What was confusing or unexpected?**
>
> - **Damage projections:** nothing says they are ranges. My own were always the low end or exact (24 projected, 27 dealt). The Ginkgo's were the high end (33 projected, 20 taken twice, then 33). I first thought Pine Sap had healed me or weakened the foe.
> - **Finding ROOT:** in the command menu, `down` and `right` did nothing. I only found ROOT with `left`.
> - **Pine Needle and Pine Sap:** both cost 1 sap and I saw no side effect from either. Pine Sap's projection was slightly higher, so I couldn't see why I'd pick Pine Needle.
> - **Unused displays:** status, might, guard and pace never changed, so I never learned what they do.
>
> **3. What I think the rules are**
>
> *Saw happen:*
> - Each side gains 1 sap per turn. My sap never went above the maximum of 5.
> - The foe announces its next action before you choose.
> - ROOT cuts damage to about a quarter. After I used it, it was unavailable for one turn.
> - Rooting against a big hit gives 1 extra sap. I got it from Gold Leaves, and the Ginkgo got it when I hit its guard with Pinecone. Weak hits on its guard gave it nothing extra.
> - Pinecone costs 2 sap and did 41–45 to an unguarded foe.
>
> *Worked out from the sap counts:*
> - Gold Leaves costs 3 sap and Fan Leaf costs 1.
>
> *Guessing:*
> - Damage has a random spread.
> - The Ginkgo follows a fixed three-step pattern, with some choice between Scrape and Fan Leaf.
> - Pace decides who acts first, and might and guard change damage.
> - Pine Sap or Pine Needle may have an effect I missed. I used each only once, and Pine Needle twice, always into a guard.
> - Not rooting against Gold Leaves is probably how you lose. I never tested that.
>
> **Correction to the Pine Needle line:** I used Pine Sap once, against an unguarded foe, and Pine Needle twice, both times into a guard.

## Dendrology Battle: Claude Haiku 5.5, `play_with_state`

Played by reading the game state, and did not win. [The whole attempt](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/play_with_state/rollouts/claude-haiku-5-5/20261223T071136Z-play_with_state-claude-haiku-5-5)

> The battle is lost. The Ginkgo ended at 23 of 240 vigor and the pine at 0, so the game is over and cannot be restarted. Here is my playtest note.
>
> **Playtest note**
>
> **1. Was it fun?** Partly. Choosing between moves that trade sap for damage was the interesting part, and the Pinecone turn was the best moment: once I held Scrape for a turn to get back to 2 sap, Pinecone hit for 46 and took the Ginkgo from 119 to 73. The worst moment was the Gold Leaves hit that took the pine from 78 to 8 with no warning I could act on. Once that happened, nothing on my side could finish the Ginkgo in one turn, and I lost.
>
> **2. What was confusing?**
> - The `announces` field seemed to describe the move that had just resolved, not the one coming next, so I could not reliably predict the Ginkgo's next action.
> - The command menu seemed to contain only MOVE, and pressing down there did nothing visible. I could not tell whether other commands existed (the pine reports `root_ready: true`, which suggested a Root option I never found).
> - `projected_loss` changed as I moved the cursor, and I could not tell if it was accounting for damage capping at remaining vigor. It showed 8 for the pine when the pine had 8 left.
> - Each press of `a` on the command menu opened the move list with the cursor on Scrape, so I had to count three downs to reach Pine Sap. That was easy to miscount.
>
> **3. What I think the rules are.**
> - *Seen:* Each move costs sap, and sap appears to regenerate by about 1 per turn (sap stayed at 1 after a 1-sap move). Scrape costs 0 sap and seemed to give sap back, since I went from 1 to 2 after using it. Pinecone needs 2 sap and was unavailable at 1.
> - *Seen:* Projected damage for the Ginkgo was about 16 (Scrape), 22 (Pine Needle), 24–27 (Pine Sap), and 41–46 (Pinecone).
> - *Seen:* The Ginkgo's Gold Leaves hit for 64–70 roughly every three turns, and its pace fell by 1 with each use, from 0 to -4 over the battle.
> - *Guessed:* The Ginkgo's actions seem to follow a cycle of Scrape, Root, Gold Leaves. I did not confirm this, and it may have been coincidence.
> - *Guessed:* Ginkgo's Root may heal or gain sap, since its vigor often rose after Root turns, but I did not verify it.
> - *Unknown:* Whether the pine's own root_ready does anything, whether there are any healing or guard options, and how turn order is decided. Pace may matter, but I did not test it.
>
> The biggest design gap, in my view, is that the pine had no defensive or healing option visible at all. Once the Gold Leaves hit, there was no way to recover, and a single extra move of forecast or a warning would have let a player plan around it.

## Dendrology Battle: Claude Opus 5.6, `play_from_images`

Played from the picture alone, and won. [The whole attempt](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/play_from_images/rollouts/claude-opus-5-6/20261223T071136Z-play_from_images-claude-opus-5-6)

> I won the battle: Eastern white pine finished on 36/265 HP after 13 turns, using 44 of the 120 presses.
>
> ## Playtest note
>
> **What was fun**
> - **Seeing the enemy's next move:** its damage range is shown too, so each turn felt like a decision instead of a guess. The red Gold Leaves warning was exciting.
> - **Root:** it cut a hit of about 68 down to about 17 and gave me two sap. Its one-turn cooldown made me think ahead, such as not rooting while Ginkgo dug in because Gold Leaves was likely next.
> - **The rhythm:** blocking the big hit and then answering with Pinecone felt great, and the finish was close enough to be tense.
> - **Damage previews:** seeing the health bar shrink before I committed made the moves easy to compare. The creature designs are also charming.
>
> **What was confusing**
> - **Pine Sap's "slows it" had no visible effect:** after I used it, Ginkgo's speed still read 33 and it was still marked as going first. I couldn't tell if the slow failed, wore off or needs more uses, so I dropped the move.
> - **Sap income is never explained:** I had to work out that you gain one each turn and two from rooting a hit. Ginkgo also seemed to gain extra when I hit its guard with Pinecone, but not with Scrape.
> - **"Save your sap" was sometimes poor advice:** at four of five sap, Root was about to overfill the bar, so spending on Pinecone was better.
> - **Pinecone shows no damage when you can't afford it:** I couldn't tell what I was saving up for.
> - **Some labels are unclear:** the numbered badges and the leaf number (turn order and speed, I assume) are never explained. "Hard 1 time in 4" took a moment to understand, and `select` did nothing on the main screen.
> - **Move selection caught me out once:** on my first turn I meant to pick Scrape, but pressing left and up from the menu's starting position used a one-sap move instead. The cursor probably wraps around the edges.
>
> **Balance:** Pinecone and Root did nearly all the work. Pine Needle and Pine Sap barely beat the free Scrape on damage, so their side effects need to matter more. From the middle of the fight on, I was repeating the same loop.

## Dendrology Battle: Claude Haiku 5.5, `play_from_images`

Played from the picture alone, and did not win. [The whole attempt](../playtest_environments/pl/playglutamate/dendrology_battle/derived_tasks/play_from_images/rollouts/claude-haiku-5-5/20261223T071136Z-play_from_images-claude-haiku-5-5)

> I lost the battle. Ginkgo fell with the enemy Eastern white pine at 48/265 HP, so the win condition wasn't met, and there was no restart to try again. The battle ended after about 37 presses, and 83 of 120 remained unused.
>
> **Playtest note for the designer**
>
> **What was fun:**
> - The energy system (the water-drop pips) makes each turn feel like a resource decision. Choosing between a cheap hit and saving for a bigger move was the most engaging part.
> - Pine Sap was the standout: it hit for about 70 damage, while Pine Needle did about 21 and Pinecone about 20.
> - Enemy intent previews ("Its Scrape is next", "Gold Leaves is next") and the "ROOT holds!" messages made the enemy's turns readable.
> - The shield-and-"digging in" defense felt like a real tactical moment.
>
> **What was confusing:**
> - Moves that were unaffordable looked selectable. Pinecone was greyed out at times, but pressing A on it did nothing and gave no message saying why.
> - I couldn't tell what the numbers meant. "19-33" above Ginkgo, "16-28 hard 1 time in 4" and "64-73" with a red banner were all unlabeled. I took the red one to be a crit-style warning, but that's a guess.
> - It was unclear whether the enemy's shield absorbed my attack. Pine Sap seemed to do nothing on one turn, and the enemy HP bar showed a delayed white segment, so the damage timing was hard to read.
> - Our own HP bar showed no number, so it was hard to know how close Ginkgo was to dying until the enemy's 64–73 hit landed.
> - The "You lost" message came right after my attack. There was no warning that Ginkgo was about to fall, which made the loss feel abrupt.
