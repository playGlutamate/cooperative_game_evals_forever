# Is the film fun?

You have made a short, a trailer or a clip of your game. Before you post it, a panel of viewers can tell you where it loses them, and
which of two versions they would rather have seen.

**The viewers are not people.** They are one model in several roles. **Nobody has shown that their scores or choices agree with what
real viewers do**, and we have not measured it either. They do not hear the sound, and they see still pictures, not movement. Use them to find
the seconds worth a second look. When you have real numbers, [hold the verdicts against them](#were-they-right).

You need [ffmpeg](https://ffmpeg.org/download.html). What can be counted without any opinion, such as cuts, loudness and the first
movement, is the work of another command: `playtester watch film.mp4`.

## Which of two films?

```bash
playtester prefer a.mp4 b.mp4 --estimate    # what it may cost. Spends nothing
playtester prefer a.mp4 b.mp4
```

This is the verdict to go by. Models tend to be kind, and give most things the same good score. Between two films they have to choose, or say
`neither`. So that the choice means something:

- **Blind.** No viewer hears a file name, or which film is the new one.
- **Both ways round.** Each viewer sees A before B, and in a new conversation B before A. The order of all questions is shuffled.
- **Only the same answer both times counts.** A viewer that names the first film both times has named two different films, and is
  `unsettled`.
- **A film wins if more than half of all votes named it both ways round.** Otherwise there is no winner, which is a result too.
- **A choice needs a reason with a time.** Each reason names a picture that the viewer was shown. Code drops the others, and refuses a choice
  that has none left.

It prints how often viewers gave the same answer both ways round, how often they chose whatever came first, and how often two viewers agree.
Each criterion gets a choice of its own, so you see that one film is funnier and the other easier to understand. A viewer hears the criteria
only after it has chosen, so they cannot sway the choice.

To learn how much noise there is, compare a film with itself: `playtester prefer a.mp4 a.mp4`. Every vote for one side is noise.
`--rounds 3` asks everybody three times both ways, and costs three times as much. More rounds make the model's opinion clearer, not
truer.

## Where does it lose them?

```bash
playtester review film.mp4
```

Each viewer gets the film in pieces: four pictures a second for the first two seconds, then two a second, with the time printed
above each. Before it gets the next piece, it says what it felt and whether it is still there, so it cannot know how the film goes on.
At the end it tells what happened in its own words, and what it would do now. Only then does it hear by which criteria the film is judged:
before, they would tell it what to look for. You get:

- **at which second each viewer would have swiped away, and why**
- **what each one understood.** If that is not your story, the pictures do not tell it
- **marks**: a smile, a laugh, boredom, confusion and so on, each with its second and what in the picture set it off
- **moments that two or more viewers marked**, and whether they felt the same there
- **how far apart the scores are.** If all of them lie close together, it says so: then they tell you nothing

**Every mark must name a time that is printed on a picture this viewer had been shown by then.** Code throws away the rest and says how many.
It cannot check that the words about a picture are true: open the film at that second and look.

## The viewers

| Name | Taste |
|---|---|
| `scroller` | Waits for a bus and gives a film two seconds |
| `soft-spot` | Is here for small cute things, and hard to fool |
| `joke-lover` | Watches for the timing |
| `player` | Plays games, and smells advertising |
| `animator` | Sees how it is made |

`--viewer scroller --viewer player` asks only these. `--viewer grandma.md` takes a text file of your own, whose first line is
`# Grandma: likes cats`. We made these five up. They are not based on a study of who watches films.

## Judge by your own criteria

Ours are `hook`, `clear`, `charm`, `laugh`, `payoff` and `again`. `--criteria film.toml` takes a file of your own, written
[as for a game](is-it-fun.md#judge-by-your-own-criteria). With `ours = true` it adds to these six. **Take no example from a film that you
will ask about**: it tells the viewer the answer to that question.

Each verdict has a `fingerprint` of the viewers, the criteria and the words that were asked. **Compare the scores of two reviews only if it is the same**,
and only if the same model watched.

## Without calling a model: by hand

An agent that you are already working with can look at the pictures itself. This needs no key, and nothing is sent by us:

```bash
playtester prefer a.mp4 b.mp4 --by-hand packet    # writes one folder for each question
playtester prefer --read packet                   # checks the answers and adds them up
```

Each folder holds the pictures and an `ASK.md` with the question and the form of the answer, as JSON Schema. The criteria wait in
`QUESTIONS.md`, to be opened last. Whoever answers writes `answer.json` beside them. The same code checks it as for a model,
and names each answer that it refuses, with the reason. `playtester review` takes the same two flags.

**Give each folder to a fresh session.** One that has seen the films before knows them, and will repeat itself: every answer says
who gave it, and the result tells you how many votes had one session for both ways round, and when a single session
gave all answers. By hand, nobody can prove that a session looked at the pictures in order, or that it did not open `packet.json`, which says which film is which.

## What it looks like

**This is an example with made-up answers. No model and no person gave them:**

```text
THIS IS AN EXAMPLE, NOT A RESULT

one: old.mp4
two: new.mp4

new.mp4: 3 of 5 votes, both ways round.

            one  two  neither  unsettled  winner
overall       0    3        1          1  two
hook          0    4        1          0  two
laugh         1    1        2          1  -

Same answer both ways round: 80%. Below 100%, the place decided too.
Chose the film that came first: 62%. Without a habit it is 50%.
Two viewers gave the same answer in 30% of all pairs of viewers.
```

`--read packet --example` puts that line above answers that you made up, and the mark `"example": true` into the file.

## Were they right?

After you have posted some films, write down what happened. `film` is the file name, or the first eight or more characters of its
sha256, which stands in every verdict:

```text
film,likes_per_view,watched_share
old.mp4,0.031,0.44
new.mp4,0.052,0.61
```

*(These numbers are made up.)*

```bash
playtester reality film-verdicts --results results.csv --measure likes_per_view
```

For comparisons it counts how often the winner did better, and how often a thrown coin would get as far from half. For reviews it says whether the
scores put the films into the same order as the viewers did (Spearman's rho). Under ten films or pairs it says `TOO FEW`,
whatever the number looks like. Examples, and comparisons of a film with itself, are left out.

A film also does well because of its day, its title or its sound. Compare films that were posted in the same way and are equally old, and
decide which measure counts before you look.

**If the verdicts are no better than a coin, stop using them for that.** The marks may still help you to find a text that nobody can read.

## The files

`review.json` has the schema `playtester-film-review/1` and `preference.json` has `playtester-film-preference/1`. Both lie in
`film-verdicts/<name>/` beside the pictures that the viewers saw, or in your packet. They name each film by its sha256, as
`playtester watch` does, so that you can put opinion and measurement side by side.

**What leaves your machine:** the pictures of the film go to the model that watches, on your own account. By hand, we send nothing.
`playtester reality` works on your machine alone.
