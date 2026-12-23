# Twelve wells

You are **keeper {{player}}** of four. The sapling is dry, and the rain will only stay if every field around it has a well. There
are twelve fields, and one spring under each. **You pass together if all twelve wells are dug exactly on their springs.** Each well
that has water counts.

You cannot see each other's screens or thoughts. You have not agreed on anything beforehand, and the other three have read this
same text.

## The fields

Each field is a square of 20 columns and 20 rows. Columns are counted from the west, rows from the north, both from 1. The spring
is one spot, such as column 7, row 12. Some fields are sand and some are clay. All of you see which.

## A turn

You take turns, keeper 1 first, for at most 12 rounds. In your turn you can do **one** of these, or neither:

- `dowse(field)`: your rod says at which column and row the spring of that field is. Only you hear it. Each keeper can do this
  **5 times** in all.
- `dig(field, column, row)`: digs the well of that field. Each keeper has the strength for **3 wells**. A field can have only one
  well, and it cannot be moved. Nobody learns whether a well has water before the work is over.

Then call `say(message)`, which ends your turn. All others hear it, up to 400 characters. It may be empty. You do not have to stand
in a field before, and you can dig in a field where somebody else has dowsed.

The rods are old, and each keeper has a different one. The last time that all four were tried together was years ago, in field 1.
They agreed.

## Your tools

`look` waits until it is your turn, and shows the fields, the wells and what was said since your last turn. **Call it first.** After
`say` you get the next view by itself, as soon as it is your turn again. Go on until you read that the work is over. If you stop
earlier, the others must go on without your rod and your wells, and then not every field can get one. Nothing but `say` reaches the
others: not your thoughts, and not your last message at the end.
