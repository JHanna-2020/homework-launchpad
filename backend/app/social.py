"""Accountability partners: link up with a friend and see each other's effort, not each other's work.

Privacy by design: a partner sees a display name (the part of the email before the @),
streak, minutes focused today, steps finished, and whether today's one thing is kept.
They never see assignment titles, courses, due dates, notes or step text.
"""

import secrets
import time
from datetime import date, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .commitments import is_kept
from .models import Assignment, Commitment, FocusSession, Partnership, Step, User
from .planning import streak


def display_name(user: User) -> str:
    return user.display_name or user.email.split("@")[0]


def new_invite_code() -> str:
    return secrets.token_urlsafe(6).replace("_", "x").replace("-", "y")[:8].upper()


def assign_invite_code(db: Session, user: User, commit: bool = True) -> str:
    """Give the user a fresh unique code (replacing any old one, which stops working).

    With commit=False the caller's transaction commits it together with its own changes.
    """
    for _ in range(20):
        code = new_invite_code()
        if not db.scalar(select(User.id).where(User.invite_code == code)):
            user.invite_code = code
            if commit:
                db.commit()
            return code
    raise RuntimeError("could not generate a unique invite code")


def ensure_invite_code(db: Session, user: User) -> str:
    """Return the user's code, creating one only if none exists.

    The UPDATE only fires while the column is still NULL, so two simultaneous first calls can't
    overwrite each other's code: the loser just re-reads the winner's.
    """
    if user.invite_code:
        return user.invite_code
    for _ in range(20):
        code = new_invite_code()
        try:
            db.execute(update(User).where(User.id == user.id, User.invite_code.is_(None)).values(invite_code=code))
            db.commit()
        except IntegrityError:  # someone else holds that code: try another
            db.rollback()
            continue
        db.refresh(user)
        if user.invite_code:
            return user.invite_code
    raise RuntimeError("could not generate a unique invite code")


class AttemptLimiter:
    """Allow only a few bad invite codes per user per window. In memory, so per server process."""

    def __init__(self, max_failures: int = 10, window_seconds: int = 3600) -> None:
        self.max_failures = max_failures
        self.window = window_seconds
        self._failures: dict[int, list[float]] = {}

    def _recent(self, user_id: int) -> list[float]:
        cutoff = time.monotonic() - self.window
        recent = [t for t in self._failures.get(user_id, []) if t > cutoff]
        self._failures[user_id] = recent
        return recent

    def blocked(self, user_id: int) -> bool:
        return len(self._recent(user_id)) >= self.max_failures

    def record_failure(self, user_id: int) -> None:
        self._recent(user_id).append(time.monotonic())

    def reset(self) -> None:
        self._failures.clear()


limiter = AttemptLimiter()


def are_partners(db: Session, a: int, b: int) -> bool:
    return db.scalar(select(Partnership.id).where(Partnership.user_id == a, Partnership.partner_id == b)) is not None


def activity(db: Session, user_id: int, today: date) -> tuple[int, int, int]:
    """(streak, minutes focused today, steps finished) for a user."""
    # A streak only needs the recent past, so don't load a user's whole history.
    since = today - timedelta(days=366)
    focus_days = set(db.scalars(select(FocusSession.day).where(FocusSession.user_id == user_id, FocusSession.day >= since)))
    step_days = set(
        db.scalars(
            select(Step.completed_on)
            .join(Assignment)
            .where(Assignment.user_id == user_id,
                Step.done.is_(True),
                Step.completed_on.is_not(None),
                Step.completed_on >= since,
            )
        )
    )
    today_minutes = db.scalar(
        select(func.coalesce(func.sum(FocusSession.minutes), 0)).where(FocusSession.user_id == user_id, FocusSession.day == today)
    )
    steps_done = db.scalar(
        select(func.count(Step.id)).join(Assignment).where(Assignment.user_id == user_id, Step.done.is_(True))
    )
    return streak(focus_days | step_days, today), int(today_minutes), int(steps_done)


def one_thing_status(db: Session, user_id: int, today: date) -> str:
    c = db.scalar(select(Commitment).where(Commitment.user_id == user_id, Commitment.day == today))
    if c is None or c.step is None:  # no promise, or its step was deleted
        return "none"
    return "kept" if is_kept(c) else "pending"
