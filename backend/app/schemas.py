from datetime import date, datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AssignmentCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    course: str = Field(default="", max_length=100)
    notes: str = ""
    due_at: datetime | None = None


class AssignmentUpdate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=200)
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


class Stats(BaseModel):
    streak: int
    today_minutes: int
    total_minutes: int
    steps_done: int
    estimate_factor: float = 1.0
    calibration_samples: int = 0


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
