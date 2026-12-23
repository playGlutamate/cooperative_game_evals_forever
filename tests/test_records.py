import pytest

from core import gallery, records, tasks

ABOUT = (
    'title = "Most counts"\nunit = "counts"\ngoal = "Count far."\nbetter = "{better}"\nprograms = ["robot"]\n'
)
KEEPERS = [task for task in tasks.all_tasks() if (task.path / "records").is_dir()]


@pytest.fixture
def keep(repo):
    def write(better, *names):
        folder = repo.task.path / "records"
        folder.mkdir(exist_ok=True)
        (folder / "about.toml").write_text(ABOUT.format(better=better), encoding="utf-8")
        for name in names:
            (folder / name).write_text("", encoding="utf-8")
        return records.best(repo.task)

    return write


@pytest.mark.parametrize(
    ("better", "number", "holder"), [("more", "1200", "ann-b"), ("less", "0.90", "robot")]
)
def test_the_best_entry_holds_the_record(keep, better, number, holder):
    record = keep(better, "0341_bob.txt", "1200_ann-b.txt", "0.90_robot.json", "README.md", "notes_x.txt")
    assert (record.number, record.holder, record.by_program) == (number, holder, holder == "robot")


def test_a_task_without_entries_has_no_record(repo, keep):
    assert records.best(repo.task) is None
    assert keep("more") is None


def test_the_page_never_calls_a_program_a_person(keep):
    keep("more", "0100_robot.txt")
    page = gallery.Gallery().html()
    assert "Records to beat" in page and "<b>100</b> counts" in page
    assert "No person has beaten it yet" in page and "by robot" not in page
    keep("more", "0101_ann.txt")
    page = gallery.Gallery().html()
    assert "by ann" in page and "No person" not in page


def test_a_half_written_record_does_not_hide_the_games(repo, keep):
    keep("more", "0100_ann.txt")
    (repo.task.path / "records" / "about.toml").write_text("title = ", encoding="utf-8")
    page = gallery.Gallery().html()
    assert "Counter" in page and "Records to beat" not in page


@pytest.mark.parametrize("task", KEEPERS, ids=lambda task: task.path.name)
def test_every_kept_record_is_shown_and_says_how_to_beat_it(task):
    assert records.best(task) is not None
    files = [
        file for file in (task.path / "records").iterdir() if file.name not in ("about.toml", "README.md")
    ]
    assert len(records.entries(task.path / "records")) == len(files), "an entry has a wrong name"
    assert "\n## Beat the record\n" in (task.path / "README.md").read_text(encoding="utf-8")
