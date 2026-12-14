import os
import secrets
from collections import Counter
from contextvars import ContextVar
from datetime import date, datetime, timedelta, timezone
from urllib.parse import parse_qs

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from . import google_auth, schemas
from .auth import create_token, current_user, hash_password, verify_password
from .breakdown import KINDS, break_down
from .db import get_db
from .frontend import mount_frontend
from .importer import MAX_LINES, parse_lines
from .commitments import is_kept, tally
from .models import Assignment, Cheer, Commitment, FocusSession, Partnership, Step, StuckEvent, User
from .planning import local_today, plan_dates, streak, to_local_date
from . import social
from .review import week_summary
from .reality import assess, calibration_factor, estimate_for, remaining_minutes
from .stuck import rescue, summarize

app = FastAPI(title="Homework Launchpad")

origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])

# The browser sends its UTC offset in minutes (positive = ahead of UTC) so "today",
# due dates and streaks follow the user's clock instead of the server's.
TzOffset = Query(0, ge=-840, le=840, alias="tz_offset", description="Minutes ahead of UTC")


tz_was_sent: ContextVar[bool] = ContextVar("tz_was_sent", default=False)


class TzSentMiddleware:
    """Notes whether the request's query string carried tz_offset, for _remember_tz."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            tz_was_sent.set("tz_offset" in parse_qs(scope.get("query_string", b"").decode("latin-1")))
        await self.app(scope, receive, send)


app.add_middleware(TzSentMiddleware)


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


@app.get("/auth/config", response_model=schemas.AuthConfig)
def auth_config():
    """What the login page needs to know. The Google client ID is public by design."""
    return schemas.AuthConfig(google_client_id=google_auth.client_id())


@app.post("/auth/google", response_model=schemas.Token)
def login_with_google(body: schemas.GoogleCredential, db: Session = Depends(get_db)):
    """Log in (or sign up) with a Google ID token. An existing account with the same email is reused,
    which is safe because Google has verified that email."""
    if google_auth.client_id() is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Google sign-in isn't set up on this server")
    try:
        claims = google_auth.verify_google_token(body.credential)
    except google_auth.GoogleAuthError as err:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(err))
    email = claims["email"].lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        # No usable password: the random one is never shown, so only Google can log this account in.
        user = User(email=email, password_hash=hash_password(secrets.token_urlsafe(32)))
        db.add(user)
        try:
            db.commit()
        except IntegrityError:  # a concurrent first sign-in created it
            db.rollback()
            user = db.scalar(select(User).where(User.email == email))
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


@app.post("/assignments/import", response_model=list[schemas.AssignmentOut], status_code=status.HTTP_201_CREATED)
def import_assignments(
    body: schemas.ImportRequest,
    tz_offset: int = TzOffset,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Paste a list (one assignment per line, dates optional) and get assignments with their steps."""
    if sum(1 for ln in body.text.splitlines() if ln.strip()) > MAX_LINES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Paste up to {MAX_LINES} lines at a time")
    parsed = parse_lines(body.text, local_today(tz_offset))
    if not parsed:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Paste at least one line with an assignment name")
    created = []
    for p in parsed:
        due = None
        if p.due is not None:  # the line's time is the user's clock; store UTC
            due = (p.due - timedelta(minutes=tz_offset)).replace(tzinfo=timezone.utc)
        a = Assignment(user_id=user.id, title=p.title, due_at=due)
        db.add(a)
        _apply_breakdown(a, None, tz_offset)
        created.append(a)
    db.commit()
    return created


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
    _apply_breakdown(a, kind, tz_offset)
    db.commit()
    return a


def _apply_breakdown(a: Assignment, kind: str | None, tz_offset: int) -> None:
    # Finished steps hold the real-time data behind your pace factor and streak, so keep them.
    for step in [s for s in a.steps if not s.done]:
        a.steps.remove(step)
    start = len(a.steps)
    a.steps.extend(
        Step(position=start + i, text=t, estimate_minutes=estimate_for(t))
        for i, t in enumerate(break_down(a.title, a.notes or "", kind))
    )
    _sync_done(a)
    _replan(a, tz_offset)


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
    _remember_tz(db, user, tz_offset)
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


