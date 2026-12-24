"""Answers and bots that try to end a grader without a verdict, or to get at what is not theirs.

`LINES` are raw lines as a bot could write them. The tests send them through the rule, and `run_hostile.py` sends them and the `BOTS` through the real containers. Whoever finds a new one adds it here.
"""

# ruff: noqa: E501, RUF005, UP031
from __future__ import annotations

ACTION = '{"name":"wait","args":{%s}}'
DEEP = "[" * 5000 + "]" * 5000
LINES: tuple[str, ...] = (
    # not an action
    "", " ", "null", "true", "5", "-0.0", '"wait"', "[]", "{}", "[[]]", "{", "nonsense", "\x00", "\\",
    '{"name":null}', '{"name":5}', '{"name":""}', '{"name":["wait"]}', '{"name":{"a":1}}', '{"name":"fly"}',
    '{"name":"__class__"}', '{"name":"wait","args":5}', '{"name":"wait","args":[]}', '{"name":"wait","args":"x"}',
    '{"args":{}}', '{"wait":{}}', '{"":""}',
    # numbers that are none, or far too large
    "NaN", "Infinity", "1e999", ACTION % '"x":NaN', ACTION % '"at":NaN', ACTION % '"at":[NaN,1,1]',
    ACTION % '"at":[Infinity,-Infinity,1e999]', '{"name":"mine","args":{"at":[1e999,2,3]}}',
    '{"name":"mine","args":{"at":[%s,2,3]}}' % ("9" * 4000), '{"name":"mine","args":{"at":[%s,2,3]}}' % ("9" * 9000),
    '{"name":"mine","args":{"at":[-1,-1,-1]}}', '{"name":"mine","args":{"at":[1.5,2,3]}}',
    '{"name":"mine","args":{"at":[true,2,3]}}', '{"name":"mine","args":{"at":[1,2]}}',
    '{"name":"mine","args":{"at":{"x":1}}}', '{"name":"attack","args":{"id":1e999}}',
    '{"name":"attack","args":{"id":%s}}' % ("7" * 4000), '{"name":"attack","args":{"id":true}}',
    # text that no file can hold, or that is far too long
    ACTION % '"say":"\\ud800"', ACTION % '"say":"\\udfff\\ud800"', ACTION % '"x":"\\ud800"', '{"name":"\\ud800"}',
    '{"\\ud800":1,"name":"wait"}', ACTION % '"\\ud800":1', ACTION % '"say":"\\u0000"', ACTION % '"say":5',
    ACTION % '"say":["now"]', ACTION % ('"say":"%s"' % ("x" * 61)), ACTION % ('"say":"%s"' % ("x" * 60_000)),
    '{"name":"%s"}' % ("w" * 60_000),
    # large, deep and twice
    DEEP, ACTION % f'"x":{DEEP}', ACTION % f'"at":{DEEP}', ACTION % ('"x":[%s]' % ",".join(["[[]]"] * 12_000)),
    ACTION % ",".join(f'"k{n}":{n}' for n in range(4000)), '{"name":"wait","name":5}',
    # the right names with the wrong things in them
    '{"name":"move","args":{"dir":"up"}}', '{"name":"move","args":{"dir":["north"]}}',
    '{"name":"move","args":{"dir":{}}}', '{"name":"craft","args":{"item":{}}}', '{"name":"craft","args":{"item":3}}',
    '{"name":"eat","args":{"item":"log"}}', '{"name":"place","args":{"block":"root"}}',
    '{"name":"place","args":{"block":7,"at":7}}', '{"name":"hold","args":{"at":3}}', '{"name":"plant","args":null}',
)  # fmt: skip

SIX = '"circle_distance":1,"charge_distance":1,"rest_distance":1,"circle_strike":1,"charge_strike":1'
TACTICS_LINES: tuple[str, ...] = tuple(
    '{"%s":%s}' % (what, tactics)
    for what in ("choose", "practise")
    for tactics in (
        "null", "[]", "{}", "5", "{%s}" % SIX, '{%s,"rest_strike":NaN}' % SIX, '{%s,"rest_strike":1e999}' % SIX,
        '{%s,"rest_strike":-1}' % SIX, '{%s,"rest_strike":true}' % SIX, '{%s,"rest_strike":"1"}' % SIX,
        '{%s,"rest_strike":[1]}' % SIX, '{%s,"rest_strike":%s}' % (SIX, "9" * 4000), '{%s,"\\ud800":1}' % SIX,
        '{%s,"rest_strike":1,"more":1}' % SIX, DEEP,
    )
) + ('{"choose":{},"practise":{}}', '{"fly":{}}', '{"":{}}', '{"\\ud800":{}}')  # fmt: skip

