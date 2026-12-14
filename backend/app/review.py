"""Weekly review: the last 7 days next to the 7 before, so you can see if you're trending up."""
from collections import Counter
from datetime import date, timedelta

from .commitments import tally
from .models import Commitment


def week_summary(
    today: date,
    focus_minutes: dict[date, int],
    steps_done: Counter[date],
    commitments: list[Commitment],
) -> dict:
    days = [today - timedelta(days=i) for i in range(13, -1, -1)]  # 14 days, oldest first
    this_week, last_week = days[7:], days[:7]

    def window(ds: list[date]) -> dict:
        in_window = [c for c in commitments if ds[0] <= c.day <= ds[-1]]
        made, kept = tally(in_window, today)
        return {
            "minutes": sum(focus_minutes.get(d, 0) for d in ds),
            "steps_done": sum(steps_done.get(d, 0) for d in ds),
            "active_days": sum(1 for d in ds if focus_minutes.get(d, 0) or steps_done.get(d, 0)),
            "promises_made": made,
            "promises_kept": kept,
        }

    return {
        "days": [{"day": d, "minutes": focus_minutes.get(d, 0), "steps_done": steps_done.get(d, 0)} for d in this_week],
        "this_week": window(this_week),
        "last_week": window(last_week),
    }
