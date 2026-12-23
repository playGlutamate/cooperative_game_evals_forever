import os

from core.containers import keep_plain_files


def test_only_plain_files_and_folders_are_left(tmp_path):
    secret = tmp_path / "reference.txt"
    secret.write_text("the answer", encoding="utf-8")
    root = tmp_path / "submission"
    closed = root / "src" / "closed"
    closed.mkdir(parents=True)
    (root / "kept.txt").write_text("mine", encoding="utf-8")
    (root / "answer.txt").symlink_to(secret)
    (root / "folder").symlink_to(tmp_path)
    (closed / "answer.txt").symlink_to(secret)
    os.mkfifo(root / "pipe")
    closed.chmod(0)
    assert keep_plain_files(root)
    left = sorted(p.relative_to(root).as_posix() for p in root.rglob("*"))
    assert left == ["kept.txt", "src", "src/closed"]
    assert secret.read_text(encoding="utf-8") == "the answer"


def test_a_link_in_place_of_the_file_counts_as_missing(tmp_path):
    link = tmp_path / "answer.txt"
    link.symlink_to("/app/reference.txt")
    assert not keep_plain_files(link)
    assert not link.is_symlink()