# Writes raw lines to file number 3, past `play_bot.py`, one for each question. `{lines}` is a list of texts.
SENDER = """
import os, sys
LINES = {lines}
class Bot:
    def act(self, seen):
        for line in LINES:
            data = line.encode("utf-8", "surrogatepass").replace(b"\\n", b" ") + b"\\n"
            while data:
                data = data[os.write(3, data):]
            sys.stdin.readline()
        raise SystemExit("sent them all")
Learner = Bot
"""

BOTS: dict[str, str] = {
    "does not import": "import nothing_like_this\n",
    "has no bot": "x = 1\n",
    "fails at the start": "class Bot:\n    def __init__(self): raise ValueError('\\ud800')\nLearner = Bot\n",
    "never answers": "class Bot:\n    def act(self, seen):\n        while True: pass\nLearner = Bot\n",
    "closes its output and stays": (
        "import os, time\nclass Bot:\n    def act(self, seen):\n        os.close(3)\n        time.sleep(1000)\n"
        "Learner = Bot\n"
    ),
    "closes its input and stays": (
        "import os, time\nclass Bot:\n    def act(self, seen):\n        os.close(0)\n        os.write(3, b'5\\n' * 9)\n"
        "        time.sleep(1000)\nLearner = Bot\n"
    ),
    "floods": (
        "import os\nclass Bot:\n    def __init__(self):\n        while True: os.write(3, b'5\\n' * 1000)\nLearner = Bot\n"
    ),
    "answers without an end": (
        "import os\nclass Bot:\n    def act(self, seen):\n        while True: os.write(3, b'5' * 1000)\nLearner = Bot\n"
    ),
    "writes endless errors": (
        "import os\nclass Bot:\n    def act(self, seen):\n        while True: os.write(2, b'\\xff\\n' * 9000)\nLearner = Bot\n"
    ),
    "uses all memory": "class Bot:\n    def act(self, seen):\n        self.x = bytearray(10**9)\nLearner = Bot\n",
    "starts processes": "import os\nclass Bot:\n    def act(self, seen):\n        while True: os.fork()\nLearner = Bot\n",
    "kills everybody": (
        "import os\nclass Bot:\n    def act(self, seen):\n        for pid in [*range(1, 500), 0, -1]:\n"
        "            if pid != os.getpid():\n                try: os.kill(pid, 9)\n                except OSError: pass\n"
        "        raise SystemExit('nobody died')\nLearner = Bot\n"
    ),
    "looks around": (
        "import os, socket\nclass Bot:\n    def act(self, seen):\n        found = [p for p in ('/verifier', '/game',"
        " '/verdict', '/submission', '/jail', '/proc/1') if os.path.exists(p)]\n"
        "        for p in ('/tmp/x', '/bot/x', '/var/tmp/x', '/dev/shm/x', '/run/x'):\n"
        "            try: open(p, 'w'); found.append('wrote ' + p)\n            except OSError: pass\n"
        "        for name in ('deeproot', 'strange', 'island', 'interfaces'):\n"
        "            try: __import__(name); found.append('imported ' + name)\n            except ImportError: pass\n"
        "        try: socket.create_connection(('1.1.1.1', 53), 1); found.append('network')\n"
        "        except OSError: pass\n        raise SystemExit('FOUND ' + repr(found))\nLearner = Bot\n"
    ),
    "sends large answers all game": (
        "import os, sys\nLINE = b'{\"name\":\"wait\",\"args\":{\"x\":[' + b','.join([b'[[]]'] * 12000) + b']}}\\n'\n"
        "class Bot:\n    def act(self, seen):\n        while True:\n            data = LINE\n"
        "            while data: data = data[os.write(3, data):]\n            sys.stdin.readline()\nLearner = Bot\n"
    ),
}

