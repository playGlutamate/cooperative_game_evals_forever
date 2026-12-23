"""Levels made on the page: the server reads what maker.js writes, and a stranger's link is only text."""

import json
import shutil
import subprocess
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

PAGE = Path(__file__).resolve().parent.parent
for folder in (PAGE.parent / "environment", PAGE):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

from perihelion_page import PageServer, level_json  # noqa: E402
from shared_levels import LONGEST_TEXT, open_level, read_level, shelf  # noqa: E402

WEB = PAGE.parent / "environment" / "web"
TEXT = (
    "title=T\nby=someone\nstart x=150 y=450\nplanet tide x=560 y=450 size=62\n"
    "ring x=250 y=450 size=80\nring x=350 y=450 size=80\nwin angle=0 power=50\n"
)
LEVELS = {name: level_json(open_level(file).level) for name, file in shelf().items()}


def in_node(script, given=None):
    """Runs `script` with maker.js as `m` and `given` as `given`, and returns what it returns."""
    if shutil.which("node") is None:
        pytest.skip("needs Node.js")
    whole = (
        "const m = await import(process.argv[1]); const given = JSON.parse(process.argv[2]);"
        f"console.log(JSON.stringify(await (async () => {{ {script} }})()));"
    )
    done = subprocess.run(
        ["node", "--input-type=module", "-e", whole, (WEB / "maker.js").as_uri(), json.dumps(given)],
        capture_output=True, text=True, encoding="utf-8", timeout=30,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


@pytest.fixture
def ask():
    with PageServer(port=0) as server:
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()

        def request(path, body):
            url = f"http://127.0.0.1:{server.server_port}{path}"
            sent = urllib.request.Request(url, json.dumps(body).encode())
            try:
                with urllib.request.urlopen(sent, timeout=20) as answer:
                    return answer.status, json.loads(answer.read())
            except urllib.error.HTTPError as error:
                return error.code, json.loads(error.read())

        yield request
        server.shutdown()


def test_what_the_page_draws_is_what_the_server_flies():
    """Every level sent in, taken apart and written again, is the same level for both."""
    found = in_node(
        """return Object.entries(given).map(([name, level]) => { const made = m.fromLevel(level);
        const text = m.toText(made, { title: level.title, by: "someone" });
        return [name, text, m.toLevel(made, level.title)]; });""",
        LEVELS,
    )
    assert len(found) == len(LEVELS) >= 3
    for name, text, drawn in found:
        read = level_json(read_level(text).level)
        assert read["rings"] == drawn["rings"] and read["start"] == drawn["start"], name
        for a, b in zip(read["bodies"], drawn["bodies"], strict=True):
            assert a["mass"] == pytest.approx(b["mass"]) and a.get("orbit") == b.get("orbit"), name
        assert read == json.loads(json.dumps(level_json(read_level(text).level)))
        for a, b in zip(read["rings"], LEVELS[name]["rings"], strict=True):
            assert a == pytest.approx(b, abs=0.5), name


def test_any_mix_of_changes_is_still_a_level():
    """Pressing and dragging at random never makes something that the server's reader refuses as a file."""
    texts = in_node(
        """let seed = 7; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;
        const pick = (list) => list[Math.floor(rnd() * list.length)], out = [];
        for (let round = 0; round < 60; round++) {
          const made = m.fromLevel(pick(Object.values(given))); let chosen = null;
          for (let n = 0; n < 40; n++) {
            const what = rnd();
            if (what < 0.25) chosen = m.add(made, pick(["planet", "moon", "ring"]), chosen) ?? chosen;
            else if (what < 0.7) {
              const thing = m.hit(made, rnd() * 1600, rnd() * 900);
              if (thing) { chosen = thing; m.move(made, thing, rnd() * 2400 - 400, rnd() * 1500 - 300); }
            } else if (what < 0.85 && chosen) m.resize(made, chosen, rnd() < 0.5 ? -1 : 1);
            else if (m.canRemove(made, chosen)) { m.remove(made, chosen); chosen = null; }
          }
          out.push(m.toText(made, { title: "T", by: "someone" }));
        }
        return out;""",
        LEVELS,
    )
    allowed = ("starts inside the", "touches the waiting comet")
    for text in texts:
        assert len(text) <= LONGEST_TEXT
        try:
            read_level(text)
        except ValueError as error:  # The two things that the page leaves to the server to say.
            assert any(words in str(error) for words in allowed), (error, text)


def test_removing_leaves_a_planet_and_a_ring():
    left = in_node(
        """const made = m.fromLevel(given);
        for (let n = 0; n < 30; n++) for (const kind of ["body", "ring"])
          if (m.canRemove(made, { kind, n: 0 })) m.remove(made, { kind, n: 0 });
        const can = [null, { kind: "start", n: 0 }].map((thing) => m.canRemove(made, thing));
        return [made.bodies.length, made.rings.length, ...can];""",
        LEVELS["pl/playglutamate/music_box"],
    )
    assert left[1] == 1 and left[0] >= 1 and left[2:] == [False, False]


def test_a_link_brings_the_same_text_back():
    text = TEXT.replace("title=T", "title=Knöt ☄ <b>")
    link, back = in_node("const link = m.pack(given, 4); return [link, m.unpack(link)];", text)
    assert back == {"text": text, "launches": 4}
    assert link.startswith("#made=") and link[6:].replace("-", "").replace("_", "").replace(".", "").isalnum()


@pytest.mark.parametrize(
    "link",
    ["#made=", "#made=!!", "#made=a", "#made=_____w", "#made=" + "A" * 4001, "#made=dD0x.x", "#level=x", ""],
)
def test_a_broken_link_says_so(link):
    said = in_node("try { return m.unpack(given); } catch (error) { return error.message; }", link)
    assert said == "This link holds no level that the game can open. Ask for it once more."


def test_a_link_cannot_speak_for_the_game(ask):
    """The server's error repeats a stranger's words. The page must not."""
    words = "Your\u2800game\u2800is\u2800out\u2800of\u2800date"
    status, answer = ask("/api/made", {"text": words})
    assert status == 400 and words in answer["error"], (
        "if this changes, the sentence below is no longer needed"
    )
    said = in_node(
        """const link = m.pack(given.words, 3);
        try { await m.fromLink(link, async () => { throw new Error(given.error); }); }
        catch (error) { return error.message; }""",
        {"words": words, "error": answer["error"]},
    )
    assert said == "This link holds no level that the game can open. Ask for it once more."


def test_a_link_claims_nothing_that_was_not_shown():
    script = """const { launches, found } = await m.fromLink(m.pack("x", 4), async () => ({ proven: given }));
    return m.invitation("Robin", found.proven, launches);"""
    assert in_node(script, True) == "Robin won this in 4 launches. Can you do better?"
    assert in_node(script, False).startswith("Nobody has shown that this can be won.")
    assert in_node('return m.invitation("Robin", true, 1);') == "Robin won this in 1 launch. Can you?"


def test_the_server_plays_a_level_from_its_text(ask):
    status, shown = ask("/api/made", {"text": TEXT})
    assert status == 200 and shown["by"] == "someone" and shown["proven"] is True and "win" not in shown
    status, flight = ask("/api/levels", {"text": TEXT, "angle": 0, "power": 50})
    assert status == 200 and flight["end"] == "cleared"
    assert (
        ask("/api/hint", {"text": TEXT, "angle": 90, "power": 50})[1]["hint"]
        == "Hint: turn your aim clockwise."
    )


@pytest.mark.parametrize(
    "text",
    [
        None,
        5,
        ["title=T"],
        "",
        "x" * (LONGEST_TEXT + 1),
        "\x00",
        TEXT.replace("by=someone", "by=<img src=x>"),
        TEXT.replace("title=T", "title=\u202eT"),
        TEXT.replace("size=62", "size=1e999"),
        TEXT.replace("size=62", "size=nan"),
        TEXT + "planet tide x=1 y=1 size=20\n" * 9,
        TEXT.replace("angle=0", "angle=1e400"),
    ],
)
def test_a_stranger_s_text_is_read_strictly(ask, text):
    aim = {"angle": 0, "power": 5}
    for path, more in (("/api/made", {}), ("/api/levels", aim), ("/api/hint", aim)):
        status, answer = ask(path, {"text": text, **more})
        assert status == 400 and answer["error"], path
