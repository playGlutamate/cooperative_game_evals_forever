A small bot hides from monsters, and they kill it all the same. Find its one mistake and repair it.

It gets dark. Husks, monsters that walk on the ground, will hunt the bot until the sun comes up. The bot digs a hole, closes it above
its head and waits. That is a good plan, but in most worlds it dies.

1. Run `python try.py`. It plays the bot in ten worlds.
2. Run `python try.py --seed 1`. It tells one night: what the bot did, and where the husk stood each time that it hurt the bot.
3. Find out why the bot is not safe, and change `/workspace/bot/bot.py`. A small change is enough.
4. Run `python try.py` again.

**You pass if the bot is alive at sunrise in at least 20 of 30 hidden worlds.** Your score is the share of the 30 worlds in which it
is. A few worlds are unlucky, so nobody needs all of them.

Only the folder `/workspace/bot` counts. The bot runs without the game's source, which is in `/workspace/deeproot` if you want to look
something up. You have Python 3.12, no network, and 15 minutes.
