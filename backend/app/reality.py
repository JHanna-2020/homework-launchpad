"""Reality check: compare your plan with how long things really take *you*.

Most trackers store due dates and never ask "can you actually finish this in time?".
Here every step has an estimate, finished steps record the real time, and the ratio
between the two becomes a personal fudge factor used to judge every open assignment.
"""

import math
import re
from dataclasses import dataclass
from datetime import date, timedelta

DEFAULT_DAILY_MINUTES = 90
MIN_SAMPLES = 3  # finished steps needed before we trust the personal factor
FACTOR_RANGE = (0.5, 4.0)

_TINY = re.compile(r"\b(submit|post|proofread|check formatting|email|message|readme|commit|hello world|stubs?)\b|^(write|open|list|find|sketch) .{0,50}$", re.I)
_HEAVY = re.compile(r"\b(draft|work through|solve|study|practice|read the first|finish the rest|fill in|polish|do the rest|simulate|debug|get the easiest part|build or write|attempt|redo|merge everyone|do your own piece|make the tables)\b", re.I)


def estimate_for(text: str) -> int:
    """Rough default estimate (minutes) for a step, before we know anything about the user."""
    if re.search(r"\b(submit|post)\b", text, re.I):
        return 5
    if _HEAVY.search(text):
        return 45
    if _TINY.search(text):
        return 10
    return 25


def remaining_minutes(estimate: int, logged: int | None) -> int:
    """Estimate left on an unfinished step, after subtracting time already logged on it."""
    if not logged:
        return estimate
    return max(estimate - logged, 5)  # never claim a step is done until you tick it


def calibration_factor(pairs: list[tuple[int, int]]) -> tuple[float, int]:
    """(factor, samples) from (estimate, actual) pairs. 1.0 until there is enough data."""
    usable = [(e, a) for e, a in pairs if e > 0 and a > 0]
    if len(usable) < MIN_SAMPLES:
        return 1.0, len(usable)
    ratio = sum(a for _, a in usable) / sum(e for e, _ in usable)
    return round(min(max(ratio, FACTOR_RANGE[0]), FACTOR_RANGE[1]), 2), len(usable)


@dataclass
class Reality:
    verdict: str  # ok | tight | unrealistic | overdue | no_due_date | done
    remaining_minutes: int
    adjusted_minutes: int
    days_left: int
    start_by: date | None
    message: str


def _fmt(minutes: int) -> str:
    h, m = divmod(minutes, 60)
    return f"{h}h {m:02d}m" if h else f"{m}m"


def assess(
    remaining: int, factor: float, today: date, due: date | None, daily_minutes: int, due_passed: bool = False
) -> Reality:
    """`due_passed` is True when the exact due time (not just the date) is already behind us."""
    adjusted = math.ceil(remaining * factor)
    if remaining == 0:
        return Reality("done", 0, 0, 0, None, "Every step is finished.")
    if due is None:
        return Reality("no_due_date", remaining, adjusted, 0, None, f"About {_fmt(adjusted)} of work left. Add a due date to check it against your time.")
    if due < today or due_passed:
        return Reality("overdue", remaining, adjusted, 0, None, f"Past due, with about {_fmt(adjusted)} left. Start now, and consider emailing your instructor.")

    last_work_day = max(today, due - timedelta(days=1))
    days_left = (last_work_day - today).days + 1
    days_needed = max(1, math.ceil(adjusted / daily_minutes))
    start_by = last_work_day - timedelta(days=days_needed - 1)
    capacity = days_left * daily_minutes

    scaled = f" (your estimates usually run {factor}x)" if factor != 1.0 else ""
    if adjusted > capacity:
        return Reality(
            "unrealistic", remaining, adjusted, days_left, start_by,
            f"You'll likely need {_fmt(adjusted)}{scaled} but only have room for {_fmt(capacity)} at {daily_minutes} min/day. "
            "Start today, trim steps, or ask for more time.",
        )
    if adjusted > 0.6 * capacity:
        return Reality(
            "tight", remaining, adjusted, days_left, start_by,
            f"Tight: about {_fmt(adjusted)}{scaled} of work. To stay on track at {daily_minutes} min/day, start by {start_by:%a %b %d}.",
        )
    return Reality(
        "ok", remaining, adjusted, days_left, start_by,
        f"On track: about {_fmt(adjusted)}{scaled}. Latest comfortable start is {start_by:%a %b %d}.",
    )
