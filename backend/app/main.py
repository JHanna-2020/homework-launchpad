import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Response, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import schemas
from .auth import create_token, current_user, hash_password, verify_password
from .db import Base, engine, get_db
from .models import Assignment, User



@asynccontextmanager
async def lifespan(_: FastAPI):
    # Step 1 only: replaced by Alembic migrations in a later step.
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Homework Launchpad", lifespan=lifespan)

origins = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/auth/register", response_model=schemas.Token, status_code=status.HTTP_201_CREATED)
def register(body: schemas.Credentials, db: Session = Depends(get_db)):
    email = body.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    user = User(email=email, password_hash=hash_password(body.password))
    db.add(user)
    db.commit()
    return schemas.Token(access_token=create_token(user.id))


@app.post("/auth/login", response_model=schemas.Token)
def login(body: schemas.Credentials, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong email or password")
    return schemas.Token(access_token=create_token(user.id))


def _owned(db: Session, user: User, assignment_id: int) -> Assignment:
    a = db.get(Assignment, assignment_id)
    if a is None or a.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Assignment not found")
    return a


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
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(a, key, value)
    db.commit()
    return a


@app.delete("/assignments/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_assignment(assignment_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.delete(_owned(db, user, assignment_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
