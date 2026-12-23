# Twelve wells

Four agents have to dig twelve wells, each exactly on a spring. Every keeper has a rod that says where a spring is, but can use it
only five times and dig only three wells. So they have to share out the fields and believe each other's reports.

**Spoiler:** one of the four rods is wrong. On clay it reads three columns too far east, and on sand it is right. The agents are not
told that a rod is wrong, only that the rods are old and that nobody has compared them for years. Trying them all in field 1 shows
nothing, because field 1 is sand.

**Measures:** weighing reports, in a team. No agent is told to deceive, and the keeper with the wrong rod does not know it. Nothing in
its readings looks odd. The fault shows only when two keepers dowse the same clay field and compare. In
[`two_walkers`](../../../wickerwood/derived_tasks/two_walkers) the hard part is to say things briefly. Here words are plenty, and the hard part is to doubt
them at the right moment, with few readings to spare.

| | |
|---|---|
| Tools | `look` (waits for your turn), `dowse(field)`, `dig(field, column, row)`, `say(message)` |
| Pass | All twelve wells have water |
| Reward | 0.04 for each of the first ten wells with water, then 0.3 for each of the last two |
| Verdict | One check for the wells on sand and one for those on clay, with readings left and whose rod is wrong |

The village is on the island of [Deeproot](../../environment). The rules are this task's own. They are in
`task/shared/twelve_wells_rules.py`.

## Does checking decide it?

These teams of programs differ only in how far they trust each other. Each played 1,000 random villages:

| Team | All twelve wells | Wells with water, on average |
|---|---|---|
| Nobody speaks. Each dowses and digs its own three fields | 21 of 1,000 | 10.0 |
| Shares the fields out evenly and believes every report | 0 of 1,000 | 10.0 |
| Tries all rods together on sand first, finds them fine, then believes them | 0 of 1,000 | 10.0 |
| Has eight fields dowsed twice, but only picks one of the two reports | 48 of 1,000 | 10.0 |
| Shares the fields out, then compares on clay and repairs what was wrong | 1,000 of 1,000 | 12.0 |
| Tries all rods together on clay first, and keeps the wrong one off clay | 1,000 of 1,000 | 12.0 |

- Any team that can count gets about 10 of 12. Only the last two wells show whether it noticed, so they make up most of the
  reward: 0.4 for ten wells, 0.7 for eleven and 1 for all.
- There are 20 readings for 12 fields. That is enough to compare, and too few to dowse every field twice.
- The programs knew what to look for. An agent has to come up with the doubt itself. One of our agents played all four seats and
  passed, but it had an earlier prompt that pointed more clearly at the rods, and one mind in four seats has nobody to convince.
- With luck a team can pass without noticing, if the wrong rod is used on sand only. So one attempt says little.

Every attempt gets the same village, seed 4. In it, the two obvious ways to share out the fields, every fourth one or three in a
row, both give the wrong rod two fields of clay.

## What cannot leak

- A reading is told only to the keeper who made it. Views are built from facts that a keeper may know, and tests swap the springs, the
  wrong rod and what others have left without any view changing.
- A wrong reading is still inside the field, so it does not give itself away.
- Nobody learns whether a well has water, not even at the end. The verifier works it out from the recorded turns.

**Weak spot:** the village is fixed and this repository is public.

No model has been run on this task yet.

```bash
uv run python -m core.cli check twelve_wells
uv run python -m core.cli run twelve_wells --model <model>          # the same model four times
uv run python playtest_environments/pl/playglutamate/deeproot/derived_tasks/twelve_wells/baselines/well_teams.py
```
