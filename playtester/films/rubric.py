"""What a short film is judged by, unless a caller brings a file of their own, written as for a game.

The words describe what a viewer can point at in the pictures. Nobody has shown that these criteria, or scores
by them, agree with what real viewers do.
"""

from __future__ import annotations

from playtester.taste.criteria import Criterion, Rubric

FILM_CRITERIA: tuple[Criterion, ...] = (
    Criterion(
        "hook",
        "Stops the thumb",
        "",
        "High: within the first two seconds something happens, or is about to, that you want to see through. "
        "Low: a still picture, a title, or a start that could be the start of anything.",
    ),
    Criterion(
        "clear",
        "Understood at once",
        "",
        "High: you can say who wants what and what happened, from the pictures alone. Low: you had to "
        "guess, a "
        "text was gone before you had read it, or the main thing was small, dark or covered.",
    ),
    Criterion(
        "charm",
        "Cute",
        "",
        "High: a face, a pose or a small gesture makes you soft, and it is one that you can name. Low: round "
        "shapes and big eyes, but nobody does anything that you would tell a friend.",
    ),
    Criterion(
        "laugh",
        "Funny",
        "",
        "High: you expected one thing and got a better one, with a pause in the right place. Low: you see "
        "that a "
        "joke was meant. If the film does not try to be funny, it is not shown.",
    ),
    Criterion(
        "payoff",
        "Worth the wait",
        "",
        "High: the end answers the start, and the film is over when it has. Low: nothing comes of it, you "
        "saw it "
        "coming from far away, or it goes on after its best moment.",
    ),
    Criterion(
        "again",
        "Worth a second look",
        "",
        "High: you would watch it once more at once, for a detail that you can name, or because the end "
        "leads into "
        "the start. Low: you have seen all of it after one time.",
    ),
)
FILM_RUBRIC = Rubric(FILM_CRITERIA)


def questions(rubric: Rubric, start: str, films: str) -> str:
    """What a viewer is told by when everything else is said. Before the film, it would say what to look for:
    a maker's own criteria may even name the joke."""
    against = (
        f"\n\nThe maker wants the {films} to be held against this:\n{rubric.against}"
        if rubric.against
        else ""
    )
    return f"{start}\n{rubric.shown()}{against}"
