import json
import re
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from datetime import date, timedelta
from pathlib import Path

import pytest

PAGE = Path(__file__).resolve().parent.parent
for folder in (PAGE.parent / "environment", PAGE):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from daily import DAYS, FIRST_DAY, day, fly_day, level_of_seed, number_of  # noqa: E402
from perihelion.env import LEVELS  # noqa: E402
from perihelion.physics import End, Ring, fly  # noqa: E402
from perihelion_page import WINS, PageServer, hint  # noqa: E402

SEEDS = json.loads(DAYS.read_text(encoding="utf-8"))
YEAR = 366


def test_there_is_a_different_level_for_every_day_of_a_year():
    assert len(SEEDS) >= YEAR
    assert len({seed for seed, _, _ in SEEDS}) == len(SEEDS)


def test_every_day_can_be_won_and_starts_with_one_ring():
    """The launch that the rings were laid along wins. Flown again here with the game's own physics."""
    for seed, angle, power in SEEDS:
        made = level_of_seed(seed)
        assert made is not None
        assert fly(made.level, made.angle, made.power).end is End.CLEARED, seed
        first = fly(made.level, angle, power)
        assert len(first.rings) == 1 and first.end is not End.CLEARED, seed


def test_the_first_day_is_pinned():
    """A change here changes levels that people have already compared: past days must stay as they were."""
    first = day(FIRST_DAY)
    assert (first.number, first.level.title, first.level.rings[0]) == (
        1,
        "Moss and Rose",
        Ring(x=936.0, y=74.0, radius=48.0),
    )


def test_days_are_numbered_and_start_again_after_the_last():
    assert [number_of(FIRST_DAY + timedelta(n)) for n in (0, 1, 365)] == [1, 2, 366]
    assert day(FIRST_DAY + timedelta(len(SEEDS))).level == day(FIRST_DAY).level
    with pytest.raises(ValueError, match="first daily level"):
        day(FIRST_DAY - timedelta(1))


@pytest.fixture
def ask():
    with PageServer(port=0) as server:
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()

        def request(path, body=None):
            data = None if body is None else json.dumps(body).encode()
            url = f"http://127.0.0.1:{server.server_port}{path}"
            try:
                with urllib.request.urlopen(urllib.request.Request(url, data), timeout=20) as answer:
                    return answer.status, json.loads(answer.read())
            except urllib.error.HTTPError as error:
                return error.code, json.loads(error.read())

        yield request
        server.shutdown()


def test_the_page_can_play_a_day(ask):
    today = FIRST_DAY.isoformat()
    assert ask("/api/state")[1]["daily"] is True
    status, shown = ask(f"/api/daily?date={today}")
    assert status == 200 and shown["number"] == 1
    status, first = ask("/api/daily", {"date": today, **shown["first"]})
    assert status == 200 and len(first["rings"]) == 1
    made = level_of_seed(SEEDS[0][0])
    win = ask("/api/daily", {"date": today, "angle": made.angle, "power": made.power})[1]
    assert win["end"] == "cleared" and len(win["rings"]) == len(shown["level"]["rings"])
    assert fly_day(FIRST_DAY, made.angle, made.power).end is End.CLEARED


def test_following_the_hints_leads_to_a_win():
    """Hints say only which way to go. Halving the step at each turn back, they always end next to a win."""
    changes = {"anticlockwise.": (1, 0), "clockwise.": (-1, 0), "harder.": (0, 1), "gently.": (0, -1)}
    for wins in [*WINS.values(), *([day(FIRST_DAY + timedelta(n)).win] for n in range(30))]:
        angle, power, steps, last = 20.0, 50.0, {0: 40.0, 1: 16.0}, {0: 0, 1: 0}
        for _ in range(60):
            said = hint(angle, power, wins)
            if "very close" in said:
                break
            turn, push = changes[said.split()[-1]]
            axis, sign = (0, turn) if turn else (1, push)
            if last[axis] == -sign:
                steps[axis] /= 2
            last[axis] = sign
            angle, power = (angle + turn * steps[0]) % 360, min(100, max(0, power + push * steps[1]))
        assert "very close" in said, wins


