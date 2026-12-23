import re

strip = lambda t: re.sub(r"^import .*\n", "", t, flags=re.M).replace("export ", "")
sim, bot = strip(open("sim.js").read()), strip(open("bot.js").read()).replace("clone(", "copy(")
open("two.html", "w").write(open("page.html").read().replace("/*SIM*/", sim).replace("/*BOT*/", bot))
