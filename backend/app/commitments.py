from datetime import date

from .models import Commitment


def is_kept(c: Commitment) -> bool:
    """Kept = the step got finished on the promised day (not days later).

    A step deleted after the promise leaves step=None, which isn't kept (tally still counts it as made once the day has passed). Finished steps always
    record completed_on, so a missing date never counts as kept.
    """
    step = c.step
    if step is None or not step.done or step.completed_on is None:
        return False
    return step.completed_on <= c.day


def tally(commitments: list[Commitment], today: date) -> tuple[int, int]:
    """(made, kept).

    Today's still-open promise isn't counted yet, so it can't look like a failure. A past promise
    whose step was deleted counts as made but not kept, so deleting the step can't dodge a miss.
    """
    made = kept = 0
    for c in commitments:
        k = is_kept(c)
        if k or c.day < today:
            made += 1
            kept += int(k)
    return made, kept
