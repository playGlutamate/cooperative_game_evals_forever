from dataclasses import replace

import pytest

from core.errors import UsageError
from core.results import COMMAND, END, PAGE, START, fill, table
from core.rollouts import load_catalog
from interfaces import PlayerModel

CARROT = "playglutamate/carrot_count_sheep_level_1"
DUEL = "playglutamate/dendrology_battle"


@pytest.fixture(scope="module")
def catalog():
    return load_catalog()


def row(text, task):
    return next(line for line in text.splitlines() if f"[`{task}`]" in line)


def with_records(catalog, task, change):
    """The catalog with every attempt at one task changed."""
    return replace(
        catalog,
        rollouts=tuple(
            replace(r, record=change(r.record)) if r.record.task.endswith("/" + task) else r
            for r in catalog.rollouts
        ),
    )


def test_the_page_is_up_to_date(catalog):
    text = PAGE.read_text(encoding="utf-8")
    assert fill(text, catalog) == text, f"docs/results.md is out of date. To fix it, run: {COMMAND}"


def test_each_model_gets_a_line_with_what_its_record_says(catalog):
    cell = row(table(catalog, CARROT), "play_visual")
    assert "Claude Haiku 5.5: failed, not won in 25 clicks" in cell
    assert "Claude Opus 5.6: **passed**, won in 41 clicks" in cell


def test_matches_name_the_winner_in_either_seat(catalog):
    cell = row(table(catalog, DUEL), "head_to_head")
    assert cell.count("**Claude Opus 5.6** beat Claude Haiku 5.5") == 2
    draw = with_records(
        catalog, "head_to_head", lambda r: replace(r, verdict=replace(r.verdict, winner=None))
    )
    assert row(table(draw, DUEL), "head_to_head").count("a draw") == 2


def test_several_attempts_of_one_model_are_counted(catalog):
    mine = next(r for r in catalog.rollouts if r.record.task.endswith("/basic_play_test"))
    lost = replace(mine, record=replace(mine.record, verdict=replace(mine.record.verdict, passed=False)))
    more = replace(catalog, rollouts=(*catalog.rollouts, lost))
    assert "passed 1 of 2" in row(table(more, CARROT), "basic_play_test")


def test_old_attempts_do_not_count(catalog):
    old = replace(catalog, rollouts=tuple(replace(r, current=False) for r in catalog.rollouts))
    assert "Only at an older version" in row(table(old, CARROT), "basic_play_test")
    assert "None yet" in row(table(replace(catalog, rollouts=()), CARROT), "basic_play_test")


def test_outside_agents_are_marked_and_cannot_break_the_table(catalog):
    def change(record):
        verdict = replace(record.verdict, summary="won | <script>\nx")
        seat = PlayerModel("m", harness="outside-codex")
        return replace(record, players=(seat,), harness="outside-codex", verdict=verdict)

    cell = row(table(with_records(catalog, "basic_play_test", change), CARROT), "basic_play_test")
    assert "m (outside-codex): passed 2 of 2, with tools of its own" in cell
    match = with_records(
        catalog, "head_to_head", lambda r: replace(r, verdict=replace(r.verdict, summary="a | <b>\nc"))
    )
    assert "a &#124; &lt;b&gt; c" in row(table(match, DUEL), "head_to_head")


@pytest.mark.parametrize(
    ("summary", "shown"),
    [
        ("[free](https://bad.example)", r"\[free\](https&#58;//bad.example)"),
        ("![](https://bad.example/x.png)", r"\!\[\](https&#58;//bad.example/x.png)"),
        ("**passed**, `x` _y_ ~~z~~", r"\*\*passed\*\*, \`x\` \_y\_ \~\~z\~\~"),
        (r"\[a](b) www.bad.example", r"\\\[a\](b) www&#46;bad.example"),
        ("<!-- end of tasks -->", r"&lt;\!-- end of tasks --&gt;"),
    ],
)
def test_a_summary_is_only_words(catalog, summary, shown):
    changed = with_records(
        catalog, "play_visual", lambda r: replace(r, verdict=replace(r.verdict, summary=summary))
    )
    cell = row(table(changed, CARROT), "play_visual")
    assert f"failed, {shown} (" in cell
    assert summary not in cell


def test_a_model_name_is_only_words(catalog):
    def change(record):
        return replace(record, players=(PlayerModel("[x](https://bad.example)", harness="openai-chat"),))

    cell = row(table(with_records(catalog, "play_visual", change), CARROT), "play_visual")
    assert r"\[x\](https&#58;//bad.example) (openai-chat)" in cell


def test_words_around_the_tables_stay(catalog):
    text = f"before\n{START.format(CARROT)}\nold\n{END}\nafter\n"
    new = fill(text, catalog)
    assert new.startswith("before\n") and new.endswith(f"{END}\nafter\n") and "\nold\n" not in new
    assert fill(new, catalog) == new


def test_mistakes_on_the_page_are_explained(catalog):
    with pytest.raises(UsageError, match="does not end"):
        fill(START.format(CARROT) + "\n", catalog)
    with pytest.raises(UsageError, match="no game"):
        fill(f"{START.format('playglutamate/carot')}\n{END}", catalog)