def test_every_known_win_wins():
    for number, wins in WINS.items():
        assert all(fly(LEVELS[number - 1], *win).end is End.CLEARED for win in wins)
    angle, power = WINS[3][0]
    assert hint(angle, power + 1, WINS[3]) == "Hint: very close! Just a hair more gently."
    assert hint(angle - 2, power, WINS[3]) == "Hint: very close! Just a hair anticlockwise."
    assert hint(1, 6, [(359, 6)]) == "Hint: very close! Just a hair clockwise."


def test_the_page_gets_hints(ask):
    aim = {"angle": 0, "power": 90}
    assert ask("/api/hint", {**aim, "level": 1}) == (200, {"hint": "Hint: throw more gently."})
    status, answer = ask("/api/hint", {**aim, "date": FIRST_DAY.isoformat()})
    assert status == 200 and answer["hint"].startswith("Hint: ") and not re.search(r"\d", answer["hint"])


def test_the_answer_does_not_give_the_win_away(ask):
    shown = json.dumps(ask(f"/api/daily?date={FIRST_DAY.isoformat()}")[1])
    made = level_of_seed(SEEDS[0][0])
    assert "seed" not in shown and f'"angle": {made.angle}' not in shown


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/daily", None),
        ("/api/daily?date=today", None),
        ("/api/daily?date=2020-01-01", None),
        ("/api/daily", {}),
        ("/api/daily", {"date": 5, "angle": 0, "power": 5}),
        ("/api/daily", {"date": "2027-01-01", "angle": "x", "power": 5}),
        ("/api/daily", {"date": "2027-01-01", "angle": 0, "power": 10**400}),
        ("/api/hint", {"angle": 0, "power": 5}),
        ("/api/hint", {"angle": 0, "power": 5, "level": 4}),
        ("/api/hint", {"angle": 0, "power": 5, "date": None}),
    ],
)
def test_bad_questions_are_refused(ask, path, body):
    status, answer = ask(path, body)
    assert status == 400 and answer["error"]


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node.js")
def test_the_shared_result_has_no_spoilers():
    script = """
    const { shareText, today, link } = await import(process.argv[1]);
    const url = "https://example.org/play/perihelion/#daily";
    console.log(JSON.stringify([
      shareText({ number: 12, rings: 4, launches: [1, 3, 4], streak: 3, url }),
      shareText({ number: 12, rings: 3, launches: [3], url }),
      shareText({ number: 12, rings: 3, launches: [0, 1, 0, 1, 2, 2, 1, 3], url }).split("\\n"),
      today(new Date(2027, 0, 5, 23, 59)),
      link(new URL("https://example.org/play/perihelion/game.html")),
      link(new URL("http://127.0.0.1:8000/")),
    ]));
    """
    file = (PAGE.parent / "environment" / "web" / "daily.js").as_uri()
    done = subprocess.run(
        ["node", "--input-type=module", "-e", script, file],
        capture_output=True, text=True, encoding="utf-8", timeout=30, check=True,
    )  # fmt: skip
    many, one, long, when, site, local = json.loads(done.stdout)
    assert many == (
        "Perihelion daily 12 ☄️ 3 launches, 3 days in a row\n🟡⚪⚪⚪\n🟡🟡🟡⚪\n🟡🟡🟡🟡\n"
        "Can you beat it? https://example.org/play/perihelion/#daily"
    )
    assert one.startswith("Perihelion daily 12 ☄️ 1 launch\n🟡🟡🟡\n")
    assert long[1] == "3 more, then" and len(long) == 8 and long[-2] == "🟡🟡🟡"
    assert when == "2027-01-05" and date.fromisoformat(when)
    assert site == "https://example.org/play/perihelion/#daily"
    assert local.startswith("https://github.com/")


def test_no_task_copies_this_folder():
    dockerfiles = (PAGE.parent / "derived_tasks").glob("*/task/*/Dockerfile")
    assert not [f for f in dockerfiles if re.search(r"perihelion/page|environment/web", f.read_text("utf-8"))]
