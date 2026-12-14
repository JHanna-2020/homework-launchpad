from datetime import date

from .models import Commitment


def is_kept(c: Commitment) -> bool:
    """Kept = the step got finished on the promised day (not days later).

    A step deleted after the promise leaves step=None, which isn't kept. Finished steps always
    record completed_on, so a missing date never counts as kept.
    """
    step = c.step
    if step is None or not step.done or step.completed_on is None:
        return False
    return step.completed_on <= c.day


def tally(commitments: list[Commitment], today: date) -> tuple[int, int]:
    """(made, kept).

    Today's still-open promise isn't counted yet, so it can't look like a failure. A promise whose
    step was deleted isn't counted either way: you can't fail work that no longer exists.
    """
    made = kept = 0
    for c in commitments:
        if c.step is None:
            continue
        k = is_kept(c)
        if k or c.day < today:
            made += 1
            kept += int(k)
    return made, kept
