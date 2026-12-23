# When a pull request arrives

For whoever looks after this repository. The programs check whether a thing works. You check whether it is honest, safe and
kind, and you give an answer. Try to give it within a day or two, even if it is only "I will look on Saturday": a first
contribution that hears nothing is often the last one.

| What arrives | Commands take | With reading, about |
|---|---|---|
| [A level](#a-level) | 1 second | 3 minutes |
| [A record](#a-record) | none | 5 minutes |
| [A game or a task](#a-game-or-a-task) | none | 30 minutes, 5 of them playing |
| [An attempt](#an-attempt) | none | 10 minutes |
| [Anything else](#anything-else) | none | as long as the change is |

*GitHub runs the checks, so they cost you nothing. The minutes are our guess: correct them when you know better.*

## First, for every pull request

1. **Look at the list of files.** Is each one there for a reason? A level or a record is one text file, and perhaps a line in
   `CONTRIBUTORS.md`.
2. **Start the checks.** On somebody's first pull request, GitHub normally waits until you press **Approve and run workflows**.
   Until then nothing happens, and the newcomer does not know why. Our checks have no secrets and can only read, so a bad pull
   request can waste minutes there, but not change this repository.
3. **Read every line that a computer will run**, before you run or merge anything. Some files can change what the checks do, so
   look longest at those: `.github/`, `.devcontainer/`, `core/`, `tests/`, every `conftest.py`, `pyproject.toml`, `uv.lock`,
   `.gitattributes`, `.gitmodules`, Dockerfiles and scripts. A test that was made weaker is the quietest way to a green check.
4. **Wait for green**, `plan` included. If `plan` is red, the other jobs show as skipped, and that is not a pass.
5. **Look again before you merge.** If commits came after your reading, read those too.

**Do not run a stranger's code on your computer before you have read it.** `play`, `probe` and `pytest` all run the game's Python
with your rights. A codespace keeps it away from your files, but not from this repository, because it holds a token of yours. And
one that is opened on the pull request runs that code at once. So read first, then open the codespace on `main` and fetch the pull
request there.

To fetch a pull request, with its number in place of `123`:

```bash
git fetch origin pull/123/head
git switch --detach FETCH_HEAD
```

`git switch main` brings you back.

## A level

One text file in `community_levels/`. If the pull request changes nothing else, there is no program in it, and you can play it at
once:

```bash
cd playtest_environments/pl/playglutamate/carrot_count_sheep_level_1/community_levels
uv run python level.py check yo/yourname/first_steps.txt
uv run python level.py play yo/yourname/first_steps.txt
```

Put the file that was sent in place of `yo/yourname/first_steps.txt`.

- **The checks prove** that it can be won, and that it lies in the folder of the name after `by=`.
- **Only you can see** whether the title is fit for everybody, and whether that name is the person who sent it: both appear in the
  game. Another name can be fine, such as a friend's, so ask without accusing: "The level says `by=moss`. Is that you, or
  did somebody else make it? I only want the right name in the game."

It does not have to be good. Merge it, and say which moment you liked.

## A record

One file in a `records/` folder, named by its number and its author.

- **The checks prove** the number in the name. They do not ask whether it beats the others, or who made it.
- **Only you can see** whether the name is the sender's, whether the pull request says how it was made, and whether it is an old
  record with a small change. Open both files side by side.

After you merge a new best, change the number wherever we show it. The old one finds the places:

```bash
git grep -n "341" -- "*.md" ":!*/task/*"
```

This leaves out `task/` folders, which must not change once a task has attempts.

## A game or a task

The largest gift, and the longest look. In this order, so that you can stop early:

1. **Rights.** Does its `README.md` say who made the art, sound and names, and under which license? If you recognise a famous
   character or tune, ask. Without the rights, nothing else matters.
2. **Read the code**, and the Dockerfiles. If the contributor began with `core.cli new`, most of it is ours: compare it with
   `core/templates/`.
3. **Play it** for five minutes, without reading how. Note the first moment that confuses you: that note is worth more to its
   maker than any remark about code.

   ```bash
   uv run python -m core.cli play <game>
   ```

4. **Read the prompt** in `task/instruction.md` as if you knew nothing. Then try to win without playing, with the table in
   [Make it hard to fake](authoring-tasks.md#make-it-hard-to-fake).

- **The checks prove** that the same moves give the same game, that the solution wins and that doing nothing does not.
- **Only you can see** whether it is fun, fair and theirs.

**Merge early.** Until a task has a posted attempt, everything in it can still change. So merge what works and is safe, and write
down the rest as ideas for a next version. Rights, safety and a way to cheat are the only reasons to wait. Tell the maker what
it means for them:

- The first posted attempt freezes the task. So accept none until they say that it is ready.
- The game stays theirs, and they can change it with another pull request. If they want it out, take it out. The history and
  copies that others have made remain, under the license they chose.

## An attempt

A folder under `rollouts/`, the tables in `docs/results.md` and, for the first attempt at a task, the game's `seal.json`. It should
come alone: a pull request that also changes `core/` could weaken its own check. If an old attempt is gone, ask why, because only the
list of files shows that. `core/first_attempts.txt` must never change.

- **The checks prove** that the record fits today's task. The task's own grader looks again at what the agent handed in, and moves
  that were recorded are played again. A difference is red. A yellow warning asks you to look, because the result may
  vary or the files were too large to post: [Rollouts](rollouts.md#check-rollouts-before-posting) explains both.
- **Only you can see** private things that no pattern finds, so read the transcript. Ask whether there were other attempts: we post
  the failures as well as the wins.
- **Nobody can prove** which model really played. If something looks odd, ask before you merge.

Never correct an attempt yourself. If something in it is wrong, it has to be made again.

## Anything else

Does it do what it says, and is it as small as it can be? For something that people see, ask for a picture. For a bug, ask for a test
that fails without the fix.

## Then answer

Say something true about their work first. Then one of these:

> **A check is red, and that is normal.** It stops at this line: … It means … To fix it: … If you would rather not, tell me and I
> will do it.

> **A check is red, and it is not your fault.** Leave it to me.

> **Merged.** Thank you! You can see it under the board after `git pull`. I got stuck at the pen, in a good way. Would you like to be
> in our list of contributors? Tell me what to write.

> **Nearly.** I like this and want to merge it. Two things first: … Or tell me to do them, that is fine too. No hurry, this stays
> open.

> **Not here.** Thank you for this. It does not fit this project, because … What would fit is … If you think I have misread it, tell
> me.

> **Later.** I have seen this, and I will look at it properly on Saturday. If you hear nothing by Sunday, please remind me.

- **Fix small things yourself.** A typing error is not worth a day of waiting. If the contributor left **Allow edits by maintainers** on, you can
  change the file on the pull request, and say that you did.
- **Ask for everything at once.** Three rounds of one remark each feel like a wall.
- **When they go quiet** for two weeks, say that you will finish it, and add your commits to theirs, so that it still goes in under
  their name.
- Merge with **Squash and merge**, so that one contribution is one line in the history, under their name.

## A report or an idea

- **Playtest report:** thank them, and tell the game's maker with `@`. If a second person was confused at the same place, change the
  game.
- **Idea:** answer the question in it: yes, no, or "try the smallest version". A clear yes is what makes people start.
- **Bug:** try the steps. Say whether you see it too, even if you cannot fix it yet.
