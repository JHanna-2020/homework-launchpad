import os
from datetime import date, datetime, timezone

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import schemas
from .auth import create_token, current_user, hash_password, verify_password
from .breakdown import KINDS, break_down
from .db import get_db
from .models import Assignment, FocusSession, Step, StuckEvent, User
from .planning import local_today, plan_dates, streak, to_local_date
from .reality import DEFAULT_DAILY_MINUTES, assess, calibration_factor, estimate_for, remaining_minutes
from .stuck import rescue, summarize

app = FastAPI(title="Homework Launchpad")

origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])

# The browser sends its UTC offset in minutes (positive = ahead of UTC) so "today",
# due dates and streaks follow the user's clock instead of the server's.
TzOffset = Query(0, ge=-840, le=840, alias="tz_offset", description="Minutes ahead of UTC")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


# ---------- auth ----------


@app.post("/auth/register", response_model=schemas.Token, status_code=status.HTTP_201_CREATED)
def register(body: schemas.Credentials, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(email=email, password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # a concurrent signup won the race
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    return schemas.Token(access_token=create_token(user.id))


@app.post("/auth/login", response_model=schemas.Token)
def login(body: schemas.Credentials, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    return schemas.Token(access_token=create_token(user.id))


# ---------- assignments ----------


def _aware(dt: datetime) -> datetime:
    """SQLite hands back naive datetimes; everything is stored as UTC."""
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _owned(db: Session, user: User, assignment_id: int) -> Assignment:
    a = db.get(Assignment, assignment_id)
    if a is None or a.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Assignment not found")
    return a


def _owned_step(db: Session, user: User, step_id: int) -> Step:
    step = db.get(Step, step_id)
    if step is None or step.assignment.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Step not found")
    return step


@app.get("/assignments", response_model=list[schemas.AssignmentOut])
def list_assignments(user: User = Depends(current_user), db: Session = Depends(get_db)):
    stmt = (
        select(Assignment)
        .where(Assignment.user_id == user.id)
        .order_by(Assignment.done, Assignment.due_at.is_(None), Assignment.due_at, Assignment.id)
    )
    return list(db.scalars(stmt))


@app.post("/assignments", response_model=schemas.AssignmentOut, status_code=status.HTTP_201_CREATED)
def create_assignment(body: schemas.AssignmentCreate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = Assignment(user_id=user.id, **body.model_dump())
    db.add(a)
    db.commit()
    return a


@app.patch("/assignments/{assignment_id}", response_model=schemas.AssignmentOut)
def update_assignment(
    assignment_id: int,
    body: schemas.AssignmentUpdate,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    a = _owned(db, user, assignment_id)
    changes = body.model_dump(exclude_unset=True)
    if any(changes.get(k, "") is None for k in ("title", "course", "notes", "done")):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "title, course, notes and done cannot be null")
    for key, value in changes.items():
        setattr(a, key, value)
    db.commit()
    return a


@app.delete("/assignments/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_assignment(assignment_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    a = _owned(db, user, assignment_id)
    db.query(FocusSession).filter(FocusSession.assignment_id == a.id).update({"assignment_id": None})
    db.query(StuckEvent).filter(StuckEvent.assignment_id == a.id).update({"assignment_id": None})
    db.delete(a)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------- steps ----------


def _sync_done(a: Assignment) -> None:
    """An assignment is done when it has steps and every one is finished."""
    a.done = bool(a.steps) and all(s.done for s in a.steps)


def _replan(a: Assignment, tz_offset: int) -> None:
    """Spread the unfinished steps between today and the day before the due date."""
    today = local_today(tz_offset)
    due = to_local_date(a.due_at, tz_offset) if a.due_at else None
    todo = [s for s in a.steps if not s.done]
    for step, day in zip(todo, plan_dates(len(todo), today, due)):
        step.planned_for = day


@app.get("/breakdown-kinds")
def breakdown_kinds() -> list[str]:
    return KINDS


@app.post("/assignments/{assignment_id}/breakdown", response_model=schemas.AssignmentOut)
def breakdown(
    assignment_id: int,
    replace: bool = False,
    kind: str | None = Query(None, description="Force a template; omit to guess from the title"),
    tz_offset: int = TzOffset,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Turn an assignment into small steps and schedule them. Rule-based, no paid API."""
    a = _owned(db, user, assignment_id)
    if kind is not None and kind not in KINDS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"kind must be one of: {', '.join(KINDS)}")
    if a.steps and not replace:
        raise HTTPException(status.HTTP_409_CONFLICT, "Assignment already has steps (use replace=true)")
    # Finished steps hold the real-time data behind your pace factor and streak, so keep them.
    for step in [s for s in a.steps if not s.done]:
        a.steps.remove(step)
    start = len(a.steps)
    a.steps.extend(
        Step(position=start + i, text=t, estimate_minutes=estimate_for(t))
        for i, t in enumerate(break_down(a.title, a.notes, kind))
    )
    _sync_done(a)
    _replan(a, tz_offset)
    db.commit()
    return a


@app.post("/assignments/{assignment_id}/replan", response_model=schemas.AssignmentOut)
def replan(
    assignment_id: int,
    tz_offset: int = TzOffset,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    a = _owned(db, user, assignment_id)
    _replan(a, tz_offset)
    db.commit()
    return a


@app.post("/assignments/{assignment_id}/steps", response_model=schemas.AssignmentOut, status_code=status.HTTP_201_CREATED)
def add_step(
    assignment_id: int,
    body: schemas.StepCreate,
    tz_offset: int = TzOffset,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    a = _owned(db, user, assignment_id)
    a.steps.append(Step(position=len(a.steps), text=body.text, estimate_minutes=estimate_for(body.text)))
    _sync_done(a)
    _replan(a, tz_offset)
    db.commit()
    return a


@app.patch("/steps/{step_id}", response_model=schemas.AssignmentOut)
def update_step(
    step_id: int,
    body: schemas.StepUpdate,
    tz_offset: int = TzOffset,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    step = _owned_step(db, user, step_id)
    data = body.model_dump(exclude_unset=True)
    if "text" in data:
        step.text = data["text"]
    if "done" in data:
        if data["done"] and not step.done:
            step.completed_on = local_today(tz_offset)
        elif not data["done"]:
            step.completed_on = None
        step.done = data["done"]
    if "estimate_minutes" in data:
        step.estimate_minutes = data["estimate_minutes"]
    if "actual_minutes" in data:
        step.actual_minutes = data["actual_minutes"]
    a = step.assignment
    if "done" in data:  # other edits must not override a manually set assignment status
        _sync_done(a)
    db.commit()
    return a


@app.delete("/steps/{step_id}", response_model=schemas.AssignmentOut)
def delete_step(
    step_id: int,
    tz_offset: int = TzOffset,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    step = _owned_step(db, user, step_id)
    a = step.assignment
    a.steps.remove(step)
    for i, s in enumerate(a.steps):
        s.position = i
    _sync_done(a)
    _replan(a, tz_offset)
    db.commit()
    return a


# ---------- stuck rescue ----------


@app.post("/steps/{step_id}/stuck", response_model=schemas.StuckResult)
def stuck(
    step_id: int,
    body: schemas.StuckCreate,
    tz_offset: int = TzOffset,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """"I can't start this." Log why, then swap in a fix that matches the reason."""
    step = _owned_step(db, user, step_id)
    if step.done:
        raise HTTPException(status.HTTP_409_CONFLICT, "That step is already done")
    a = step.assignment
    fix = rescue(body.reason, step.text, max(1, step.estimate_minutes or 15))
    new = [Step(text=t, estimate_minutes=m) for t, m in fix.new_steps]
    steps = list(a.steps)
    at = steps.index(step)
    steps[at : at + (1 if fix.replace_original else 0)] = new  # replace the step, or slot in before it
    a.steps[:] = steps
    for i, st in enumerate(a.steps):
        st.position = i
    _sync_done(a)
    _replan(a, tz_offset)
    db.add(StuckEvent(user_id=user.id, assignment_id=a.id, reason=body.reason))
    db.commit()
    return schemas.StuckResult(message=fix.message, assignment=a)


@app.get("/stuck/insights", response_model=schemas.StuckInsights)
def stuck_insights(user: User = Depends(current_user), db: Session = Depends(get_db)):
    reasons = list(db.scalars(select(StuckEvent.reason).where(StuckEvent.user_id == user.id)))
    return summarize(reasons).__dict__


# ---------- focus sessions and streak ----------


@app.post("/focus-sessions", status_code=status.HTTP_201_CREATED)
def log_focus(
    body: schemas.FocusCreate,
    tz_offset: int = TzOffset,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    if body.assignment_id is not None:
        _owned(db, user, body.assignment_id)
    if body.step_id is not None:
        # Time spent in the focus timer counts toward the step's real duration.
        step = _owned_step(db, user, body.step_id)
        if body.assignment_id is not None and step.assignment_id != body.assignment_id:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Step does not belong to that assignment")
        step.actual_minutes = (step.actual_minutes or 0) + body.minutes
    db.add(FocusSession(user_id=user.id, assignment_id=body.assignment_id, minutes=body.minutes, day=local_today(tz_offset)))
    db.commit()
    return {"ok": True}


def _calibration(db: Session, user: User) -> tuple[float, int]:
    rows = db.execute(
        select(Step.estimate_minutes, Step.actual_minutes)
        .join(Assignment)
        .where(Assignment.user_id == user.id, Step.done.is_(True), Step.actual_minutes.is_not(None))
    ).all()
    return calibration_factor([(e, a) for e, a in rows])


@app.get("/reality", response_model=schemas.RealityReport)
def reality(
    daily_minutes: int = Query(DEFAULT_DAILY_MINUTES, ge=15, le=720),
    tz_offset: int = TzOffset,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Is each open assignment doable in the time you have, given how long *you* really take?"""
    factor, samples = _calibration(db, user)
    today = local_today(tz_offset)
    out: dict[int, schemas.RealityOut] = {}
    for a in db.scalars(select(Assignment).where(Assignment.user_id == user.id, Assignment.done.is_(False))):
        if not a.steps:
            continue
        remaining = sum(remaining_minutes(s.estimate_minutes, s.actual_minutes) for s in a.steps if not s.done)
        due = to_local_date(a.due_at, tz_offset) if a.due_at else None
        passed = a.due_at is not None and _aware(a.due_at) < datetime.now(timezone.utc)
        r = assess(remaining, factor, today, due, daily_minutes, passed)
        out[a.id] = schemas.RealityOut(**r.__dict__)
    return schemas.RealityReport(estimate_factor=factor, calibration_samples=samples, daily_minutes=daily_minutes, assignments=out)


@app.get("/stats", response_model=schemas.Stats)
def stats(tz_offset: int = TzOffset, user: User = Depends(current_user), db: Session = Depends(get_db)):
    today = local_today(tz_offset)
    focus_days = set(db.scalars(select(FocusSession.day).where(FocusSession.user_id == user.id)))
    step_rows = db.execute(
        select(Step.completed_on).join(Assignment).where(Assignment.user_id == user.id, Step.done.is_(True))
    ).all()
    step_days: set[date] = {r[0] for r in step_rows if r[0] is not None}
    total, today_total = db.execute(
        select(
            func.coalesce(func.sum(FocusSession.minutes), 0),
            func.coalesce(func.sum(FocusSession.minutes).filter(FocusSession.day == today), 0),
        ).where(FocusSession.user_id == user.id)
    ).one()
    factor, samples = _calibration(db, user)
    return schemas.Stats(
        estimate_factor=factor,
        calibration_samples=samples,
        streak=streak(focus_days | step_days, today),
        today_minutes=today_total,
        total_minutes=total,
        steps_done=len(step_rows),
    )
