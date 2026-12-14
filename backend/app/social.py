"""Accountability partners: link up with a friend and see each other's effort, not each other's work.

Privacy by design: a partner sees a display name (the part of the email before the @),
streak, minutes focused today, steps finished, and whether today's one thing is kept.
They never see assignment titles, courses, due dates, notes or step text.
"""

import secrets
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .commitments import is_kept
from .models import Assignment, Commitment, FocusSession, Partnership, Step, User
from .planning import streak


def display_name(user: User) -> str:
    return user.email.split("@")[0]


def new_invite_code() -> str:
    return secrets.token_urlsafe(6).replace("_", "x").replace("-", "y")[:8].upper()


def ensure_invite_code(db: Session, user: User) -> str:
    if not user.invite_code:
        for _ in range(5):
            code = new_invite_code()
            if not db.scalar(select(User.id).where(User.invite_code == code)):
                user.invite_code = code
                db.commit()
                break
    return user.invite_code


def are_partners(db: Session, a: int, b: int) -> bool:
    return db.scalar(select(Partnership.id).where(Partnership.user_id == a, Partnership.partner_id == b)) is not None


def activity(db: Session, user_id: int, today: date) -> tuple[int, int, int]:
    """(streak, minutes focused today, steps finished) for a user."""
    focus_days = set(db.scalars(select(FocusSession.day).where(FocusSession.user_id == user_id)))
    step_days = set(
        db.scalars(
            select(Step.completed_on)
            .join(Assignment)
            .where(Assignment.user_id == user_id, Step.done.is_(True), Step.completed_on.is_not(None))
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
    if c is None:
        return "none"
    if is_kept(c):
        return "kept"
    return "pending" if c.step is not None else "none"