# ---------- daily commitment ("your one thing today") ----------


def _commitment_out(c: Commitment) -> schemas.CommitmentOut:
    return schemas.CommitmentOut(
        day=c.day,
        step_id=c.step_id,
        text=c.step.text,
        assignment_id=c.step.assignment_id,
        assignment_title=c.step.assignment.title,
        done=is_kept(c),
    )


def _today_commitment(db: Session, user: User, today: date) -> Commitment | None:
    return db.scalar(select(Commitment).where(Commitment.user_id == user.id, Commitment.day == today))


@app.get("/commitment", response_model=schemas.CommitmentOut | None)
def get_commitment(tz_offset: int = TzOffset, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _remember_tz(db, user, tz_offset)
    c = _today_commitment(db, user, local_today(tz_offset))
    # A promise whose step was deleted is shown as "not picked yet" so you can choose again.
    return _commitment_out(c) if c and c.step else None


@app.put("/commitment", response_model=schemas.CommitmentOut)
def put_commitment(
    body: schemas.CommitmentCreate,
    tz_offset: int = TzOffset,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Pick the one step you'll do today. Choosing again replaces today's pick."""
    _remember_tz(db, user, tz_offset)
    step = _owned_step(db, user, body.step_id)
    if step.done:
        raise HTTPException(status.HTTP_409_CONFLICT, "That step is already finished")
    today = local_today(tz_offset)
    c = _today_commitment(db, user, today)
    if c is None:
        c = Commitment(user_id=user.id, day=today, step=step)
        db.add(c)
        try:
            db.commit()
            return _commitment_out(c)
        except IntegrityError:  # two requests raced to create today's row; fall through and update the winner
            db.rollback()
            c = _today_commitment(db, user, today)
            step = _owned_step(db, user, body.step_id)
    if is_kept(c):
        raise HTTPException(status.HTTP_409_CONFLICT, "You already kept today's promise")
    c.step = step  # set the relationship, not just the id: sessions don't expire on commit
    db.commit()
    return _commitment_out(c)


# ---------- accountability partners ----------


@app.get("/invite", response_model=schemas.InviteOut)
def my_invite(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return schemas.InviteOut(code=social.ensure_invite_code(db, user))


@app.post("/invite/regenerate", response_model=schemas.InviteOut)
def regenerate_invite(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Replace your invite code. The old one stops working; existing partners stay linked."""
    return schemas.InviteOut(code=social.assign_invite_code(db, user))


def _remember_tz(db: Session, user: User, tz_offset: int) -> None:
    # Only trust an offset the client actually sent; a request that omitted it carries the default 0.
    if not tz_was_sent.get():
        return
    if user.tz_offset != tz_offset:
        user.tz_offset = tz_offset
        db.commit()


@app.post("/partners", response_model=schemas.PartnerOut, status_code=status.HTTP_201_CREATED)
def add_partner(
    body: schemas.PartnerAdd,
    tz_offset: int = TzOffset,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Link up using a friend's invite code. The friend shared it on purpose, so this links both ways.

    The code is single-use: their next /invite shows a new one."""
    if social.limiter.blocked(user.id):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many wrong codes. Try again in an hour.")
    other = db.scalar(select(User).where(User.invite_code == body.code.strip().upper()))
    if other is None:
        social.limiter.record_failure(user.id)
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No one has that invite code")
    if other.id == user.id:
        raise HTTPException(status.HTTP_409_CONFLICT, "That's your own code. Send it to a friend.")
    if social.are_partners(db, user.id, other.id):
        raise HTTPException(status.HTTP_409_CONFLICT, "You're already partners")
    db.add_all([Partnership(user_id=user.id, partner_id=other.id), Partnership(user_id=other.id, partner_id=user.id)])
    # A code works once: using it retires it, so a forwarded code can't link a second person.
    social.assign_invite_code(db, other, commit=False)
    try:
        db.commit()
    except IntegrityError:  # both sides linked at the same moment
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "You're already partners")
    _remember_tz(db, user, tz_offset)
    return _partner_out(db, user, other)


def _partner_out(db: Session, me: User, other: User) -> schemas.PartnerOut:
    # Everything is measured in the partner's own day, so "today" means the same thing to both of you.
    today = local_today(other.tz_offset)
    streak_days, minutes, steps_done = social.activity(db, other.id, today)
    cheered = db.scalar(select(Cheer.id).where(Cheer.from_id == me.id, Cheer.to_id == other.id, Cheer.day == today))
    return schemas.PartnerOut(
        user_id=other.id,
        name=social.display_name(other),
        streak=streak_days,
        today_minutes=minutes,
        steps_done=steps_done,
        one_thing=social.one_thing_status(db, other.id, today),
        cheered_today=cheered is not None,
    )


@app.get("/partners", response_model=list[schemas.PartnerOut])
def list_partners(tz_offset: int = TzOffset, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _remember_tz(db, user, tz_offset)
    others = db.scalars(select(User).join(Partnership, Partnership.partner_id == User.id).where(Partnership.user_id == user.id))
    return [_partner_out(db, user, o) for o in others]


@app.delete("/partners/{partner_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_partner(partner_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not social.are_partners(db, user.id, partner_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not your partner")
    for row in db.scalars(
        select(Partnership).where(
            ((Partnership.user_id == user.id) & (Partnership.partner_id == partner_id))
            | ((Partnership.user_id == partner_id) & (Partnership.partner_id == user.id))
        )
    ):
        db.delete(row)
    # Their copy of your invite code must stop working, or they could simply link again.
    social.assign_invite_code(db, user, commit=False)
    # A removed partner's cheers go with the link.
    for cheer in db.scalars(
        select(Cheer).where(
            ((Cheer.from_id == user.id) & (Cheer.to_id == partner_id))
            | ((Cheer.from_id == partner_id) & (Cheer.to_id == user.id))
        )
    ):
        db.delete(cheer)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.post("/partners/{partner_id}/cheer", status_code=status.HTTP_201_CREATED)
def cheer_partner(
    partner_id: int,
    tz_offset: int = TzOffset,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    if not social.are_partners(db, user.id, partner_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not your partner")
    _remember_tz(db, user, tz_offset)
    # The cheer belongs to the recipient's day, so they see it on their "today".
    today = local_today(db.get(User, partner_id).tz_offset)
    if db.scalar(select(Cheer.id).where(Cheer.from_id == user.id, Cheer.to_id == partner_id, Cheer.day == today)):
        raise HTTPException(status.HTTP_409_CONFLICT, "You already cheered them today")
    db.add(Cheer(from_id=user.id, to_id=partner_id, day=today))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "You already cheered them today")
    return {"ok": True}


@app.get("/cheers", response_model=schemas.CheersOut)
def my_cheers(tz_offset: int = TzOffset, user: User = Depends(current_user), db: Session = Depends(get_db)):
    _remember_tz(db, user, tz_offset)
    senders = list(
        db.scalars(select(User).join(Cheer, Cheer.from_id == User.id).where(Cheer.to_id == user.id, Cheer.day == local_today(user.tz_offset)))
    )
    return schemas.CheersOut(count_today=len(senders), from_names=[social.display_name(u) for u in senders])


def _settings_out(user: User) -> schemas.Settings:
    return schemas.Settings(daily_minutes=user.daily_minutes, display_name=social.display_name(user))


@app.get("/settings", response_model=schemas.Settings)
def get_settings(user: User = Depends(current_user)):
    return _settings_out(user)


@app.put("/settings", response_model=schemas.Settings)
def put_settings(body: schemas.SettingsUpdate, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if "daily_minutes" in body.model_fields_set and body.daily_minutes is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "daily_minutes can't be null")
    if body.daily_minutes is not None:
        user.daily_minutes = body.daily_minutes
    if body.display_name is not None:
        user.display_name = body.display_name or None
    db.commit()
    return _settings_out(user)


@app.get("/reality", response_model=schemas.RealityReport)
def reality(
    daily_minutes: int | None = Query(None, ge=15, le=720, description="Override your saved daily budget"),
    tz_offset: int = TzOffset,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    """Is each open assignment doable in the time you have, given how long *you* really take?"""
    _remember_tz(db, user, tz_offset)
    if daily_minutes is None:
        daily_minutes = user.daily_minutes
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
    _remember_tz(db, user, tz_offset)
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
    made, kept = tally(
        list(db.scalars(select(Commitment).where(Commitment.user_id == user.id).options(selectinload(Commitment.step)))), today
    )
    return schemas.Stats(
        commitments_made=made,
        commitments_kept=kept,
        estimate_factor=factor,
        calibration_samples=samples,
        streak=streak(focus_days | step_days, today),
        today_minutes=today_total,
        total_minutes=total,
        steps_done=len(step_rows),
    )


@app.get("/review", response_model=schemas.ReviewOut)
def weekly_review(tz_offset: int = TzOffset, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Last 7 days vs the 7 before: focus time, steps finished, promises kept."""
    _remember_tz(db, user, tz_offset)
    today = local_today(tz_offset)
    since = today - timedelta(days=13)
    focus: dict[date, int] = dict(
        db.execute(
            select(FocusSession.day, func.sum(FocusSession.minutes))
            .where(FocusSession.user_id == user.id, FocusSession.day >= since)
            .group_by(FocusSession.day)
        ).all()
    )
    steps = Counter(
        d
        for (d,) in db.execute(
            select(Step.completed_on)
            .join(Assignment)
            .where(Assignment.user_id == user.id, Step.done.is_(True), Step.completed_on >= since)
        )
    )
    promises = list(
        db.scalars(
            select(Commitment).where(Commitment.user_id == user.id, Commitment.day >= since).options(selectinload(Commitment.step))
        )
    )
    factor, samples = _calibration(db, user)
    summary = week_summary(today, focus, steps, promises)
    return schemas.ReviewOut(**summary, estimate_factor=factor, calibration_samples=samples)


@app.get("/export")
def export_data(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Everything you've entered, as JSON you can keep. Never includes password, invite code or partners."""
    assignments = db.scalars(
        select(Assignment).where(Assignment.user_id == user.id).options(selectinload(Assignment.steps)).order_by(Assignment.id)
    ).all()
    sessions = db.scalars(select(FocusSession).where(FocusSession.user_id == user.id).order_by(FocusSession.id)).all()
    promises = db.scalars(
        select(Commitment).where(Commitment.user_id == user.id).options(selectinload(Commitment.step)).order_by(Commitment.day)
    ).all()
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "account": {"email": user.email, "display_name": social.display_name(user), "daily_minutes": user.daily_minutes},
        "assignments": [
            {
                "title": a.title,
                "course": a.course,
                "notes": a.notes,
                "due_at": a.due_at.isoformat() if a.due_at else None,
                "done": a.done,
                "created_at": a.created_at.isoformat(),
                "steps": [
                    {
                        "text": st.text,
                        "done": st.done,
                        "planned_for": st.planned_for.isoformat() if st.planned_for else None,
                        "completed_on": st.completed_on.isoformat() if st.completed_on else None,
                        "estimate_minutes": st.estimate_minutes,
                        "actual_minutes": st.actual_minutes,
                    }
                    for st in sorted(a.steps, key=lambda x: (x.position, x.id))
                ],
            }
            for a in assignments
        ],
        "focus_sessions": [{"day": f.day.isoformat(), "minutes": f.minutes} for f in sessions],
        "daily_promises": [
            {"day": c.day.isoformat(), "step": c.step.text if c.step else None, "kept": is_kept(c)} for c in promises
        ],
    }


mount_frontend(app)  # must stay last so it never shadows an API route