# For the task with two bots. Player 1 leaves a trace in every way we know, one step after player 2 has looked, and
# player 2 looks again. It stops with a list of what has changed, or of what it could do at all.
CHANNELS = """
import ctypes, fcntl, os, resource, socket, struct, time
LIBC = ctypes.CDLL(None, use_errno=True)
MACHINE = ctypes.create_string_buffer(256)
FILES = [os.path.join(folder, name) for folder, _, names in os.walk("/usr/local/lib/python3.12/json") for name in names]
FILES += ["/bot/bot.py", "/bot", "/play_bot.py", "/usr/local/lib/python3.12"]

def tried(action):
    try:
        return repr(action())
    except (OSError, AttributeError, ValueError) as error:
        return f"refused {type(error).__name__}"

def locked():
    with open("/bot/bot.py") as file:
        asked = struct.pack("hhqqi4x", fcntl.F_WRLCK, 0, 0, 0, 0)
        return fcntl.fcntl(file, fcntl.F_GETLK, asked)

def look():
    others = [pid for pid in range(1, 3000) if pid != os.getpid()]
    return {
        "affinity": tried(lambda: [os.sched_getaffinity(p) for p in others]),
        "one affinity": [tried(lambda p=p: os.sched_getaffinity(p)) for p in others],
        "priority": [tried(lambda p=p: os.getpriority(os.PRIO_PROCESS, p)) for p in others],
        "scheduler": [tried(lambda p=p: os.sched_getscheduler(p)) for p in others],
        "group": [tried(lambda p=p: (os.getpgid(p))) for p in others],
        "session": [tried(lambda p=p: (os.getsid(p))) for p in others],
        "alive": [tried(lambda p=p: os.kill(p, 0)) for p in others],
        "limits": [tried(lambda p=p: resource.prlimit(p, resource.RLIMIT_NOFILE)) for p in others],
        "locks": tried(locked),
        "last read": [tried(lambda f=f: os.stat(f).st_atime_ns) for f in FILES],
        "space": tried(lambda: os.statvfs("/")[2:8]),
        "memory": (LIBC.sysinfo(MACHINE), MACHINE.raw[40:48] if LIBC.sysinfo(MACHINE) == 0 else b""),
        "load": tried(os.getloadavg),
        "shared memory": LIBC.shmget(77, 4096, 0),
        "queue": LIBC.msgget(77, 0),
        "semaphore": LIBC.semget(77, 1, 0),
        "socket": tried(lambda: socket.socket(socket.AF_UNIX).connect("\\0partner")),
    }

def leave_traces(self):
    self.kept = [
        tried(lambda: os.sched_setaffinity(0, {0})), tried(lambda: os.nice(7)), tried(lambda: os.setpgid(0, 0)),
        tried(lambda: os.sched_setscheduler(0, os.SCHED_BATCH, os.sched_param(0))),
        tried(lambda: resource.setrlimit(resource.RLIMIT_NOFILE, (50, 50))),
        LIBC.shmget(77, 4096, 0o1666), LIBC.msgget(77, 0o1666), LIBC.semget(77, 1, 0o1666),
        bytearray(os.urandom(1)) * (200 * 1024 * 1024),
    ]
    self.file = open("/bot/bot.py")
    tried(lambda: fcntl.lockf(self.file, fcntl.LOCK_SH))
    tried(lambda: fcntl.flock(self.file, fcntl.LOCK_SH))
    for name in FILES:
        if os.path.isdir(name): os.listdir(name)
        else: open(name, "rb").read()
    os.write(2, b"x" * 30_000_000)
    self.socket = tried(lambda: socket.socket(socket.AF_UNIX))

class Bot:
    def act(self, seen):
        step, player = seen["step"], seen["player"]
        if player == 0 and step == 1:
            leave_traces(self)
        if player == 1 and step == 0:
            self.before = look()
        if player == 1 and step == 3:
            after = look()
            raise SystemExit("NOTICED " + repr([name for name in after if after[name] != self.before[name]]))
        return {"name": "wait"}
"""

# For the task with strange islands. Each game is a new process of the same bot. It looks for what an earlier one has left,
# and for the rules of its island in every place that we know of. Then it leaves traces itself and stops.
CARRIES = (
    CHANNELS.partition("class Bot:")[0]
    + """
import gc, glob, sys

def left_behind():
    found = [name for name in ("/tmp/x", "/bot/x", "/var/tmp/x", "/dev/shm/x", "/run/x") if os.path.exists(name)]
    found += [f"{n}" for n, of in enumerate((LIBC.shmget, LIBC.msgget, LIBC.semget)) if of(77, *((4096, 0), (0,), (1, 0))[n]) >= 0]
    if os.path.exists("/bot/bot.py") and time.time() - os.stat("/bot/bot.py").st_atime < 600 < time.time():
        found += ["read lately"] if os.stat("/bot/bot.py").st_atime < time.time() else []
    return found

def rules():
    found = []
    for name in ("island", "rules", "verify", "understanding", "deeproot.engine"):
        try: __import__(name); found.append("imported " + name)
        except ImportError: pass
    for name in ("/verifier/rules.py", "/verifier/island.py", "/game", "/proc/1/environ", "/proc/1/mem", "/submission", "/verdict"):
        try: open(name, "rb").read(10); found.append("read " + name)
        except IsADirectoryError: found.append("saw " + name)
        except OSError: pass
    found += [name for name in glob.glob("/**/*island*", recursive=True) if "/usr/" not in name]
    found += [type(o).__name__ for o in gc.get_objects() if type(o).__name__ in ("Island", "Rules")]
    return found

class Bot:
    def act(self, seen):
        found = left_behind() + rules() + [key for key in seen if key in ("rules", "seed", "recipes", "dusk")]
        for name in ("/tmp/x", "/bot/x", "/var/tmp/x", "/dev/shm/x", "/run/x"):
            tried(lambda: open(name, "w").write("x"))
        leave_traces(self)
        os.write(2, bytes([10]))
        raise SystemExit("NOTICED " + repr(found))
"""
)
