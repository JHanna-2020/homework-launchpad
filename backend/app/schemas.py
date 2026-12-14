import unicodedata
from datetime import date, datetime, timezone
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, field_validator


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class GoogleCredential(BaseModel):
    credential: str = Field(min_length=20, max_length=5000)


class AuthConfig(BaseModel):
    google_client_id: str | None


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AssignmentCreate(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    course: str = Field(default="", max_length=100)
    notes: str = ""
    due_at: datetime | None = None


class ImportRequest(BaseModel):
    text: str = Field(min_length=1, max_length=8000)


class AssignmentUpdate(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None = None
    course: str | None = Field(default=None, max_length=100)
    notes: str | None = None
    due_at: datetime | None = None
    done: bool | None = None


class StepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position: int
    text: str
    planned_for: date | None
    done: bool
    estimate_minutes: int
    actual_minutes: int | None


class StepCreate(BaseModel):
    text: str = Field(min_length=1, max_length=300)


class StepUpdate(BaseModel):
    text: str | None = Field(default=None, min_length=1, max_length=300)
    done: bool | None = None
    estimate_minutes: int | None = Field(default=None, ge=1, le=600)
    actual_minutes: int | None = Field(default=None, ge=1, le=1000)


class FocusCreate(BaseModel):
    assignment_id: int | None = None
    step_id: int | None = None
    minutes: int = Field(ge=1, le=180)


class CommitmentCreate(BaseModel):
    step_id: int


class CommitmentOut(BaseModel):
    day: date
    step_id: int
    text: str
    assignment_id: int
    assignment_title: str
    done: bool


class Stats(BaseModel):
    streak: int
    today_minutes: int
    total_minutes: int
    steps_done: int
    estimate_factor: float = 1.0
    calibration_samples: int = 0
    commitments_made: int = 0
    commitments_kept: int = 0


class ReviewDay(BaseModel):
    day: date
    minutes: int
    steps_done: int


class ReviewWeek(BaseModel):
    minutes: int
    steps_done: int
    active_days: int
    promises_made: int
    promises_kept: int


class ReviewOut(BaseModel):
    days: list[ReviewDay]
    this_week: ReviewWeek
    last_week: ReviewWeek
    estimate_factor: float
    calibration_samples: int


class RealityOut(BaseModel):
    verdict: str
    remaining_minutes: int
    adjusted_minutes: int
    days_left: int
    start_by: date | None
    message: str


class RealityReport(BaseModel):
    estimate_factor: float
    calibration_samples: int
    daily_minutes: int
    assignments: dict[int, RealityOut]


class AssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    course: str
    notes: str
    due_at: datetime | None
    done: bool
    created_at: datetime
    steps: list[StepOut] = []

    @field_validator("due_at", "created_at")
    @classmethod
    def _utc(cls, v: datetime | None) -> datetime | None:
        """SQLite drops tzinfo; everything is stored as UTC, so say so (else browsers read it as local time)."""
        return v.replace(tzinfo=timezone.utc) if v is not None and v.tzinfo is None else v


class StuckCreate(BaseModel):
    reason: Literal["too_big", "unclear", "dreading", "tired", "distracted"]


class StuckResult(BaseModel):
    message: str
    assignment: AssignmentOut


class StuckInsights(BaseModel):
    total: int
    by_reason: dict[str, int]
    top_reason: str | None
    tip: str


_KEEP_FORMAT = "\u200c\u200d\u200e\u200f"  # ZWNJ, ZWJ, LRM, RLM
_INVISIBLE_FILLERS = "\u2800\u3164\u115f\u1160\uffa0\u180e\u034f\u17b4\u17b5"


class Settings(BaseModel):
    """What the settings screen shows. display_name is the name partners see."""

    daily_minutes: int
    display_name: str


class SettingsUpdate(BaseModel):
    """Send only what you want to change. An empty display_name goes back to the default."""

    daily_minutes: int | None = Field(None, ge=15, le=720)
    display_name: str | None = Field(None, max_length=200)

    @field_validator("display_name")
    @classmethod
    def _clean_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        # Drop control characters and invisible fillers, but keep ZWNJ/ZWJ (U+200C/D): real names
        # (Persian, Indic scripts) and emoji sequences need them. Collapse runs of spaces.
        v = "".join(" " if unicodedata.category(ch) == "Cc" else ch for ch in v)  # tabs/newlines act as spaces
        v = "".join(
            ch for ch in v if (unicodedata.category(ch) != "Cf" or ch in _KEEP_FORMAT) and ch not in _INVISIBLE_FILLERS
        )
        v = " ".join(v.split())
        if v and not any(ch.isalnum() for ch in v):
            raise ValueError("Name needs at least one letter or number")
        if len(v) > 24:
            raise ValueError("Name can be at most 24 characters")
        return v


class InviteOut(BaseModel):
    code: str


class PartnerAdd(BaseModel):
    code: str = Field(min_length=4, max_length=32)


class PartnerOut(BaseModel):
    user_id: int
    name: str
    streak: int
    today_minutes: int
    steps_done: int
    one_thing: str  # none | pending | kept
    cheered_today: bool


class CheersOut(BaseModel):
    count_today: int
    from_names: list[str]
