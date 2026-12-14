from datetime import date

from .models import Commitment


def is_kept(c: Commitment) -> bool:
    """Kept = the step got finished on the promised day (not days later).

    A step deleted after the promise leaves step=None, which counts as not kept.
    """
    step = c.step
    if step is None or not step.done:
        return False
    return step.completed_on is None or step.completed_on <= c.day


def tally(commitments: list[Commitment], today: date) -> tuple[int, int]:
    """(made, kept). Today's still-open promise isn't counted yet, so it can't look like a failure."""
    made = kept = 0
    for c in commitments:
        k = is_kept(c)
        if k or c.day < today:
            made += 1
            kept += int(k)
    return made, kept
