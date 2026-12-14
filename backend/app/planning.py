from datetime import date, datetime, timedelta, timezone


def local_today(tz_offset_minutes: int = 0) -> date:
    """Today's date for a user whose clock is tz_offset_minutes ahead of UTC."""
    return (datetime.now(timezone.utc) + timedelta(minutes=tz_offset_minutes)).date()


def to_local_date(dt: datetime, tz_offset_minutes: int = 0) -> date:
    if dt.tzinfo is None:  # SQLite hands back naive datetimes; we always store UTC
        dt = dt.replace(tzinfo=timezone.utc)
    return (dt + timedelta(minutes=tz_offset_minutes)).date()


def plan_dates(n_steps: int, today: date, due: date | None) -> list[date]:
    """Spread steps evenly from today so the last one lands the day before the due date.

    - No due date: one step per day starting today.
    - Due tomorrow or sooner: everything is planned for today.
    - Overdue: everything is planned for today.
    """
    if n_steps <= 0:
        return []
    if due is None:
        return [today + timedelta(days=i) for i in range(n_steps)]
    last = max(today, due - timedelta(days=1))
    span = (last - today).days
    if n_steps == 1 or span == 0:
        return [today if span == 0 else last] * n_steps
    return [today + timedelta(days=round(i * span / (n_steps - 1))) for i in range(n_steps)]


def streak(active_days: set[date], today: date) -> int:
    """Consecutive active days ending today. Today not being active yet doesn't break it."""
    day = today if today in active_days else today - timedelta(days=1)
    count = 0
    while day in active_days:
        count += 1
        day -= timedelta(days=1)
    return count
