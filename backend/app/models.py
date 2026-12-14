from datetime import date, datetime, timezone

from sqlalchemy import Date, DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # Minutes of homework you can realistically do per day; drives the reality check.
    daily_minutes: Mapped[int] = mapped_column(default=90, server_default="90")
    # Name shown to accountability partners; falls back to the email prefix when empty.
    display_name: Mapped[str | None] = mapped_column(String(24), nullable=True)
    # Shared on purpose with a friend so they can link up as accountability partners.
    # Browser UTC offset (minutes) last seen, so a partner's "today" is theirs, not the viewer's.
    tz_offset: Mapped[int] = mapped_column(default=0, server_default="0")
    invite_code: Mapped[str | None] = mapped_column(String(32), unique=True, index=True, nullable=True)

    assignments: Mapped[list["Assignment"]] = relationship(back_populates="owner", cascade="all, delete-orphan")


class Assignment(Base):
    __tablename__ = "assignments"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    course: Mapped[str] = mapped_column(String(100), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    done: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    owner: Mapped[User] = relationship(back_populates="assignments")
    steps: Mapped[list["Step"]] = relationship(
        back_populates="assignment", cascade="all, delete-orphan", order_by="Step.position"
    )


class Step(Base):
    __tablename__ = "steps"

    id: Mapped[int] = mapped_column(primary_key=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id"), index=True)
    position: Mapped[int] = mapped_column(default=0)
    text: Mapped[str] = mapped_column(String(300))
    planned_for: Mapped[date | None] = mapped_column(Date, nullable=True)
    done: Mapped[bool] = mapped_column(default=False)
    completed_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    estimate_minutes: Mapped[int] = mapped_column(default=25, server_default="25")
    actual_minutes: Mapped[int | None] = mapped_column(nullable=True)

    assignment: Mapped[Assignment] = relationship(back_populates="steps")
    # No delete cascade: deleting a step keeps its promise row (step_id becomes NULL),
    # so the history still shows it as a promise that wasn't kept.
    commitments: Mapped[list["Commitment"]] = relationship(back_populates="step")


class FocusSession(Base):
    __tablename__ = "focus_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    assignment_id: Mapped[int | None] = mapped_column(ForeignKey("assignments.id"), nullable=True)
    minutes: Mapped[int]
    day: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class StuckEvent(Base):
    """One time the user said they were stuck on a step, and why."""

    __tablename__ = "stuck_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    assignment_id: Mapped[int | None] = mapped_column(ForeignKey("assignments.id"), nullable=True)
    reason: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

class Commitment(Base):
    """The one step you promised yourself to do on a given day."""

    __tablename__ = "commitments"
    __table_args__ = (UniqueConstraint("user_id", "day", name="uq_commitment_user_day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    step_id: Mapped[int | None] = mapped_column(ForeignKey("steps.id", ondelete="SET NULL"), index=True, nullable=True)
    day: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    step: Mapped[Step | None] = relationship(back_populates="commitments")


class Partnership(Base):
    """One row per direction: (a, b) and (b, a) both exist once two people are linked."""

    __tablename__ = "partnerships"
    __table_args__ = (UniqueConstraint("user_id", "partner_id", name="uq_partnership_pair"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    partner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Cheer(Base):
    """A small encouragement from one partner to another. One per sender, recipient and day."""

    __tablename__ = "cheers"
    __table_args__ = (UniqueConstraint("from_id", "to_id", "day", name="uq_cheer_per_day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    from_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    to_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    day: Mapped[date] = mapped_column(Date)
