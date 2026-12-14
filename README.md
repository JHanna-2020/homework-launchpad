# Homework Launchpad

A web app that helps students stop procrastinating: break each assignment into tiny first steps, schedule short work sessions backward from the due date, and stay accountable to a friend.

**Stack:** FastAPI (Python) · React + TypeScript · PostgreSQL · Docker

## Status

Step 1 (foundation) is in place: accounts, login, and an assignments list. See [ROADMAP.md](ROADMAP.md) for what's next.

## Run it

```bash
docker compose up --build
```

- App: http://localhost:5173
- API docs: http://localhost:8000/docs

### Without Docker

```bash
# backend (uses SQLite by default)
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload

# frontend
cd frontend && npm install && npm run dev
```

### Tests

```bash
cd backend && pytest
```
