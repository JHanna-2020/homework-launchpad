from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AssignmentCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    course: str = Field(default="", max_length=100)
    notes: str = ""
    due_at: datetime | None = None


class AssignmentUpdate(BaseModel):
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


class StepCreate(BaseModel):
    text: str = Field(min_length=1, max_length=300)


class StepUpdate(BaseModel):
    text: str | None = Field(default=None, min_length=1, max_length=300)
    done: bool | None = None


class FocusCreate(BaseModel):
    assignment_id: int | None = None
    minutes: int = Field(ge=1, le=180)


class Stats(BaseModel):
    streak: int
    today_minutes: int
    total_minutes: int
    steps_done: int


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
